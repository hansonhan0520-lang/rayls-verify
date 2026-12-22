#!/usr/bin/env python3
"""After trade.ts: what can each member of the local Rayls Private Network read about the other bank's holdings?
  python3 rayls/look.py <folder with trade.json> [--postgres <container>]
Four places are searched, each with a control that has to be found:
  hub    every transaction input and every log on the shared Hub (the ledger all members read)
  nodes  every transaction input and log on each bank's own chain
  stores each bank's own relayer database (what its private keys let it decrypt) and the network operator's database
  opening  the Hub's record of bank A's cash balance: it opens with the blinding value in A's own store, not with B's
Reads only. Values are searched as 32-byte words in chain data and as whole numbers in database dumps."""
import gzip, json, os, re, subprocess, sys, traceback, urllib.request
from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

OUT = sys.argv[1]
PG = sys.argv[sys.argv.index("--postgres") + 1] if "--postgres" in sys.argv else None
T = json.load(open(os.path.join(OUT, "trade.json")))
DEC = 10 ** T["cashDecimals"]
CASH = {"issued by C": 50_000_000, "C keeps": 45_000_000, "A received": 5_000_000, "A keeps": 4_901_500, "price": 98_500}
BOND = {"B held": 200_000, "B keeps": 190_000, "sold": 10_000}   # hundredths: 2,000.00 / 1,900.00 / 100.00
def W3(port):
    w = Web3(Web3.HTTPProvider(f"http://127.0.0.1:{port}", request_kwargs={"timeout": 60}))
    w.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
    return w
hub, nodes = W3(3445), {b: W3(8545 + i) for i, b in enumerate("ABCD")}
word = lambda v: f"{v:064x}"
R = {"cashDecimals": T["cashDecimals"], "final": {k: v["final"] for k, v in T["cases"].items()}}


def scan(w, keep=None):
    """Search every transaction input and log of one chain for the amounts; returns {label: {place: count}}."""
    want = {("cash " + k): word(v * DEC) for k, v in CASH.items()} | {("bond " + k): word(v) for k, v in BOND.items()}
    hits, txs, logs = {k: {} for k in want}, 0, 0
    tip = w.eth.block_number
    for n in range(0, tip + 1):
        b = w.eth.get_block(n, full_transactions=True)
        for t in b.transactions:
            txs += 1
            data = t["input"].hex().removeprefix("0x")
            rc = w.eth.get_transaction_receipt(t["hash"])
            if keep is not None:
                keep.write(json.dumps({"block": n, "hash": t["hash"].hex(), "from": t["from"], "to": t["to"], "status": rc["status"],
                    "input": data if t["to"] else f"contract creation, {len(data) // 2} bytes",
                    "logs": [{"address": l["address"], "topics": [x.hex() for x in l["topics"]], "data": l["data"].hex()} for l in rc["logs"]]}) + "\n")
            for k, v in want.items():
                if v in data:
                    p = f"call 0x{data[:8]}"; hits[k][p] = hits[k].get(p, 0) + 1
            for l in rc["logs"]:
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


def psql(db, q):
    r = subprocess.run(["docker", "exec", PG, "psql", "-U", "governance", "-d", db, "-At", "-c", q], capture_output=True, text=True)
    if r.returncode: raise RuntimeError(r.stderr[:300])
    return r.stdout.splitlines()


def search_store(db):
    """Every row of every table of one database, as JSON; reports table.column for each amount found."""
    found, rows = {}, 0
    want = {**{("cash " + k): v * DEC for k, v in CASH.items()}, **{("bond " + k): v for k, v in BOND.items()}}
    for t in psql(db, "select quote_ident(table_name) from information_schema.tables where table_schema='public' and table_type='BASE TABLE' order by 1"):
        for line in psql(db, f"select row_to_json(t) from {t} t"):
            rows += 1
            for col, val in json.loads(line).items():
                text = val if isinstance(val, str) else json.dumps(val)
                for k, v in want.items():
                    if re.search(rf"(?<![0-9a-zA-Z.]){v}(?![0-9a-zA-Z.])", text) or word(v) in text.lower():
                        found.setdefault(k, {}); p = f"{t}.{col}"; found[k][p] = found[k].get(p, 0) + 1
    return {"rows": rows, "found": found}


