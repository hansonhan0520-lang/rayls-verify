"""What anyone can read about a bank-issued token on Ethereum mainnet (standard library only).

The DvP test in experiment.py runs on a geth dev chain. This script checks the same visibility on Ethereum mainnet,
with a real bank token: SG-FORGE's EUR CoinVertible (EURCV), contract 0x5F7827FDeb7c20b443265Fc2F40845B715385Ff2
(address published by SG-FORGE). It reads every Transfer event in a fixed past window with plain public RPC
calls, no account and no key, and reports only totals: how many transfers, how many distinct addresses, and that
each event carries sender, receiver and amount in clear. No address is written out.

    python3 eurcv_mainnet.py --start 2026-12-14T00:00:00Z --end 2026-12-15T00:00:00Z
Writes data/eurcv-mainnet-<start>_<end>.json. The window is in the past, so a rerun gives the same numbers.
"""
import argparse, json, time, urllib.request
from datetime import datetime, timezone

RPCS = ["https://rpc.flashbots.net", "https://rpc.mevblocker.io", "https://ethereum-rpc.publicnode.com"]  # publicnode refuses log queries without a token
SMALL = "https://eth.drpc.org"  # free plan: log queries of at most 100 blocks
EURCV = "0x5F7827FDeb7c20b443265Fc2F40845B715385Ff2"
TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"  # keccak("Transfer(address,address,uint256)")
ZERO = "0x" + "0" * 40
UA = {"Content-Type": "application/json", "User-Agent": "rayls-verify/canton-vs-ethereum"}


def rpc(url, method, params):
    """Try `url` first, then the other public endpoints: each refuses some methods (publicnode: logs; flashbots: eth_call)."""
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    err = None
    for attempt in range(4):  # public endpoints throttle bursts (403/429): back off and retry
        for u in [url] + [x for x in RPCS if x != url]:
            try:
                time.sleep(0.25)
                with urllib.request.urlopen(urllib.request.Request(u, data=body, headers=UA), timeout=30) as r:
                    j = json.load(r)
                if "error" in j:
                    raise RuntimeError(j["error"])
                return j["result"]
            except Exception as e:
                err = e
        time.sleep(5 * 2 ** attempt)
    raise RuntimeError(f"{method}: {err}")


def get_logs(url, b, e):
    q = lambda x, y: [{"address": EURCV, "topics": [TRANSFER], "fromBlock": hex(x), "toBlock": hex(y)}]
    try:
        return rpc(url, "eth_getLogs", q(b, e))
    except Exception:  # every wide-range endpoint refused: fall back to 100-block requests
        out = []
        for x in range(b, e + 1, 100):
            body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "eth_getLogs", "params": q(x, min(x + 99, e))}).encode()
            with urllib.request.urlopen(urllib.request.Request(SMALL, data=body, headers=UA), timeout=30) as r:
                out += json.load(r)["result"]
        return out


def block_at(url, ts):
    """First block with timestamp >= ts."""
    hi = int(rpc(url, "eth_blockNumber", []), 16)
    lo = 15_600_000  # after the merge; public nodes prune older history
    while lo < hi:
        mid = (lo + hi) // 2
        if int(rpc(url, "eth_getBlockByNumber", [hex(mid), False])["timestamp"], 16) < ts:
            lo = mid + 1
        else:
            hi = mid
    return lo


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2026-12-14T00:00:00Z")
    ap.add_argument("--end", default="2026-12-15T00:00:00Z")
    ap.add_argument("--chunk", type=int, default=1000)
    a = ap.parse_args()
    ts = lambda s: int(datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())
    url = None
    for u in RPCS:
        try:
            rpc(u, "eth_blockNumber", [])
            url = u
            break
        except Exception as e:
            print(u, e)
    first, last = block_at(url, ts(a.start)), block_at(url, ts(a.end)) - 1
    dec = int(rpc(url, "eth_call", [{"to": EURCV, "data": "0x313ce567"}, "latest"]), 16)
    supply = int(rpc(url, "eth_call", [{"to": EURCV, "data": "0x18160ddd"}, "latest"]), 16)  # public nodes refuse old state
    logs = []
    b = first
    while b <= last:
        e = min(b + a.chunk - 1, last)
        logs += get_logs(url, b, e)
        b = e + 1
    rows = []
    for l in logs:
        frm, to = "0x" + l["topics"][1][-40:], "0x" + l["topics"][2][-40:]
        rows.append((frm, to, int(l["data"], 16), l["transactionHash"]))
    plain = [r for r in rows if ZERO not in (r[0], r[1])]
    out = {
        "token": "EURCV (EUR CoinVertible, SG-FORGE)", "contract": EURCV, "rpc": url,
        "window_utc": [a.start, a.end], "blocks": [first, last], "decimals": dec,
        "total_supply_when_read": supply / 10 ** dec,
        "transfer_events": len(rows), "transactions": len({r[3] for r in rows}),
        "mints": sum(r[0] == ZERO for r in rows), "burns": sum(r[1] == ZERO for r in rows),
        "plain_transfers": len(plain),
        "distinct_addresses_in_plain_transfers": len({x for r in plain for x in r[:2]}),
        "eurcv_moved_in_plain_transfers": round(sum(r[2] for r in plain) / 10 ** dec, 2),
        "every_event_shows_sender_receiver_amount": all(len(r[0]) == 42 and len(r[1]) == 42 for r in rows),
        "read_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    import os
    if os.environ.get("GITHUB_RUN_ID"):
        out["github_run_url"] = f"https://github.com/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
    os.makedirs("data", exist_ok=True)
    name = f"data/eurcv-mainnet-{a.start[:10]}_{a.end[:10]}.json"
    json.dump(out, open(name, "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
