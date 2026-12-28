"""What can anyone compute about the holders of a bank-issued stablecoin on public Ethereum? (standard library only)

Token: EUR CoinVertible (EURCV), issued by SG-FORGE, a Societe Generale company; contract 0x5F7827FDeb7c20b443265Fc2F40845B715385Ff2.
For one fixed past week the script reads every Transfer event, adds up the change in position of every address that sent or received
EURCV, and then checks each result against the token's own balance record at the first and the last block of the week.
Only totals and shortened addresses are written out; no address is linked to a name.

    python3 eurcv_positions.py --start 2026-12-21T00:00:00Z --end 2026-12-28T00:00:00Z
Writes data/eurcv-positions-<start>_<end>.json. The window is in the past, so a rerun gives the same numbers."""
import argparse, collections, json, os, time, urllib.request
from datetime import datetime, timezone

LOGS = ["https://rpc.flashbots.net", "https://rpc.mevblocker.io", "https://eth-mainnet.public.blastapi.io"]
STATE = ["https://eth-mainnet.public.blastapi.io", "https://eth.drpc.org"]  # answer balance questions about past blocks
TOKEN = "0x5F7827FDeb7c20b443265Fc2F40845B715385Ff2"
TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"  # keccak("Transfer(address,address,uint256)")
ZERO = "0x" + "0" * 40
UA = {"Content-Type": "application/json", "User-Agent": "rayls-verify/bank-stablecoin-payments"}


def rpc(urls, method, params):
    body, err = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(), None
    for attempt in range(6):
        for u in urls:
            try:
                time.sleep(0.12)
                with urllib.request.urlopen(urllib.request.Request(u, data=body, headers=UA), timeout=30) as r: j = json.load(r)
                if "error" in j: raise RuntimeError(j["error"])
                return j["result"]
            except Exception as e: err = e
        time.sleep(3 * 2 ** attempt)
    raise RuntimeError(f"{method}: {err}")


def first_block_at(ts):
    hi = int(rpc(STATE, "eth_blockNumber", []), 16); lo = hi - 400_000
    while lo < hi:
        mid = (lo + hi) // 2
        if int(rpc(STATE, "eth_getBlockByNumber", [hex(mid), False])["timestamp"], 16) >= ts: hi = mid
        else: lo = mid + 1
    return lo


def balance(addr, block):
    return int(rpc(STATE, "eth_call", [{"to": TOKEN, "data": "0x70a08231" + "0" * 24 + addr[2:]}, hex(block)]), 16)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--start", default="2026-12-21T00:00:00Z"); ap.add_argument("--end", default="2026-12-28T00:00:00Z"); a = ap.parse_args()
    ts = lambda s: int(datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())
    b0, b1 = first_block_at(ts(a.start)), first_block_at(ts(a.end)) - 1
    dec = int(rpc(STATE, "eth_call", [{"to": TOKEN, "data": "0x313ce567"}, "latest"]), 16); unit = 10 ** dec
    logs, step = [], 2000
    for x in range(b0, b1 + 1, step):
        logs += rpc(LOGS, "eth_getLogs", [{"address": TOKEN, "topics": [TRANSFER], "fromBlock": hex(x), "toBlock": hex(min(x + step - 1, b1))}])
    assert len({(l["transactionHash"], l["logIndex"]) for l in logs}) == len(logs), "a log was read twice"
    change, plain, moved, minted, burned = collections.Counter(), 0, 0, 0, 0
    for l in logs:
        s, r, v = "0x" + l["topics"][1][-40:], "0x" + l["topics"][2][-40:], int(l["data"], 16)
        change[s] -= v; change[r] += v
        if s == ZERO: minted += v
        elif r == ZERO: burned += v
        else: plain += 1; moved += v
    holders = sorted(x for x in change if x != ZERO)
    rows, ok = [], 0
    for h in holders:
        before, after = balance(h, b0 - 1), balance(h, b1); match = before + change[h] == after; ok += match
        rows.append({"address": h[:6] + "…" + h[-4:], "before": before / unit, "change_from_public_events": change[h] / unit, "after": after / unit, "match": match})
    rows.sort(key=lambda r: -abs(r["change_from_public_events"]))
    supply = int(rpc(STATE, "eth_call", [{"to": TOKEN, "data": "0x18160ddd"}, hex(b1)]), 16)
    out = {"token": "EURCV", "contract": TOKEN, "window": [a.start, a.end], "blocks": [b0, b1], "read_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "transfers_between_holders": plain, "amount_moved_between_holders": moved / unit, "minted": minted / unit, "burned": burned / unit, "supply_at_end": supply / unit,
           "addresses_that_moved_EURCV": len(holders), "position_rebuilt_and_equal_to_balance_record": ok, "addresses": rows}
    if os.environ.get("GITHUB_RUN_ID"): out["github_run_url"] = f"https://github.com/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
    os.makedirs("data", exist_ok=True)
    json.dump(out, open(f"data/eurcv-positions-{a.start[:10]}_{a.end[:10]}.json", "w"), indent=1, ensure_ascii=False)
    print(json.dumps({k: v for k, v in out.items() if k != "addresses"}, indent=1))
    assert ok == len(holders), "some positions did not match"


if __name__ == "__main__":
    main()