def enygma_rows(db):
    return [l.split("|") for l in psql(db, "select resource_id, finalized_balance, finalized_r from enygma") if l.count("|") == 2]


m = names()
with gzip.open(os.path.join(OUT, "hub-transactions.jsonl.gz"), "wt") as f:
    R["hub"] = relabel(scan(hub, f), m)
R["nodes"] = {b: relabel(scan(w), m) for b, w in nodes.items()}

TOPIC = lambda sig: "0x" + Web3.keccak(text=sig).hex().removeprefix("0x")
fn = lambda n, i, o: {"type": "function", "stateMutability": "view", "name": n, "inputs": [{"type": t, "name": f"a{j}"} for j, t in enumerate(i)],
                      "outputs": [{"type": t, "name": f"r{j}"} for j, t in enumerate(o)]}


def hub_cash_record():
    """The Hub's balance record for bank A (a Pedersen commitment), and who can open it with the values in its own store."""
    abi = [fn("getBalanceFinalised", ["uint256"], ["uint256", "uint256"]), fn("getBalancePending", ["uint256"], ["uint256", "uint256"]),
           fn("pedCom", ["uint256", "uint256"], ["uint256", "uint256"])]
    minted = hub.eth.get_logs({"fromBlock": 0, "toBlock": "latest", "topics": [TOPIC("SupplyMinted(uint256,uint256,uint256)")]})
    out = {}
    for kase, log in zip(T["cases"], minted):  # one cash token per case, issued in this order
        c, cid, rid = hub.eth.contract(address=log["address"], abi=abi), T["chainIds"], T["cases"][kase]["cashResourceId"].lower()
        rec = {b: [list(map(str, c.functions[f](cid[b]).call())) for f in ("getBalanceFinalised", "getBalancePending")] for b in "AB"}
        own = {}
        for b in "AB":
            for r, bal, blind in enygma_rows("relayer" + b):
                if r.lower().removeprefix("0x") == rid.removeprefix("0x"): own[b] = (int(bal, 0), int(blind, 0))
        opens = lambda target, v, r: list(map(str, c.functions.pedCom(v, r).call())) in rec[target]
        a, p = CASH["A keeps"] * DEC, CASH["price"] * DEC
        out[kase] = {"contract": log["address"], "record_of_A": rec["A"][0],
                     "own_store": {b: f"{own[b][0] / DEC:.2f}" for b in own},
                     "A_opens_A_record": opens("A", a, own["A"][1]), "B_opens_A_record_with_right_amount_and_own_blinding": opens("A", a, own["B"][1]),
                     "B_opens_B_record": opens("B", p, own["B"][1])}
    return out


def hub_bond_positions():
    """What any member reads about bank B's bonds on the Hub: amounts put on the registered token and the balance left there."""
    logs = hub.eth.get_logs({"fromBlock": 0, "toBlock": "latest", "topics": [TOPIC("TransferSingle(address,address,address,uint256,uint256)")]})
    by = {}
    for l in logs: by.setdefault(l["address"], []).append(l)
    out, cases = {}, list(T["cases"])
    for kase, (addr, ls) in zip(cases, by.items()):  # one bond token per case, registered in this order
        val = lambda l: int(l["data"].hex().removeprefix("0x")[64:128], 16)
        frm = lambda l: "0x" + l["topics"][2].hex()[-40:]; to = lambda l: "0x" + l["topics"][3].hex()[-40:]
        holder = Web3.to_checksum_address(to(ls[0]))
        left = hub.eth.contract(address=addr, abi=[fn("balanceOf", ["address", "uint256"], ["uint256"])]).functions.balanceOf(holder, 1).call()
        out[kase] = {"contract": addr, "issued_on_hub": val(ls[0]) / 100, "moves": [{"from": "issue" if int(frm(l), 16) == 0 else frm(l)[:8], "to": to(l)[:8], "bonds": val(l) / 100} for l in ls],
                     "bank_b_balance_readable_on_hub": left / 100}
    return out


