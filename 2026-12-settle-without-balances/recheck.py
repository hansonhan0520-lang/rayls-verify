#!/usr/bin/env python3
"""Re-check the article's results from the saved raw evidence, without rerunning anything. Python standard library only:
  python3 recheck.py
Canton: searches the raw node logs. Rayls Private Network: searches every saved Hub transaction. Neither uses the summaries
that the experiment wrote. Network operator: checks the rows saved from the operator's database. This is a check of saved files; a fresh run is the workflows' job."""
import glob, gzip, json, os, sys
os.chdir(os.path.dirname(os.path.abspath(__file__)))
bad = 0


def check(what, ok):
    global bad
    bad += not ok
    print(("ok    " if ok else "WRONG ") + what)


for log in sorted(glob.glob("runs/*-nodes/canton.log")):
    lines = open(log).read().splitlines()
    seen = lambda case, bank, amount: any(l.startswith(f"RESULT\t{case}.{bank}.tx\t") and amount in l for l in lines)
    name = log.split("/")[1].removesuffix("-nodes")
    check(f"{name}  Canton, whole holding: Bank B's node has 4901500.00, Bank A's node has 1900.00",
          seen("full", "bankB", "4901500.0") and seen("full", "bankA", "1900.0"))
    check(f"{name}  Canton, split first:   neither number is on the other bank's node",
          not seen("split", "bankB", "4901500.0") and not seen("split", "bankA", "1900.0"))
    check(f"{name}  Canton, split first:   each bank's own node does have its own number",
          seen("split", "bankA", "4901500.0") and seen("split", "bankB", "1900.0"))

word = lambda v: f"{v:064x}"
CASH = 10 ** 18
for f in sorted(glob.glob("runs/*-rayls-private-network/hub-transactions.jsonl.gz")):
    txs = [json.loads(l) for l in gzip.open(f, "rt")]
    text = "\n".join(t["input"] + "|" + "|".join("".join(l["topics"]) + "|" + l["data"] for l in t["logs"]) for t in txs)
    name, logs = f.split("/")[1].removesuffix("-rayls-private-network"), sum(len(t["logs"]) for t in txs)
    check(f"{name}  Hub ({len(txs)} transactions, {logs} logs): issued cash 50,000,000.00 is in clear", word(50_000_000 * CASH) in text)
    check(f"{name}  Hub: 45,000,000.00, 5,000,000.00, 4,901,500.00 and 98,500.00 are not",
          not any(word(v * CASH) in text for v in (45_000_000, 5_000_000, 4_901_500, 98_500)))
    # bonds: follow the token's own transfer events on the Hub, amounts in hundredths
    sig, held, first = "c3d58168c5ae7397731d063d5bbf3d657854427343f4c083240f7aacaa2d0f62", {}, {}
    for t in txs:
        for l in t["logs"]:
            if l["topics"] and l["topics"][0].removeprefix("0x") == sig:
                a, b, v = l["topics"][2][-40:], l["topics"][3][-40:], int(l["data"].removeprefix("0x")[64:128], 16)
                h = held.setdefault(l["address"], {}); h[a] = h.get(a, 0) - v; h[b] = h.get(b, 0) + v; first.setdefault(l["address"], b)
    left = [held[c][first[c]] / 100 for c in held]
    check(f"{name}  Hub: bonds left with Bank B are 1,900.00 when it registered everything, 0.00 when it registered only the trade", left == [1900.0, 0.0])

for f in sorted(glob.glob("runs/*-rayls-private-network/look.json")):
    op = json.load(open(f)).get("operator")
    if not op: continue
    name = f.split("/")[1].removesuffix("-rayls-private-network")
    bal = {(b["token"], b["member"]): b["amount"] for b in op["balances"]}
    legs = {(t["token"], t["from"], t["to"], t["amount"]) for t in op["transactions"] if t["protocol"] == 6 and t["token"].endswith("SPLIT")}
    ids = {t["shared_id"] for t in op["transactions"] if t["protocol"] == 6 and t["token"].endswith("SPLIT")}
    check(f"{name}  operator's saved rows: Bank A has 4,901,500.00 left, and the 5,000,000.00 payment is listed",
          bal[("CASHSPLIT", "A")] == 4_901_500 * CASH and any((t["from"], t["to"], t["amount"]) == ("C", "A", 5_000_000 * CASH) for t in op["transactions"]))
    check(f"{name}  operator's saved rows: both legs of the trade carry one swap id",
          legs == {("CASHSPLIT", "A", "B", 98_500 * CASH), ("BONDSPLIT", "B", "A", 10_000)} and len(ids) == 1)
    check(f"{name}  operator's saved rows: Bank B's own 1,900.00 bonds are not there in the split case",
          not any(t["token"] == "BONDSPLIT" and t["amount"] in (190_000, 200_000) for t in op["transactions"]) and bal[("BONDSPLIT", "B")] == 0)

print("all checks passed" if not bad else f"{bad} checks failed")
sys.exit(bool(bad))
