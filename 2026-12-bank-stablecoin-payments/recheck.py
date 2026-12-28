#!/usr/bin/env python3
"""Recount every result in the article from the saved raw files, and write them to data/summary.json.
  python3 recheck.py
Canton is read again from the saved node logs, the Rayls Hub from the saved list of its transactions, the finality readings line by line.
Stops at the first number that does not agree between runs."""
import collections, glob, gzip, json, os, re
import experiment
from plan import BANKS, ISSUER, OPENING, PAYMENTS, closing, funding, outsiders, plain

HERE = os.path.dirname(os.path.abspath(__file__)); J = lambda f: json.load(open(f)); G = lambda p: sorted(glob.glob(os.path.join(HERE, p)))
S = {"payments": len(PAYMENTS), "gross": funding()["gross"] / 100, "net": funding()["net_total"] / 100, "prefunding_one_by_one": funding()["prefunding_total"] / 100}

# 1. Besu and Canton
runs = [J(f) for f in G("data/run-*.json")]; assert len(runs) >= 3, "fewer than three runs"
experiment.log = lambda s="": None
for f, r in zip(G("data/run-*.json"), runs):
    again = experiment.canton(os.path.join(HERE, "runs", os.path.basename(f)[4:-5] + "-nodes", "canton.log"))
    assert again["read"] == r["canton"]["read"], "the saved Canton log gives another answer"
    for name in ("besu", "canton"): assert experiment.score(r[name]["read"]) == r[name]["score"]
    assert r["besu"]["score"] == runs[0]["besu"]["score"] and r["canton"]["score"] == runs[0]["canton"]["score"], "runs disagree"
    assert all(v == {b: plain(c) for b, c in closing().items() if b != x} for x, v in r["besu"]["closing_balances_read"].items())
    for x in "ABC":  # a bank that does not issue receives nothing about the others except what they were paid by it
        assert {(o, a) for o, a in map(tuple, r["canton"]["holdings_seen"][x]) if o != x} == {(q, plain(v)) for p, q, v in PAYMENTS if p == x}
S["besu"], S["canton"] = runs[0]["besu"]["score"], runs[0]["canton"]["score"]
S["runs_besu_canton"] = [{"run": r["env"].get("github_run_url"), "machine": r["env"]["machine"], "besu": r["env"]["besu_client"].split("/")[1], "canton": r["env"]["canton_version"]} for r in runs]

# 2. Rayls Private Network
net = []
for d in G("runs/*-rayls-private-network"):
    L, T = J(d + "/look.json"), J(d + "/payday.json"); unit = 10 ** (T["decimals"] - 2)
    hub = [json.loads(l) for l in gzip.open(d + "/hub-transactions.jsonl.gz", "rt")]
    blob = "|".join(t["input"] + "|" + "|".join("|".join(l["topics"]) + "|" + l["data"] for l in t["logs"]) for t in hub)
    onhub = lambda v: f"{v * unit:064x}" in blob
    assert not any(onhub(v) for *_, v in PAYMENTS) and not any(onhub(v) for v in closing().values()), "an amount is on the Hub"
    assert onhub(sum(OPENING.values())), "the issued supply should be on the Hub in clear"
    s = L["score"]; assert s["own_payments_found"] == "24 of 24" and not any(s["outside_payments_read"].values()) and s["closing_balances_of_others_found"] == 0
    for x in BANKS:
        for i, (p, q, _) in enumerate(PAYMENTS):
            here = any(f"payment {i + 1}" in z["found"] for z in (L["nodes"][x], L["stores"][x])); assert here == (x in (p, q))
    assert L["operator"]["payments_read_with_payer_payee_and_amount"] == "12 of 12"
    # every private transfer on the Hub carries one message event for each of the four members, so none stands out as the receiver
    batches = [t for t in hub if t["input"][:8] == "8bcafc40"]; assert len(batches) == L["hub"]["private_transfers"]["transactions"]
    assert all(max(collections.Counter(l["topics"][0] for l in t["logs"]).values()) == 4 for t in batches)
    want = collections.Counter(p for p, *_ in PAYMENTS); by = L["hub"]["private_transfers"]["by_submitting_member"]
    assert set(by) == set(BANKS) and all(by[b] >= want[b] for b in BANKS), "a submitting member could not be named"
    net.append({"folder": os.path.basename(d), "hub_transactions": len(hub), "hub_logs": sum(len(t["logs"]) for t in hub), "private_transfers_by_member": by,
                "attempts": sum(p["attempts"] for p in T["payments"]), "seconds_to_arrive": [min(p["secondsToArrive"] for p in T["payments"]), max(p["secondsToArrive"] for p in T["payments"])], "score": s})
S["rayls_private_network"] = net; assert all(n["score"] == net[0]["score"] for n in net)

# 3. The bank-issued stablecoin on Ethereum
for f in G("data/eurcv-positions-*.json"):
    e = J(f); assert e["addresses_that_moved_EURCV"] == len(e["addresses"]) == e["position_rebuilt_and_equal_to_balance_record"]
    assert all(abs(a["before"] + a["change_from_public_events"] - a["after"]) < 1e-3 for a in e["addresses"])
    S["eurcv"] = {k: v for k, v in e.items() if k != "addresses"}

# 4. Finality readings, all sessions together
fin = collections.defaultdict(lambda: {"readings": 0, "newest_was_final": 0, "s": [], "blocks": []}); S["finality_sessions"] = []
for f in G("data/finality-*.json"):
    d = J(f); S["finality_sessions"].append({"start": d["stamp_utc"][:17], "minutes": d["minutes"], "run": d.get("github_run_url")})
    for name, rows in d["readings"].items():
        ok = [r for r in rows if "newest" in r]; z = fin[name]; z["readings"] += len(ok); z["newest_was_final"] += sum(r["blocks_behind"] == 0 for r in ok)
        z["s"] += [r["seconds_behind"] for r in ok]; z["blocks"] += [r["blocks_behind"] for r in ok]
S["finality"] = {k: {"readings": z["readings"], "newest_was_final": z["newest_was_final"], "seconds_min": min(z["s"]), "seconds_median": sorted(z["s"])[len(z["s"]) // 2],
                     "seconds_max": max(z["s"]), "blocks_max": max(z["blocks"])} for k, z in fin.items()}
json.dump(S, open(os.path.join(HERE, "data", "summary.json"), "w"), indent=1)
print(json.dumps(S, indent=1)); print(f"all checks passed: {len(runs)} Besu and Canton runs, {len(net)} Rayls Private Network runs, {len(S['finality_sessions'])} finality sessions")