def operator():
    """The network operator's side: its database, filled by Rayls' governance listener with the members' view keys, and its audit API."""
    names = {str(v): k for k, v in T["chainIds"].items()}
    rows = [json.loads(l) for l in psql("governance", 'select row_to_json(t) from transactions t order by block_number, log_index')]
    if not rows: raise RuntimeError("the operator's database has no transactions")
    sym = {json.loads(l)["resource_id"].lower().removeprefix("0x"): json.loads(l).get("name") or json.loads(l).get("symbol") for l in psql("governance", "select row_to_json(t) from tokens t")}
    who = lambda c: names.get(str(int(float(c))) if c is not None else "", str(c))
    out = {"transactions": [{"token": sym.get((r["resource_id"] or "").lower().removeprefix("0x")), "from": who(r["from_chain_id"]), "to": who(r["to_chain_id"]), "amount": r["amount"],
            "tx_type": r["tx_type"], "protocol": r["protocol"], "shared_id": (r["shared_id"] or "")[:10]} for r in rows],
           "balances": [{"token": sym.get((b["resource_id"] or "").lower().removeprefix("0x")), "member": who(b["chain_id"]), "amount": b["amount"]} for b in (json.loads(l) for l in psql("governance", "select row_to_json(t) from balances t"))],
           "store": search_store("governance"), "audit_api": {}}
    for kase, c in T["cases"].items():
        try: out["audit_api"][kase] = json.load(urllib.request.urlopen(f"http://127.0.0.1:9100/audit/transactions/dvp/{c['sharedId'].removeprefix('0x')}", timeout=20))
        except Exception as e: out["audit_api"][kase] = f"error: {e}"[:200]
    return out


for key, f in (("hubCashRecord", hub_cash_record), ("hubBond", hub_bond_positions), ("operator", operator)):
    try: R[key] = f()
    except Exception: R[key + "Error"] = traceback.format_exc()[-800:]
if PG:
    R["stores"] = {}
    for db in ["relayerA", "relayerB", "relayerC", "relayerD"]:
        try: R["stores"][db] = search_store(db)
        except Exception as e: R["stores"][db] = {"rows": 0, "found": {}, "error": str(e)[:300]}

# the comparison: does a bank read the other bank's remaining balance?
hit = lambda place, key: bool(place["found"].get(key))
if "stores" in R and "hubBond" in R:
    b_reads = any(hit(p, "cash A keeps") or hit(p, "cash A received") for p in (R["hub"], R["nodes"]["B"], R["stores"]["relayerB"]))
    d_reads = any(hit(p, k) for p in (R["nodes"]["D"], R["stores"]["relayerD"]) for k in ("cash A keeps", "cash A received", "cash price", "bond B held", "bond B keeps", "bond sold"))
    R["comparison"] = {k: {"bank_b_reads_bank_a_cash": b_reads, "bank_a_reads_bank_b_bonds": R["hubBond"][k]["bank_b_balance_readable_on_hub"] == 1900.0} for k in T["cases"]}
    R["other_bank_store_or_chain_has_any_amount"] = d_reads
json.dump(R, open(os.path.join(OUT, "look.json"), "w"), indent=1)


def show(title, s):
    print(title)
    for k in [("cash " + x) for x in CASH] + [("bond " + x) for x in BOND]:
        f = s["found"].get(k) or {}
        amount = (CASH | BOND)[k[5:]] / (100 if k.startswith("bond") else 1)
        print(f"   {k:16} {amount:>13,.2f}  " + (", ".join(f"{p} x{n}" for p, n in f.items()) if f else "not found"))


show(f"HUB: {R['hub']['transactions']} transactions, {R['hub']['logs']} logs", R["hub"])
for b in "ABCD": show(f"CHAIN OF {b}: {R['nodes'][b]['transactions']} transactions", R["nodes"][b])
for k, v in R.get("stores", {}).items(): show(f"STORE OF {k[-1]} (its relayer's database): {v['rows']} rows", v)
if "operator" in R:
    show(f"OPERATOR'S DATABASE: {R['operator']['store']['rows']} rows", R["operator"]["store"])
    for t in R["operator"]["transactions"]: print("   ", json.dumps(t))
    for t in R["operator"]["balances"]: print("    balance", json.dumps(t))
    print("    audit API:", json.dumps(R["operator"]["audit_api"])[:3000])
for k in ("operatorError", "hubCashRecord", "hubCashRecordError", "hubBond", "hubBondError", "comparison", "other_bank_store_or_chain_has_any_amount"):
    if k in R: print(k, json.dumps(R[k], indent=1) if not k.endswith("Error") else R[k])
