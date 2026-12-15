#!/usr/bin/env python3
"""Canton vs Ethereum for banks: one delivery-versus-payment (DvP) trade, run on both, plus live finality readings.

Run by run.sh after the Canton script (canton/dvp.canton) has written its log and a geth dev chain is up.

  T1 canton    Canton 3.6.3, five participant nodes (seller, buyer, registrar of the bond, cash bank, another bank).
               The seller offers 100 bond units for 98,500.00 USD using the Swap and Iou templates that ship with
               Canton. The buyer first pays short (98,000.00), then pays in full. What does each node hold and see?
  T2 ethereum  The same trade on a geth dev chain (go-ethereum, the reference Ethereum client): two ERC-20 tokens and a
               DvP contract. Short payment first, then in full. What can any node read?
  T3 finality  Live readings, no keys: how far the "finalized" block trails the newest block on Ethereum mainnet and
               on the Rayls Public Chain mainnet.
"""
import argparse, json, os, platform, re, subprocess, time, urllib.request
from datetime import datetime, timezone
import eth_dvp

HERE = os.path.dirname(os.path.abspath(__file__))
STAMP = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H%M%SZ") + "-" + platform.machine()
LOG, OUT = [], {"stamp_utc": STAMP, "tests": {}}
ETH_RPCS = ["https://ethereum-rpc.publicnode.com", "https://eth.drpc.org", "https://rpc.flashbots.net"]
RAYLS_RPC = "https://mainnet-rpc.rayls.com"
UA = {"Content-Type": "application/json", "User-Agent": "rayls-verify/canton-vs-ethereum"}


def log(s=""):
    LOG.append(s)
    print(s, flush=True)


# ---------- T1: parse the Canton log ----------
EV = re.compile(r"Event\((Exercised|Created|Archived)\((?:Exercised|Created|Archived)Event\(\d+,\d+,[0-9a-f]+,Some\(Identifier\([0-9a-f]+,(\w+),(\w+)\)\),None,(\w*)")


def tx_events(tx):
    evs = []
    for part in re.split(r"(?=Event\((?:Exercised|Created|Archived)\()", tx):
        m = EV.match(part)
        if not m:
            continue
        kind, _mod, ent, nxt = m.groups()
        s = f"{kind} {ent}" + (f".{nxt}" if kind == "Exercised" else "")
        if kind == "Created" and ent == "Iou":
            val = re.findall(r"RecordField\(value,Some\(Value\(Numeric\(([0-9.]+)\)", part)
            cur = re.findall(r"RecordField\(currency,Some\(Value\(Text\((\w+)\)", part)
            own = re.findall(r"RecordField\(owner,Some\(Value\(Party\((\w+)::", part)
            s += f" {float(val[0]):,.2f} {cur[0]} owned by {own[0]}"
        evs.append(s)
    uid = re.match(r"TransactionWrapper\(Transaction\(([0-9a-f]+)", tx)
    return (uid.group(1) if uid else None), evs


