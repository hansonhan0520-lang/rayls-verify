"""Combine the shared-ledger part (live Besu nodes) and the Canton part (work/canton.log) into one data file and one log.
Question asked of every bank after the payment day: which of the payments between OTHER banks can you read?
  python3 experiment.py --write-plan work/plan.txt     (input for the Canton script)
  python3 experiment.py                                (after both networks have run)"""
import argparse, hashlib, json, os, platform, re
from datetime import datetime, timezone
from plan import BANKS, OPENING, PAYMENTS, ISSUER, closing, funding, money, outsiders, plain

HERE = os.path.dirname(os.path.abspath(__file__)); LOG = []


def log(s=""):
    print(s, flush=True); LOG.append(s)


def canton(path):
    rows = [l.rstrip("\n").split("\t") for l in open(path, errors="replace") if l.startswith("RESULT\t")]
    one = {r[1]: r[2] for r in rows if not r[1].startswith("tx.")}
    assert one.get("done") == "ok", "the Canton script did not finish"
    assert sum(r[1] == "paid" for r in rows) == len(PAYMENTS), "not every payment was made"
    created = re.compile(r"Settle,Holding\)\),None,<ByteString[^>]*>,Some\(Record\(.*?owner,Some\(Value\(Party\(Bank(\w)::[0-9a-f]+\).*?amount,Some\(Value\(Numeric\(([\d.]+)\)")
    res = {"read": {}, "holdings_seen": {}, "transactions_received": {b: int(one["txcount." + b]) for b in BANKS}}
    for x in BANKS:
        # holdings whose contents bank x's node received, as {(owner, amount)}
        got = {(o, f"{float(a):.2f}") for r in rows if r[1] == "tx." + x for o, a in created.findall(r[2])}
        res["holdings_seen"][x] = sorted(map(list, got))
        res["read"][x] = [[s, r, plain(v)] for s, r, v in PAYMENTS if (r, plain(v)) in got]
    want = {b: plain(v) for b, v in closing().items()}
    assert {b: f"{float(one['closing.' + b]):.2f}" for b in BANKS} == want, "the closing balances are not what the plan says"
    log("  12 payments settled; closing balances: " + ", ".join(f"{b} {v}" for b, v in want.items()))
    return res


def score(read):
    """For every payment: do its own two banks find it (control), and do the two banks outside it read it?"""
    own = sum([s, r, plain(v)] in read[x] for s, r, v in PAYMENTS for x in (s, r))
    out = {x: [i + 1 for i, (s, r, v) in enumerate(PAYMENTS) if x in outsiders(s, r) and [s, r, plain(v)] in read[x]] for x in BANKS}
    views = {x: sum(x in outsiders(s, r) for s, r, _ in PAYMENTS) for x in BANKS}
    rest = [b for b in BANKS if b != ISSUER]
    return {"own_payments_found": f"{own} of {2 * len(PAYMENTS)}", "outside_payments_read": out,
            "by_banks_that_do_not_issue": f"{sum(len(out[x]) for x in rest)} of {sum(views[x] for x in rest)}", "by_the_issuing_bank": f"{len(out[ISSUER])} of {views[ISSUER]}"}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--write-plan"); ap.add_argument("--canton-log", default="work/canton.log")
    ap.add_argument("--rpc", nargs=4, default=[f"http://127.0.0.1:{p}" for p in (8541, 8542, 8543, 8544)]); a = ap.parse_args()
    if a.write_plan:
        open(a.write_plan, "w").write("".join(f"open {b} {plain(v)}\n" for b, v in OPENING.items()) + "".join(f"pay {s} {r} {plain(v)}\n" for s, r, v in PAYMENTS)); return
    import besu_payday
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H%M%SZ") + "-" + platform.machine()
    log(f"Payment-day experiment {stamp}")
    log(f"Four banks, {len(PAYMENTS)} payments, {money(funding()['gross'])} in total. Every bank pays every other bank once. Bank {ISSUER} issues the stablecoin.")
    log("Question to each bank afterwards: which payments between OTHER banks can you read?")
    log("\n1. One shared ledger (Hyperledger Besu, 4 validators). Each bank asks its own node."); besu = besu_payday.run(a.rpc, log); besu["score"] = score(besu["read"])
    log("\n2. Canton, one participant node per bank. Each bank reads all its node ever received."); can = canton(a.canton_log); can["score"] = score(can["read"])
    log("\nresult: payments between other banks that a bank can read")
    for name, r in (("shared Besu ledger", besu), ("Canton", can)):
        s = r["score"]
        log(f"  {name:20s} banks A, B, C: {s['by_banks_that_do_not_issue']:9s}  issuing bank D: {s['by_the_issuing_bank']:7s}  (control, own payments found: {s['own_payments_found']})")
    log(f"  closing balances of the other banks read on the shared ledger: {sum(len(v) for v in besu['closing_balances_read'].values())} of 12")
    env = {"machine": platform.machine(), "python": platform.python_version(), "besu_client": besu["client"],
           "canton_version": open("work/canton-version.txt").read().strip() if os.path.exists("work/canton-version.txt") else None,
           "dar_sha256": hashlib.sha256(open(os.path.join(HERE, "daml", "balance-privacy-1.0.0.dar"), "rb").read()).hexdigest()}
    if os.environ.get("GITHUB_RUN_ID"):
        env["github_run_url"] = f"https://github.com/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']}"; env["commit"] = os.environ.get("GITHUB_SHA")
    os.makedirs("data", exist_ok=True); os.makedirs("runs", exist_ok=True)
    json.dump({"stamp_utc": stamp, "env": env, "besu": besu, "canton": can}, open(f"data/run-{stamp}.json", "w"), indent=1)
    log("\nenvironment: " + ", ".join(f"{k}={v}" for k, v in env.items() if v))
    open(f"runs/{stamp}.log", "w").write("\n".join(LOG) + "\n")


if __name__ == "__main__":
    main()
