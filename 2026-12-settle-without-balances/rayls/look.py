#!/usr/bin/env python3
"""After trade.ts: what can each member of the local Rayls Private Network read about the other bank's holdings?
  python3 rayls/look.py <folder with trade.json> [--postgres <container>]
Four places are searched, each with a control that has to be found:
  hub    every transaction input and every log on the shared Hub (the ledger all members read)
  nodes  every transaction input and log on each bank's own chain
  stores each bank's own relayer database (what its private keys let it decrypt) and the network operator's database
  opening  the Hub's record of bank A's cash balance: it opens with the blinding value in A's own store, not with B's
Reads only. Values are searched as 32-byte words in chain data and as whole numbers in database dumps."""
import json, os, re, subprocess, sys
from web3 import Web3

OUT = sys.argv[1]
PG = sys.argv[sys.argv.index("--postgres") + 1] if "--postgres" in sys.argv else None
T = json.load(open(os.path.join(OUT, "trade.json")))
DEC = 10 ** T["cashDecimals"]
CASH = {"issued by C": 50_000_000, "C keeps": 45_000_000, "A received": 5_000_000, "A keeps": 4_901_500, "price": 98_500}
BOND = {"B held": 2_000, "B keeps": 1_900, "sold": 100}
W3 = lambda port: Web3(Web3.HTTPProvider(f"http://127.0.0.1:{port}", request_kwargs={"timeout": 60}))
hub, nodes = W3(3445), {b: W3(8545 + i) for i, b in enumerate("ABCD")}
word = lambda v: f"{v:064x}"
R = {"cashDecimals": T["cashDecimals"], "final": T["final"]}


def scan(w):
    """Search every transaction input and log of one chain for the amounts; returns {label: {place: count}}."""
    want = {("cash " + k): word(v * DEC) for k, v in CASH.items()} | {("bond " + k): word(v) for k, v in BOND.items()}
    hits, txs, logs = {k: {} for k in want}, 0, 0
    tip = w.eth.block_number
    for n in range(0, tip + 1):
        b = w.eth.get_block(n, full_transactions=True)
        for t in b.transactions:
            txs += 1
            data = t["input"].hex().removeprefix("0x")
            for k, v in want.items():
                if v in data:
                    p = f"call 0x{data[:8]}"; hits[k][p] = hits[k].get(p, 0) + 1
            for l in w.eth.get_transaction_receipt(t["hash"])["logs"]:
                logs += 1
                blob = "|".join([x.hex().removeprefix("0x") for x in l["topics"]] + [l["data"].hex().removeprefix("0x")])
                for k, v in want.items():
                    if v in blob:
                        p = f"log 0x{l['topics'][0].hex().removeprefix('0x')[:8]}" if l["topics"] else "log"
                        hits[k][p] = hits[k].get(p, 0) + 1
    return {"blocks": tip, "transactions": txs, "logs": logs, "found": {k: v for k, v in hits.items()}}


def names():
    """Selector and topic names from the compiled contracts that were deployed (abi.json, copied out of the container)."""
    p, m = os.path.join(OUT, "abi-names.json"), {}
    if os.path.exists(p): m = json.load(open(p))
    return m


def relabel(s, m):
    s["found"] = {k: {" ".join([p.split()[0], m.get(p.split()[1], p.split()[1])]) if len(p.split()) > 1 else p: n for p, n in v.items()}
                  for k, v in s["found"].items()}
    return s


