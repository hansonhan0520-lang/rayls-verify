#!/usr/bin/env python3
"""Large RLS transfers on Ethereum and BSC since 2026-11-08 (read-only).

Reads Transfer events of RLS with eth_getLogs over public RPCs and keeps transfers of at
least MIN RLS. Writes data/big_transfers.csv and runs/<time>-big-transfers.txt. Used to look
for the source of the ~50M steps in the transparency portal's circulating supply in November.
"""
import csv, json, os, time, urllib.request
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
MIN = 5_000_000
SINCE = int(datetime(2026, 11, 8, tzinfo=timezone.utc).timestamp())
TOPIC = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
CHAINS = [
    ("ethereum", ["https://mainnet.gateway.tenderly.co", "https://eth.drpc.org", "https://1rpc.io/eth", "https://ethereum-rpc.publicnode.com"], "0xb5f7b021a78f470d31d762c1dda05ea549904fbd", 4000),
    ("bsc", ["https://bsc-dataseed.bnbchain.org", "https://bsc.drpc.org", "https://1rpc.io/bnb", "https://bsc-rpc.publicnode.com"], "0x17ea10b6ae4fde59fdbf471bd28ab9710f508816", 4000),
]
LOG = []


def log(s):
    LOG.append(s)
    print(s, flush=True)


def rpc(urls, method, params):
    last = None
    for u in urls:
        for i in range(4):
            try:
                body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
                with urllib.request.urlopen(urllib.request.Request(u, data=body, headers={"Content-Type": "application/json", "User-Agent": "rayls-verify"}), timeout=60) as r:
                    j = json.load(r)
                if "error" in j:
                    raise RuntimeError(str(j["error"])[:200])
                return j["result"]
            except Exception as e:
                last = e
                time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"{method} failed: {last}")


def block_at(urls, ts, head):
    lo, hi = 1, head
    while lo < hi:
        mid = (lo + hi) // 2
        t = int(rpc(urls, "eth_getBlockByNumber", [hex(mid), False])["timestamp"], 16)
        if t < ts:
            lo = mid + 1
        else:
            hi = mid
    return lo


def main():
    rows = []
    for name, urls, token, step in CHAINS:
        head = int(rpc(urls, "eth_blockNumber", []), 16)
        now = int(rpc(urls, "eth_getBlockByNumber", [hex(head), False])["timestamp"], 16)
        old = int(rpc(urls, "eth_getBlockByNumber", [hex(head - 10000), False])["timestamp"], 16)
        start = max(1, head - int((now - SINCE) / ((now - old) / 10000) * 1.02))
        log(f"{name}: blocks {start}..{head}")
        b, times = start, {}
        while b <= head:
            e = min(b + step - 1, head)
            try:
                logs = rpc(urls, "eth_getLogs", [{"address": token, "fromBlock": hex(b), "toBlock": hex(e), "topics": [TOPIC]}])
            except Exception as ex:
                if step > 500:
                    step //= 2
                    continue
                raise
            for l in logs:
                v = int(l["data"], 16) / 1e18
                if v < MIN:
                    continue
                bn = int(l["blockNumber"], 16)
                if bn not in times:
                    times[bn] = int(rpc(urls, "eth_getBlockByNumber", [hex(bn), False])["timestamp"], 16)
                rows.append({"chain": name, "time_utc": datetime.fromtimestamp(times[bn], timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                             "block": bn, "from": "0x" + l["topics"][1][-40:], "to": "0x" + l["topics"][2][-40:],
                             "amount": f"{v:.2f}", "tx": l["transactionHash"]})
            b = e + 1
    rows.sort(key=lambda r: r["time_utc"])
    os.makedirs(os.path.join(HERE, "data"), exist_ok=True)
    os.makedirs(os.path.join(HERE, "runs"), exist_ok=True)
    with open(os.path.join(HERE, "data", "big_transfers.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["chain", "time_utc", "block", "from", "to", "amount", "tx"])
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        log(f"{r['chain']:8s} {r['time_utc']} {float(r['amount']):>16,.0f}  {r['from']} -> {r['to']}  {r['tx']}")
    open(os.path.join(HERE, "runs", time.strftime("%Y-%m-%dT%H%MZ", time.gmtime()) + "-big-transfers.txt"), "w").write("\n".join(LOG) + "\n")


if __name__ == "__main__":
    main()
