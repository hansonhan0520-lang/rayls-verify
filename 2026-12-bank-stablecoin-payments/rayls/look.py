#!/usr/bin/env python3
"""After payday.ts: which of the payments between OTHER banks can each member of the local Rayls Private Network read?
  python3 rayls/look.py <folder with payday.json> --postgres <container>
Searched for every payment amount, opening balance and closing balance:
  hub    every transaction input and every log on the shared Hub (the ledger all members read)
  nodes  every transaction input and log on each bank's own chain
  stores each bank's own relayer database (what its private keys let it decrypt), and the network operator's database
A bank reads a payment if its amount is on the Hub, on the bank's own chain or in the bank's own database.
Control: the paying and the receiving bank must find their own payments. Reads only."""
import collections, gzip, json, os, re, subprocess, sys, traceback
from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from plan import BANKS, OPENING, PAYMENTS, ISSUER, closing, outsiders, plain
OUT, PG = sys.argv[1], sys.argv[sys.argv.index("--postgres") + 1]
T = json.load(open(os.path.join(OUT, "payday.json")))
UNIT = 10 ** (T["decimals"] - 2)  # the plan is in hundredths
WANT = {f"payment {i + 1}": v for i, (_, _, v) in enumerate(PAYMENTS)} | {f"opening {b}": v for b, v in OPENING.items()} \
    | {f"closing {b}": v for b, v in closing().items()} | {"issued": sum(OPENING.values())}
WORDS = {k: f"{v * UNIT:064x}" for k, v in WANT.items()}
IDS = {str(v): k for k, v in T["chainIds"].items()}


def W3(port):
    w = Web3(Web3.HTTPProvider(f"http://127.0.0.1:{port}", request_kwargs={"timeout": 60}))
    w.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
    return w


def rows(w):
    for n in range(0, w.eth.block_number + 1):
        for t in w.eth.get_block(n, full_transactions=True).transactions:
            rc = w.eth.get_transaction_receipt(t["hash"])
            yield {"block": n, "hash": t["hash"].hex(), "from": t["from"], "to": t["to"], "status": rc["status"], "input": t["input"].hex().removeprefix("0x"),
                   "logs": [{"address": l["address"], "topics": [x.hex().removeprefix("0x") for x in l["topics"]], "data": l["data"].hex().removeprefix("0x")} for l in rc["logs"]]}


def search(txs):
    found = collections.defaultdict(collections.Counter)
    for t in txs:
        places = [(f"call {NAMES.get('0x' + t['input'][:8], t['input'][:8])}", t["input"])] + \
                 [(f"log {NAMES.get('0x' + l['topics'][0][:8], l['topics'][0][:8]) if l['topics'] else ''}", "|".join(l["topics"] + [l["data"]])) for l in t["logs"]]
        for place, blob in places:
            for k, word in WORDS.items():
                if word in blob: found[k][place] += 1
    return {k: dict(v) for k, v in found.items()}


def psql(db, q):
    r = subprocess.run(["docker", "exec", PG, "psql", "-U", "governance", "-d", db, "-At", "-c", q], capture_output=True, text=True)
    if r.returncode: raise RuntimeError(r.stderr[:300])
    return r.stdout.splitlines()


def search_store(db):
    found, n = collections.defaultdict(collections.Counter), 0
    pat = {k: re.compile(rf"(?<![0-9a-zA-Z.]){v * UNIT}(?![0-9a-zA-Z.])") for k, v in WANT.items()}
    for t in psql(db, "select quote_ident(table_name) from information_schema.tables where table_schema='public' and table_type='BASE TABLE' order by 1"):
        for line in psql(db, f"select row_to_json(t) from {t} t"):
            n += 1
            for col, val in json.loads(line).items():
                s = val if isinstance(val, str) else json.dumps(val)
                for k in WANT:
                    if pat[k].search(s) or WORDS[k] in s.lower(): found[k][f"{t}.{col}"] += 1
    return {"rows": n, "found": {k: dict(v) for k, v in found.items()}}


p = os.path.join(OUT, "abi-names.json"); NAMES = json.load(open(p)) if os.path.exists(p) else {}
want = {b: plain(v) for b, v in closing().items()}
got = {b: f"{float(v):.2f}" for b, v in T["closing"].items()}
assert got == want, f"closing balances {got} are not what the plan says {want}"
R = {"decimals": T["decimals"], "closing": got, "payments": T["payments"]}
hub = list(rows(W3(3445)))
with gzip.open(os.path.join(OUT, "hub-transactions.jsonl.gz"), "wt") as f:
    for t in hub: f.write(json.dumps(t | ({} if t["to"] else {"input": f"contract creation, {len(t['input']) // 2} bytes"})) + "\n")