def dump(db):
    r = subprocess.run(["docker", "exec", PG, "pg_dump", "-U", "governance", "--data-only", "--column-inserts", db], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


def search_store(db):
    text = dump(db); rows = [l for l in text.splitlines() if l.startswith("INSERT INTO")]
    found = {}
    for k, v in {**{("cash " + k): v * DEC for k, v in CASH.items()}, **{("bond " + k): v for k, v in BOND.items()}}.items():
        pat = re.compile(rf"(?<![0-9a-fA-Fx.])({v}|{v // DEC}\.0*{'|' + str(v // DEC) if k.startswith('cash') else ''})(?![0-9a-fA-F.])|{word(v)}")
        for l in rows:
            if pat.search(l):
                m = re.match(r"INSERT INTO \S*?\.?\"?(\w+)\"? \((.*?)\) VALUES \((.*)\);?$", l)
                t = m.group(1) if m else "?"
                found.setdefault(k, {}); found[k][t] = found[k].get(t, 0) + 1
    return {"rows": len(rows), "found": found}


def enygma_rows(db):
    r = subprocess.run(["docker", "exec", PG, "psql", "-U", "governance", "-d", db, "-At", "-F", "|", "-c",
                        "select resource_id, finalized_balance, finalized_r from enygma"], capture_output=True, text=True)
    return [l.split("|") for l in r.stdout.splitlines() if l.count("|") == 2]


m = names()
R["hub"] = relabel(scan(hub), m)
R["nodes"] = {b: relabel(scan(w), m) for b, w in nodes.items()}

# the Hub's balance record for bank A, and who can open it
abi = [{"type": "function", "stateMutability": "view", "name": n, "inputs": [{"type": "uint256", "name": a} for a in i],
        "outputs": [{"type": "uint256", "name": "x"}, {"type": "uint256", "name": "y"}]}
       for n, i in (("getBalanceFinalised", ["chainId"]), ("getBalancePending", ["chainId"]), ("pedCom", ["v", "r"]))]
minted = Web3.keccak(text="SupplyMinted(uint256,uint256,uint256)").hex().removeprefix("0x")
logs = hub.eth.get_logs({"fromBlock": 0, "toBlock": "latest", "topics": ["0x" + minted]})
if logs:
    c = hub.eth.contract(address=logs[-1]["address"], abi=abi)
    cid, rec = T["chainIds"], {}
    for b in "AB":
        rec[b] = {"finalised": [str(x) for x in c.functions.getBalanceFinalised(cid[b]).call()], "pending": [str(x) for x in c.functions.getBalancePending(cid[b]).call()]}
    R["hubBalanceRecord"] = {"contract": logs[-1]["address"], **rec}
    if PG:
        ow = {}
        for b in "AB":
            for rid, bal, r in enygma_rows("relayer" + b):
                try: bal_i, r_i = int(bal, 0), int(r, 0)
                except ValueError: continue
                ow[b] = {"ownBalance": str(bal_i), "blinding": r_i}
        def opens(target, v, r):
            p = [str(x) for x in c.functions.pedCom(v, r).call()]
            return p in (rec[target]["finalised"], rec[target]["pending"])
        want_a, want_b = CASH["A keeps"] * DEC, CASH["price"] * DEC
        if "A" in ow and "B" in ow:
            R["opening"] = {
                "A opens A's record with 4,901,500 and its own blinding value": opens("A", want_a, ow["A"]["blinding"]),
                "B opens A's record with the right amount but its own blinding value": opens("A", want_a, ow["B"]["blinding"]),
                "B opens B's record with 98,500 and its own blinding value": opens("B", want_b, ow["B"]["blinding"]),
                "A's store holds as its balance": str(int(ow["A"]["ownBalance"]) / DEC), "B's store holds as its balance": str(int(ow["B"]["ownBalance"]) / DEC)}
if PG:
    R["stores"] = {db: search_store(db) for db in ["relayerA", "relayerB", "relayerC", "relayerD", "ctsA", "ctsB", "governance"]}
json.dump(R, open(os.path.join(OUT, "look.json"), "w"), indent=1)

def show(title, s):
    print(title)
    for k in [("cash " + x) for x in CASH] + [("bond " + x) for x in BOND]:
        f = s["found"].get(k) or {}
        amount = (CASH | BOND)[k[5:]]
        print(f"   {k:16} {amount:>11,}  " + (", ".join(f"{p} x{n}" for p, n in f.items()) if f else "not found"))
show(f"HUB: {R['hub']['transactions']} transactions, {R['hub']['logs']} logs", R["hub"])
for b in "ABCD": show(f"CHAIN OF {b}: {R['nodes'][b]['transactions']} transactions", R["nodes"][b])
for k, v in R.get("stores", {}).items(): show(f"DATABASE {k}: {v['rows']} rows", v)
print("OPENING", json.dumps(R.get("opening"), indent=1))