def t1_canton(path):
    if not path or not os.path.exists(path):
        return {"error": "no canton log"}
    txt = open(path, errors="replace").read()
    res, acs, txs = {}, {}, {}
    for line in txt.splitlines():
        if not line.startswith("RESULT\t"):
            continue
        _, k, v = line.split("\t", 2)
        if k.startswith("acs.") and k.endswith(".contract"):
            t, val, cur = v.split("|")
            acs.setdefault(k.split(".")[1], []).append(f"{t} {float(val):,.2f} {cur}" if val else t)
        elif k.startswith("txs.") and k.endswith(".tx"):
            txs.setdefault(k.split(".")[1], []).append(tx_events(v))
        else:
            res[k] = v
    attempts = {}
    for m in re.finditer(r"ATTEMPT-BEGIN\t(\S+)\n(.*?)ATTEMPT-END\t\1", txt, re.S):
        code = re.findall(r"code = '([A-Z_]+)'", m.group(2))
        cause = re.findall(r'cause = "([^"]{0,140})', m.group(2))
        attempts[m.group(1)] = {"result": res.get("attempt." + m.group(1)), "error_code": code[0] if code else None,
                                "cause": cause[0] if cause else None}
    # the trade = the one transaction with Iou transfers in it; the same update id appears on every node that got a part of it
    trade = {}
    for node, lst in txs.items():
        for uid, evs in lst:
            if any("Iou.Transfer" in e for e in evs):
                trade[node] = {"update_id": uid[:16] + "…", "events": evs}
    nodes = ["seller", "buyer", "registrar", "cashbank", "outsider"]
    r = {"canton_version": open(os.path.join(os.path.dirname(path), "canton-version.txt")).read().strip()
         if os.path.exists(os.path.join(os.path.dirname(path), "canton-version.txt")) else None,
         "attempts": attempts, "holdings": {k: v for k, v in res.items() if k.startswith(("before.", "after_failed.", "after_trade."))},
         "contracts_held": {n: acs.get(n, []) for n in nodes}, "transactions_received": {n: len(txs.get(n, [])) for n in nodes},
         "all_transactions": {n: [e for _, e in txs.get(n, [])] for n in nodes},
         "trade_view": {n: trade.get(n) for n in nodes}, "completed": res.get("done") == "ok"}
    same_id = {v["update_id"] for v in trade.values() if v}
    r["one_transaction_id"] = len(same_id) == 1
    has = lambda n, s: bool(r["trade_view"].get(n)) and any(s in e for e in r["trade_view"][n]["events"])
    r["checks"] = {
        "outsider_received_anything": r["transactions_received"]["outsider"] > 0 or len(r["contracts_held"]["outsider"]) > 0,
        "cashbank_sees_bond_leg": has("cashbank", "BOND"), "cashbank_sees_swap": has("cashbank", "Swap"),
        "registrar_sees_cash_leg": has("registrar", "USD"), "registrar_sees_swap": has("registrar", "Swap"),
        "buyer_sees_both_legs": has("buyer", "BOND") and has("buyer", "USD"), "seller_sees_both_legs": has("seller", "BOND") and has("seller", "USD"),
        "short_payment_rejected": (attempts.get("pay_short_98000") or {}).get("result", "").startswith("rejected"),
        "holdings_unchanged_after_failure": res.get("before.Seller") == res.get("after_failed.Seller") and res.get("before.Buyer") == res.get("after_failed.Buyer"),
        "trade_settled": (attempts.get("pay_98500") or {}).get("result") == "accepted",
        # a failed Accept would show up as a second Swap.Accept on some node; the short payment never left the buyer's node
        "failed_attempt_reached_another_node": any(sum(any("Swap.Accept" in ev for ev in evs) for evs in r["all_transactions"][n]) > 1 for n in nodes)
                                              or r["transactions_received"]["outsider"] > 0,
    }
    log("T1 Canton (5 participant nodes): one DvP trade")
    for k in ("before", "after_failed", "after_trade"):
        log(f"  {k:12s} seller: {res.get(k + '.Seller')} | buyer: {res.get(k + '.Buyer')}")
    for k, v in attempts.items():
        log(f"  {k}: {v['result']} {v['error_code'] or ''}")
    for n in nodes:
        tv = r["trade_view"][n]
        log(f"  {n:9s} holds {len(r['contracts_held'][n])} contract(s), received {r['transactions_received'][n]} transaction(s); "
            f"its view of the trade: {tv['events'] if tv else 'nothing'}")
    return r


# ---------- T3: finality readings ----------
def rpc_batch(url, calls):
    body = json.dumps([{"jsonrpc": "2.0", "id": i, "method": m, "params": p} for i, (m, p) in enumerate(calls)]).encode()
    with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=UA), timeout=20) as r:
        return [x.get("result") for x in sorted(json.load(r), key=lambda x: x["id"])]


def head_and_finalized(url):
    a, b = rpc_batch(url, [("eth_getBlockByNumber", ["latest", False]), ("eth_getBlockByNumber", ["finalized", False])])
    h, f = (int(a["number"], 16), int(a["timestamp"], 16)), (int(b["number"], 16), int(b["timestamp"], 16))
    return {"head": h[0], "finalized": f[0], "lag_blocks": h[0] - f[0], "lag_seconds": h[1] - f[1],
            "read_utc": datetime.now(timezone.utc).strftime("%H:%M:%S")}