R["hub"] = {"transactions": len(hub), "logs": sum(len(t["logs"]) for t in hub), "found": search(hub)}
R["nodes"] = {}
for i, b in enumerate(BANKS):
    txs = list(rows(W3(8545 + i))); R["nodes"][b] = {"transactions": len(txs), "found": search(txs)}
R["stores"] = {b: search_store("relayer" + b) for b in BANKS}

# What the Hub does show: private transfers, and which member's relayer sent each one (relayers post their own chain's headers from the same accounts).
sel = {v: k[2:] for k, v in NAMES.items() if len(k) == 10}
member = {}
for t in hub:
    if t["input"][:8] == sel.get("addBatchHeaders"): member.setdefault(t["from"], IDS.get(str(int(t["input"][8:72], 16))))
sent = [t for t in hub if t["input"][:8] == sel.get("transferBatch")]
R["hub"]["private_transfers"] = {"transactions": len(sent), "by_submitting_member": dict(collections.Counter(str(member.get(t["from"])) for t in sent))}

reads = lambda x, i: any(f"payment {i + 1}" in s["found"] for s in (R["hub"], R["nodes"][x], R["stores"][x]))
own = sum(reads(x, i) for i, (s, r, _) in enumerate(PAYMENTS) for x in (s, r))
out = {x: [i + 1 for i, (s, r, _) in enumerate(PAYMENTS) if x in outsiders(s, r) and reads(x, i)] for x in BANKS}
views = {x: sum(x in outsiders(s, r) for s, r, _ in PAYMENTS) for x in BANKS}; rest = [b for b in BANKS if b != ISSUER]
R["score"] = {"own_payments_found": f"{own} of {2 * len(PAYMENTS)}", "outside_payments_read": out,
              "by_banks_that_do_not_issue": f"{sum(len(out[x]) for x in rest)} of {sum(views[x] for x in rest)}", "by_the_issuing_bank": f"{len(out[ISSUER])} of {views[ISSUER]}",
              "closing_balances_of_others_found": sum(f"closing {b}" in s["found"] for x in BANKS for b in BANKS if b != x for s in (R["hub"], R["nodes"][x], R["stores"][x]))}
try:  # the network operator: its database, filled by Rayls' governance listener with the members' view keys
    tx = [json.loads(l) for l in psql("governance", "select row_to_json(t) from transactions t order by block_number, log_index")]
    if not tx: raise RuntimeError("the operator's database has no transactions")
    who = lambda c: IDS.get(str(int(float(c))) if c is not None else "", str(c))
    seen = [[who(t["from_chain_id"]), who(t["to_chain_id"]), int(t["amount"]) // UNIT] for t in tx]
    R["operator"] = {"rows": len(tx), "payments_read_with_payer_payee_and_amount": f"{sum([s, r, v] in seen for s, r, v in PAYMENTS)} of {len(PAYMENTS)}",
                     "transfers": [[a, b, plain(v)] for a, b, v in seen]}
except Exception: R["operatorError"] = traceback.format_exc()[-800:]
json.dump(R, open(os.path.join(OUT, "look.json"), "w"), indent=1)

print(f"Rayls Private Network, 4 members: {len(T['payments'])} payments settled; closing balances: " + ", ".join(f"{b} {v}" for b, v in got.items()))
print(f"Hub: {R['hub']['transactions']} transactions, {R['hub']['logs']} logs. Payment amounts found: {sum(k.startswith('payment') for k in R['hub']['found'])} of 12. Issued supply found: {'yes' if 'issued' in R['hub']['found'] else 'no'}")
print(f"Private transfers on the Hub by submitting member: {R['hub']['private_transfers']}")
for x in BANKS:
    k = lambda s: ", ".join(f"{n.split()[1]}" for n in sorted((n for n in s["found"] if n.startswith("payment")), key=lambda n: int(n.split()[1]))) or "none"
    print(f"bank {x}: own chain has payments [{k(R['nodes'][x])}], own database has [{k(R['stores'][x])}]; payments between other banks read: {len(out[x])} of {views[x]}")
print("score", json.dumps(R["score"]))
print("operator", json.dumps({k: v for k, v in R["operator"].items() if k != "transfers"}) if "operator" in R else R["operatorError"])
