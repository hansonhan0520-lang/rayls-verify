"""Longer finality reading for the Canton vs Ethereum article (standard library only).

Every EVERY seconds for MINUTES minutes, read the newest and the finalized block from Ethereum mainnet and the
Rayls Public Chain mainnet in one batch request per chain, and record how far the finalized block trails the newest.

Why longer than the 2-minute reading inside experiment.py: Ethereum finalizes once per epoch (32 slots, 6.4 min),
so the gap between the newest and the finalized block rises and falls in a sawtooth. A window shorter than one
epoch sees only part of it. 25 minutes covers about four epochs.

    python3 finality.py --minutes 25 --every 15
Writes data/finality-<time>.json and runs/finality-<time>.log. Public RPCs only; no keys, no accounts.
"""
import argparse, json, platform, time, urllib.request
from datetime import datetime, timezone

ETH_RPCS = ["https://ethereum-rpc.publicnode.com", "https://eth.drpc.org", "https://rpc.flashbots.net"]
RAYLS_RPC = "https://mainnet-rpc.rayls.com"
UA = {"Content-Type": "application/json", "User-Agent": "rayls-verify/canton-vs-ethereum"}
LOG = []


def log(s):
    print(s, flush=True)
    LOG.append(s)


def rpc_batch(url, calls):
    body = json.dumps([{"jsonrpc": "2.0", "id": i, "method": m, "params": p} for i, (m, p) in enumerate(calls)]).encode()
    with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=UA), timeout=20) as r:
        return [x.get("result") for x in sorted(json.load(r), key=lambda x: x["id"])]


def head_and_finalized(url):
    a, b = rpc_batch(url, [("eth_getBlockByNumber", ["latest", False]), ("eth_getBlockByNumber", ["finalized", False])])
    h, f = (int(a["number"], 16), int(a["timestamp"], 16)), (int(b["number"], 16), int(b["timestamp"], 16))
    return {"utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "head": h[0], "finalized": f[0],
            "lag_blocks": h[0] - f[0], "lag_seconds": h[1] - f[1]}


def summary(rows):
    ok = [r for r in rows if "lag_seconds" in r]
    if not ok:
        return None
    fin = []
    for r in ok:
        if not fin or fin[-1] != r["finalized"]:
            fin.append(r["finalized"])
    lags = sorted(r["lag_seconds"] for r in ok)
    return {"readings": len(ok), "errors": len(rows) - len(ok), "first_utc": ok[0]["utc"], "last_utc": ok[-1]["utc"],
            "lag_seconds_min": lags[0], "lag_seconds_median": lags[len(lags) // 2], "lag_seconds_max": lags[-1],
            "lag_blocks_min": min(r["lag_blocks"] for r in ok), "lag_blocks_max": max(r["lag_blocks"] for r in ok),
            "distinct_finalized_blocks": len(set(r["finalized"] for r in ok)), "finalized_advances": len(fin) - 1}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=25)
    ap.add_argument("--every", type=float, default=15)
    a = ap.parse_args()
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H%M%SZ") + "-" + platform.machine()
    eth = None
    for u in ETH_RPCS:
        try:
            head_and_finalized(u)
            eth = u
            break
        except Exception as e:
            log(f"{u}: {e}")
    log(f"Finality reading {stamp}: every {a.every:g} s for {a.minutes:g} min; Ethereum via {eth}, Rayls via {RAYLS_RPC}")
    out = {"stamp_utc": stamp, "every_seconds": a.every, "minutes": a.minutes, "ethereum_rpc": eth, "rayls_rpc": RAYLS_RPC,
           "ethereum": [], "rayls": []}
    n = int(a.minutes * 60 // a.every) + 1
    t0 = time.time()
    for i in range(n):
        for key, url in (("ethereum", eth), ("rayls", RAYLS_RPC)):
            try:
                r = head_and_finalized(url)
            except Exception as e:
                r = {"utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "error": str(e)[:120]}
            out[key].append(r)
        e, r = out["ethereum"][-1], out["rayls"][-1]
        log(f"{e['utc'][11:19]}  ethereum finalized {e.get('finalized')} trails newest by {e.get('lag_blocks')} blocks, "
            f"{e.get('lag_seconds')} s  |  rayls trails by {r.get('lag_blocks')} blocks, {r.get('lag_seconds')} s")
        time.sleep(max(0, t0 + (i + 1) * a.every - time.time()))
    for key in ("ethereum", "rayls"):
        out[key + "_summary"] = s = summary(out[key])
        log(f"{key}: {s}")
    import os
    os.makedirs("data", exist_ok=True); os.makedirs("runs", exist_ok=True)
    env = {k: os.environ.get(k) for k in ("GITHUB_RUN_ID", "GITHUB_SHA")}
    if env["GITHUB_RUN_ID"]:
        out["github_run_url"] = f"https://github.com/{os.environ.get('GITHUB_REPOSITORY')}/actions/runs/{env['GITHUB_RUN_ID']}"
        out["commit"] = env["GITHUB_SHA"]
    json.dump(out, open(f"data/finality-{stamp}.json", "w"), indent=1)
    open(f"runs/finality-{stamp}.log", "w").write("\n".join(LOG) + "\n")


if __name__ == "__main__":
    main()