def t3_finality(samples=8, every=15):
    log("T3 finality, live: how far the finalized block trails the newest block (no keys, public RPCs)")
    eth_url = None
    for u in ETH_RPCS:
        try:
            head_and_finalized(u)
            eth_url = u
            break
        except Exception as e:
            log(f"  {u}: {e}")
    out = {"ethereum_rpc": eth_url, "rayls_rpc": RAYLS_RPC, "ethereum": [], "rayls": []}
    for i in range(samples):
        for key, url in (("ethereum", eth_url), ("rayls", RAYLS_RPC)):
            if not url:
                continue
            try:
                out[key].append(head_and_finalized(url))
            except Exception as e:
                out[key].append({"error": str(e)[:120]})
        if i < samples - 1:
            time.sleep(every)
    for key in ("ethereum", "rayls"):
        ok = [s for s in out[key] if "lag_seconds" in s]
        if ok:
            out[key + "_summary"] = {"samples": len(ok), "lag_seconds_min": min(s["lag_seconds"] for s in ok), "lag_seconds_max": max(s["lag_seconds"] for s in ok),
                                     "lag_blocks_min": min(s["lag_blocks"] for s in ok), "lag_blocks_max": max(s["lag_blocks"] for s in ok),
                                     "first_read_utc": ok[0]["read_utc"], "last_read_utc": ok[-1]["read_utc"]}
            sm = out[key + "_summary"]
            log(f"  {key:8s} {len(ok)} readings {sm['first_read_utc']}-{sm['last_read_utc']} UTC: finalized trails newest by "
                f"{sm['lag_blocks_min']}-{sm['lag_blocks_max']} blocks, {sm['lag_seconds_min']}-{sm['lag_seconds_max']} s")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--canton-log", default="")
    ap.add_argument("--geth-rpc", default="http://127.0.0.1:8645")
    a = ap.parse_args()
    OUT["env"] = {"python": platform.python_version(), "machine": platform.machine(), "system": platform.platform(),
                  "github_run_url": (f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']}" if os.environ.get("GITHUB_RUN_ID") else None),
                  "triggered_by": os.environ.get("GITHUB_TRIGGERING_ACTOR"),
                  "commit": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=HERE).stdout.strip(),
                  "canton_tarball_sha256": os.environ.get("CANTON_SHA256"), "geth_tarball_sha256": os.environ.get("GETH_SHA256"),
                  "contracts": {n: {k: json.load(open(os.path.join(HERE, "contracts", f"{n}.json")))[k] for k in ("compiler", "source_sha256")} for n in ("Token", "DvP")}}
    log(f"Canton vs Ethereum experiment, {STAMP}")
    OUT["tests"]["T1_canton"] = t1_canton(a.canton_log)
    log("T2 Ethereum (geth dev chain): the same DvP trade")
    e = eth_dvp.run(a.geth_rpc, log)
    OUT["env"]["geth_client"] = e["client"]
    OUT["tests"]["T2_ethereum"] = e
    OUT["tests"]["T3_finality"] = t3_finality()

    c = OUT["tests"]["T1_canton"].get("checks", {})
    view = e["outsider_view"]
    legs = {l["token"] for l in view["trade"]["transfer_legs"]}
    OUT["comparison"] = {
        "Another bank on the network sees the trade": {"canton": c.get("outsider_received_anything"), "ethereum": e["outsider_reads_both_legs"]},
        "Cash bank sees the bond leg": {"canton": c.get("cashbank_sees_bond_leg"), "ethereum": "BOND token" in legs},
        "Registrar sees the cash leg": {"canton": c.get("registrar_sees_cash_leg"), "ethereum": "USD token" in legs},
        "Failed attempt visible to others": {"canton": c.get("failed_attempt_reached_another_node"), "ethereum": view["failed_attempt"]["status"] == 0 and view["failed_attempt"]["sender"] == "buyer"},
        "Both legs or neither": {"canton": c.get("short_payment_rejected") and c.get("holdings_unchanged_after_failure") and c.get("trade_settled"),
                                 "ethereum": e["atomic_failure"] and e["trade_status"] == 1},
    }
    log("\nresult table (Y = yes)")
    for k, v in OUT["comparison"].items():
        log(f"  {k:44s} Canton={'Y' if v['canton'] else 'n'} Ethereum={'Y' if v['ethereum'] else 'n'}")
    os.makedirs(os.path.join(HERE, "data"), exist_ok=True)
    os.makedirs(os.path.join(HERE, "runs"), exist_ok=True)
    json.dump(OUT, open(os.path.join(HERE, "data", f"run-{STAMP}.json"), "w"), indent=1, default=str)
    open(os.path.join(HERE, "runs", f"{STAMP}.log"), "w").write("\n".join(LOG) + "\n")


if __name__ == "__main__":
    main()
