"""How far does the block a chain calls final trail its newest block? Live reading on public mainnets (standard library only).

Every EVERY seconds for MINUTES minutes: ask each chain's public RPC for its newest and its finalized block in one batch request.
This measures the gap that a bank's payment system sees over RPC while the network runs normally. It does not measure how consensus
behaves under a network split or added delay. On a chain where the two blocks are the same, a payment is final as soon as it is in a block.

    python3 finality.py --minutes 25 --every 15
Writes data/finality-<time>.json and runs/finality-<time>.log. No keys, no accounts. Ethereum finalizes once per epoch (6.4 min), so a
window shorter than one epoch would see only part of its up and down; 25 minutes covers about four epochs."""
import argparse, json, os, platform, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

EVM = {"Ethereum": ["https://ethereum-rpc.publicnode.com", "https://eth.drpc.org"], "Base": ["https://mainnet.base.org", "https://base-rpc.publicnode.com"],
       "Arc": ["https://rpc.mainnet.arc.io", "https://arc.drpc.org"], "Tempo": ["https://rpc.tempo.xyz", "https://rpc.mainnet.tempo.xyz"],
       "Rayls Public Chain": ["https://mainnet-rpc.rayls.com"]}
SOLANA = "https://api.mainnet-beta.solana.com"
CHAIN_IDS = {"Ethereum": 1, "Base": 8453, "Arc": 5042, "Tempo": 4217}
UA = {"Content-Type": "application/json", "User-Agent": "rayls-verify/bank-stablecoin-payments"}
LOG = []


def log(s):
    print(s, flush=True); LOG.append(s)


def batch(url, calls):
    body = json.dumps([{"jsonrpc": "2.0", "id": i, "method": m, "params": p} for i, (m, p) in enumerate(calls)]).encode()
    with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=UA), timeout=12) as r:
        return [x["result"] for x in sorted(json.load(r), key=lambda x: x["id"])]


def read(name, url):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        if name == "Solana":
            new, fin = batch(url, [("getSlot", [{"commitment": "processed"}]), ("getSlot", [{"commitment": "finalized"}])])
            return {"utc": now, "at": time.time(), "newest": new, "finalized": fin, "blocks_behind": max(0, new - fin)}
        a, b = batch(url, [("eth_getBlockByNumber", [t, False]) for t in ("latest", "finalized")])
        n, f = [(int(x["number"], 16), int(x["timestamp"], 16)) for x in (a, b)]
        return {"utc": now, "newest": n[0], "finalized": f[0], "blocks_behind": max(0, n[0] - f[0]), "seconds_behind": max(0, n[1] - f[1])}
    except Exception as e:
        return {"utc": now, "error": str(e)[:120]}


def summary(name, rows):
    ok = [r for r in rows if "newest" in r]
    if not ok: return None
    if name == "Solana":  # slots carry no comparable timestamp over RPC: use the slot time measured over this session
        slot = (ok[-1]["at"] - ok[0]["at"]) / (ok[-1]["newest"] - ok[0]["newest"])
        for r in ok: r["seconds_behind"] = round(r["blocks_behind"] * slot, 2)
    med = lambda v: sorted(v)[len(v) // 2]
    s, b = [r["seconds_behind"] for r in ok], [r["blocks_behind"] for r in ok]
    return {"readings": len(ok), "errors": len(rows) - len(ok), "newest_was_final": sum(x == 0 for x in b), "seconds_min": min(s), "seconds_median": med(s), "seconds_max": max(s),
            "blocks_min": min(b), "blocks_median": med(b), "blocks_max": max(b), "distinct_newest_blocks": len({r["newest"] for r in ok})}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--minutes", type=float, default=25); ap.add_argument("--every", type=float, default=15); a = ap.parse_args()
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H%M%SZ") + "-" + platform.machine()
    urls = {}
    for name, cand in EVM.items():
        for u in cand:
            try:
                cid = int(batch(u, [("eth_chainId", [])])[0], 16)
                assert cid == CHAIN_IDS.get(name, cid), f"chain id {cid}"
                if "error" not in read(name, u): urls[name] = u; break
            except Exception as e: log(f"{name} {u}: {str(e)[:100]}")
    urls["Solana"] = SOLANA
    log(f"Finality reading {stamp}: every {a.every:g} s for {a.minutes:g} min"); [log(f"  {k}: {v}") for k, v in urls.items()]
    rows = {k: [] for k in urls}; t0 = time.time()
    with ThreadPoolExecutor(len(urls)) as ex:
        for i in range(int(a.minutes * 60 // a.every) + 1):
            for k, r in zip(urls, ex.map(lambda kv: read(*kv), urls.items())): rows[k].append(r)
            log(f"{rows['Ethereum'][-1]['utc'][11:19]}  blocks behind: " + ", ".join(f"{k} {r[-1].get('blocks_behind', 'no answer')}" for k, r in rows.items()))
            time.sleep(max(0, t0 + (i + 1) * a.every - time.time()))
    out = {"stamp_utc": stamp, "every_seconds": a.every, "minutes": a.minutes, "rpc": urls, "summary": {k: summary(k, r) for k, r in rows.items()}, "readings": rows}
    for k, s in out["summary"].items():
        if s: log(f"{k}: newest block already final in {s['newest_was_final']} of {s['readings']} readings; seconds behind {s['seconds_min']}-{s['seconds_max']} (median {s['seconds_median']}), blocks {s['blocks_min']}-{s['blocks_max']}")
    if os.environ.get("GITHUB_RUN_ID"):
        out["github_run_url"] = f"https://github.com/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']}"; out["commit"] = os.environ.get("GITHUB_SHA")
    os.makedirs("data", exist_ok=True); os.makedirs("runs", exist_ok=True)
    json.dump(out, open(f"data/finality-{stamp}.json", "w"), indent=0); open(f"runs/finality-{stamp}.log", "w").write("\n".join(LOG) + "\n")


if __name__ == "__main__":
    main()
