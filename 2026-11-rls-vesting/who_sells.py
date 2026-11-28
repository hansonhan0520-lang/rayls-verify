#!/usr/bin/env python3
"""Who moved RLS to exchanges and DEX pools recently, and did any large holder move (read-only).

Ethereum: every RLS Transfer since 2026-10-15. Reports
  - outflows of the 50 largest holders (Blockscout list, 28 Nov 2026),
  - deposits into labelled exchange wallets, through their deposit addresses, by depositor,
  - DEX pools found among the busiest counterparties, and net sells into them by address,
  - where the wallets behind the November ~50M steps got their RLS (since TGE).
BSC: net senders and pools over the last 4 days.
Writes runs/<time>-who-sells.txt and data/who_sells.json.
"""
import json, os, time, urllib.request
from collections import defaultdict
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
TOPIC = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
ETH = ["https://eth.drpc.org", "https://mainnet.gateway.tenderly.co", "https://1rpc.io/eth", "https://ethereum-rpc.publicnode.com"]
BSC = ["https://bsc-dataseed.bnbchain.org", "https://bsc.drpc.org", "https://1rpc.io/bnb", "https://bsc-rpc.publicnode.com"]
RLS_ETH = "0xb5f7b021a78f470d31d762c1dda05ea549904fbd"
RLS_BSC = "0x17ea10b6ae4fde59fdbf471bd28ab9710f508816"

EXCH = {  # Blockscout / OLI labels seen on the RLS holder list, plus well-known Binance hot wallets
    "0xa9d1e08c7793af67e9d92fe308d5697fb81d3e43": "Coinbase hot wallet",
    "0xcd531ae9efcce479654c4926dec5f6209531ca7b": "Coinbase Prime 1",
    "0x0d0707963952f2fba59dd06f2b425ace40b492fe": "Gate.io",
    "0x7dafba1d69f6c01ae7567ffd7b046ca03b706f83": "Kraken 245",
    "0xd2dd7b597fd2435b6db61ddf48544fd931e6869f": "Kraken 246",
    "0x9642b23ed1e01df1092b92641051881a322f5d4e": "MEXC 21",
    "0x28c6c06298d514db089934071355e5743bf21d60": "Binance 14",
    "0x21a31ee1afc51d94c2efccaa2092ad1028285549": "Binance 15",
    "0xdfd5293d8e347dfe59e90efd55b2956a1343963d": "Binance 16",
    "0xf977814e90da44bfa03b6295a0616a897441acec": "Binance 8",
}
KNOWN = {
    "0x3ea6bac7d4138bcc126d0f17ae10122b3620aba6": "LayerZero OFT adapter (bridge)",
    "0x98733289d202782d3f748048722bd4402aee5495": "Foundation linear-release Safe",
    "0x3c9d7bb7f8a73d8839f880cac9d2d214d4d6b1e4": "Foundation monthly-release Safe",
    "0x7cb325d864eaa3012b9f6bc7c0fd8ac4074bc72c": "Safe behind Nov ~50M steps",
    "0x5001f0bfc446a6c9bd39bc4c6c8233b28969687e": "relay to Coinbase Prime 1",
    "0xe212109e67f46362bedf9e6490bc704a34473fae": "Oct 2x50M recipient",
    "0x9598911dc215be7037e880b607660d95be8f0204": "daily ~10M from Coinbase Prime 1",
    "0x0000000000000000000000000000000000000000": "mint/burn",
}
TOP = """0xe2fF350EeB6EF5B9B9E274c6C2b012013E292F5A 0x3077e6D294C6A152C34aaf3a5Fe415Ec628Cfb27 0x98733289d202782D3F748048722bd4402aEe5495
0xd5625046745324E7c575D66AbB42BF3bA4eCDd2F 0xD999891577c13033F0F5b2cD0444b4985Bebb875 0x9CBd5dcE98CE139e685bfB4F739d05Cd23A3d32E
0xB2bbc9A8E883c4808eC622BA8EE41DCa3DE1e358 0x3A0cA566e98CD70B8bF9b6812e7C6171CfDf7563 0x0F0C6455A6Ebec84aD85EF2252FC790B8a1a560b
0x4E6f32ED95f478C0502E395bA80d673367C72D60 0xEA8D3f17B4A83E988995eFd788aA8e603AE4EBB9 0xD2448737944192E0E1cD7679473ea242FD7ec612
0xc1d9861A7Da6De4C4Dc667d6bb6c71a366f1FB6D 0x5FC87171aC805F099Aa0A196bE83458309d9F0a5 0x712b4eDaB6ef7DF1b07848dbe2376f4b24484D20
0xB6C7B465E006Ac4A78B5b1f746264dC8BfaEEFB4 0x72CFD95363421A733d140fB8582551019BC936A9 0xb01CD84c4efDc0C1200872d863F258f520A09B1b
0xED9Ab5BC05A0152B9dC2f7902e8369Af7bC18771 0x15Da7556D5ED888306839bed06f868AeaeDCb0d7 0x9a89a744A56B1aC68aef5b5a35F84d8F99DDD590
0x4cAd1efBFd5F0848E0c3c14FAb23F92b2FA81F17 0x93cb586b5B7cf4a3cB02C3660d23332c1aF1fDc4 0x2E0480117AC2D52ddbd1C4c142089298F4A3Be50
0xbE35d89b6b02144ed6545A81C37826B19d049760 0x9d782F7900a835300F2A5a7b7204757D8493b724 0x77C104c1CB0737FfE96eB05c00B7bbb278481156
0x76375b6DEe803955fB03BD0382E0802176824BB0 0xc3C03F9AF815bc3C4211334E309498FbeD21579e 0xFF7bDA3a0FE310762756F67A8dAb3Cb8a8323f6D
0xD8160E1Abc03C2d03F7B68Ee67Dd0d0005b4E21d 0xc5D93FDA3c0C4dFc5DF76f9f4312d9515DB56b23 0xA4C5456224818d8d708AF1045FA0B21620a9569d
0x8efe8122dbcf3ea238Fe60A226CBD1333c04A09f 0x851dEa04f358dA101B2bd5159fdaeFca74F368b1 0x760Fe39A616e8ED1D02F6793e14B51bc0c79d007
0x7597a7446a952AB1de7Ea7a5Ab6ACc134c0Eaf66 0xee8e308EdBC88A5DADbB7b6b718b2D71193AfcCD 0xAe4122384880b1727342ED7A9C046c50Cb9623b5
0xE2Ebd114D510b25024AC6A3737B27b59EB16f8Cb 0xde2d72A94396Eb979c6A7c696750707868D8996D 0xb1D4Fc0043d2f20C37D487A2C5e31a60c1D8811A
0xa96e9b7A2e297D3FFB8ed1F680470A0232B75878""".lower().split()
LOG = []
OUTF = os.path.join(HERE, "runs", time.strftime("%Y-%m-%dT%H%MZ", time.gmtime()) + "-who-sells.txt")
os.makedirs(os.path.dirname(OUTF), exist_ok=True)


def log(s=""):
    LOG.append(s)
    print(s, flush=True)
    open(OUTF, "a").write(s + "\n")


def bs(path):
    """Blockscout public REST (eth.blockscout.com), all pages."""
    items, q = [], ""
    for _ in range(40):
        req = urllib.request.Request("https://eth.blockscout.com/api/v2" + path + q, headers={"User-Agent": "rayls-verify"})
        for i in range(4):
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    j = json.load(r)
                break
            except Exception:
                time.sleep(3 * (i + 1))
        else:
            raise RuntimeError("blockscout failed " + path)
        items += j.get("items", [])
        n = j.get("next_page_params")
        if not n:
            break
        q = ("&" if "?" in path else "?") + "&".join(f"{k}={v}" for k, v in n.items())
        time.sleep(0.5)
    return items


def rpc(urls, method, params, tries=3):
    last = None
    for u in urls:
        for i in range(tries):
            try:
                body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
                req = urllib.request.Request(u, data=body, headers={"Content-Type": "application/json", "User-Agent": "rayls-verify"})
                with urllib.request.urlopen(req, timeout=60) as r:
                    j = json.load(r)
                if "error" in j:
                    raise RuntimeError(str(j["error"])[:200])
                return j["result"]
            except Exception as e:
                last = e
                time.sleep(1 + i)
    raise RuntimeError(f"{method} failed: {last}")


def ts(urls, b):
    return int(rpc(urls, "eth_getBlockByNumber", [hex(b), False])["timestamp"], 16)


def start_block(urls, since):
    head = int(rpc(urls, "eth_blockNumber", []), 16)
    now, old = ts(urls, head), ts(urls, head - 20000)
    return max(1, head - int((now - since) / ((now - old) / 20000) * 1.01)), head


def get_logs(urls, token, a, b, step, topics):
    out, x = [], a
    while x <= b:
        y = min(x + step - 1, b)
        try:
            out += rpc(urls, "eth_getLogs", [{"address": token, "fromBlock": hex(x), "toBlock": hex(y), "topics": topics}], tries=2)
            x = y + 1
        except Exception:
            if step <= 250:
                raise
            step //= 2
    return out


def parse(l):
    return {"from": "0x" + l["topics"][1][-40:], "to": "0x" + l["topics"][2][-40:], "v": int(l["data"], 16) / 1e18,
            "block": int(l["blockNumber"], 16), "tx": l["transactionHash"]}


def name(a):
    return EXCH.get(a) or KNOWN.get(a) or (f"top holder #{TOP.index(a) + 1}" if a in TOP else "")


def is_pool(urls, a):
    if rpc(urls, "eth_getCode", [a, "latest"]) in ("0x", "0x0"):
        return None
    got = []
    for sel in ("0x0dfe1681", "0xd21220a7"):  # token0(), token1()
        try:
            r = rpc(urls, "eth_call", [{"to": a, "data": sel}, "latest"], tries=1)
            got.append("0x" + r[-40:] if r and len(r) >= 66 else None)
        except Exception:
            got.append(None)
    return got if all(got) else "contract"


def fm(v):
    return f"{v / 1e6:,.2f}M"


def day(urls, cache, b):
    k = b // 2000
    if k not in cache:
        cache[k] = ts(urls, k * 2000)
    return datetime.fromtimestamp(cache[k], timezone.utc).strftime("%m-%d")


def flows(urls, token, rows, label):
    inn, out, cnt = defaultdict(float), defaultdict(float), defaultdict(int)
    for r in rows:
        out[r["from"]] += r["v"]; inn[r["to"]] += r["v"]; cnt[r["from"]] += 1; cnt[r["to"]] += 1
    busiest = sorted(cnt, key=lambda a: -cnt[a])[:25]
    pools = {}
    for a in busiest:
        p = is_pool(urls, a)
        if isinstance(p, list) and token in p:
            pools[a] = p
    log(f"\n[{label}] DEX pools among the 25 busiest addresses: " + (", ".join(pools) or "none"))
    for p in pools:
        log(f"  pool {p}: RLS in (sells) {fm(inn[p])}, RLS out (buys) {fm(out[p])}, net into pool {fm(inn[p] - out[p])}")
    net = defaultdict(float)
    for r in rows:
        if r["to"] in pools:
            net[r["from"]] += r["v"]
        if r["from"] in pools:
            net[r["to"]] -= r["v"]
    log(f"[{label}] largest net sellers into DEX pools (sent to pool minus received from pool):")
    for a in sorted(net, key=lambda a: -net[a])[:12]:
        if net[a] > 0:
            log(f"  {a} {fm(net[a]):>10} {name(a)}")
    log(f"[{label}] largest net senders overall (out minus in):")
    for a in sorted(set(inn) | set(out), key=lambda a: inn[a] - out[a])[:20]:
        log(f"  {a} out {fm(out[a]):>10} in {fm(inn[a]):>10} net {fm(inn[a] - out[a]):>10} {name(a)}")
    return inn, out, pools


def main():
    res = {}
    # ---------------- Ethereum
    since = int(datetime(2026, 10, 15, tzinfo=timezone.utc).timestamp())
    a, head = start_block(ETH, since)
    rows = [parse(l) for l in get_logs(ETH, RLS_ETH, a, head, 5000, [TOPIC])]
    cache = {}
    log(f"Ethereum RLS transfers since 2026-10-15: {len(rows)} (blocks {a}..{head})")
    nov = start_block(ETH, int(datetime(2026, 11, 1, tzinfo=timezone.utc).timestamp()))[0]

    log("\nTop-50 holders: RLS sent since 15 Oct / since 1 Nov (0 = did not move)")
    for i, h in enumerate(TOP):
        o = [r for r in rows if r["from"] == h]
        if o:
            log(f"  #{i + 1:<2} {h} sent {fm(sum(r['v'] for r in o))} since 15 Oct, {fm(sum(r['v'] for r in o if r['block'] >= nov))} since 1 Nov, {len(o)} txs {name(h)}")
            for r in sorted(o, key=lambda r: -r["v"])[:4]:
                log(f"       {day(ETH, cache, r['block'])} {fm(r['v']):>9} -> {r['to']} {name(r['to'])}")
    quiet = [i + 1 for i, h in enumerate(TOP) if not any(r["from"] == h for r in rows)]
    log(f"  did not send any RLS since 15 Oct: #{', #'.join(map(str, quiet))}")

    # exchange deposits: direct, and via deposit addresses (>=90% of their outflow went to one exchange wallet)
    outto = defaultdict(lambda: defaultdict(float))
    for r in rows:
        outto[r["from"]][r["to"]] += r["v"]
    dep = {}
    for s, d in outto.items():
        tot = sum(d.values())
        for e, v in d.items():
            if e in EXCH and s not in EXCH and v >= 0.9 * tot and v > 0:
                dep[s] = e
    by = defaultdict(lambda: defaultdict(float))
    daily = defaultdict(float)
    for r in rows:
        if r["to"] in EXCH and r["from"] not in dep and r["from"] not in EXCH:
            by[EXCH[r["to"]]][r["from"]] += r["v"]; daily[day(ETH, cache, r["block"])] += r["v"]
        elif r["to"] in dep and r["from"] not in EXCH:
            by[EXCH[dep[r["to"]]]][r["from"]] += r["v"]; daily[day(ETH, cache, r["block"])] += r["v"]
    log(f"\nDeposits into labelled exchanges since 15 Oct (direct or through {len(dep)} deposit addresses), by depositor:")
    for ex, d in sorted(by.items(), key=lambda kv: -sum(kv[1].values())):
        log(f"  {ex}: {fm(sum(d.values()))} from {len(d)} addresses")
        for s in sorted(d, key=lambda s: -d[s])[:8]:
            log(f"     {s} {fm(d[s]):>10} {name(s)}")
    log("  by day: " + ", ".join(f"{k} {fm(v)}" for k, v in sorted(daily.items())))
    exin = {EXCH[e]: (sum(r["v"] for r in rows if r["to"] == e), sum(r["v"] for r in rows if r["from"] == e)) for e in EXCH}
    log("  labelled exchange wallets, in / out since 15 Oct: " + "; ".join(f"{k} {fm(i)} / {fm(o)}" for k, (i, o) in exin.items() if i or o))

    inn, out, pools = flows(ETH, RLS_ETH, rows, "Ethereum")
    oft = "0x3ea6bac7d4138bcc126d0f17ae10122b3620aba6"
    log(f"\nBridge (OFT adapter) since 15 Oct: in {fm(inn[oft])} (bridged out of Ethereum), out {fm(out[oft])} (bridged in)")

    # where did the wallets behind the big moves get their RLS (whole history, Blockscout REST)
    for w in ["0x7cb325d864eaa3012b9f6bc7c0fd8ac4074bc72c", "0xe212109e67f46362bedf9e6490bc704a34473fae", "0x9598911dc215be7037e880b607660d95be8f0204", "0x5001f0bfc446a6c9bd39bc4c6c8233b28969687e"]:
        try:
            it = bs(f"/addresses/{w}/token-transfers?type=ERC-20&token={RLS_ETH}")
        except Exception as e:
            log(f"\n{w}: blockscout error {e}"); continue
        src, dst = defaultdict(float), defaultdict(float)
        for t in it:
            v = int(t["total"]["value"]) / 1e18
            f, to = t["from"]["hash"].lower(), t["to"]["hash"].lower()
            if to == w:
                src[f] += v
            if f == w:
                dst[to] += v
        tags = {}
        for t in it:
            for side in ("from", "to"):
                h = t[side]["hash"].lower()
                md = (t[side].get("metadata") or {}).get("tags") or []
                if md and h not in tags:
                    tags[h] = md[0]["name"]
        log(f"\n{w} ({name(w)}) all history: {len(it)} transfers, received {fm(sum(src.values()))}, sent {fm(sum(dst.values()))}")
        for s2 in sorted(src, key=lambda x: -src[x])[:6]:
            log(f"   from {s2} {fm(src[s2]):>10} {name(s2) or tags.get(s2, '')}")
        for s2 in sorted(dst, key=lambda x: -dst[x])[:6]:
            log(f"   to   {s2} {fm(dst[s2]):>10} {name(s2) or tags.get(s2, '')}")
        if it:
            log(f"   first: {it[-1]['timestamp'][:10]}  last: {it[0]['timestamp'][:10]}")
    res["eth_pools"] = list(pools)

    # ---------------- BSC, last 2 days
    try:
        a, head = start_block(BSC, int(time.time()) - 2 * 86400)
        brows = [parse(l) for l in get_logs(BSC, RLS_BSC, a, head, 5000, [TOPIC])]
        log(f"\nBSC RLS transfers in the last 2 days: {len(brows)}")
        flows(BSC, RLS_BSC, brows, "BSC")
    except Exception as e:
        log(f"\nBSC skipped: {e}")

    os.makedirs(os.path.join(HERE, "runs"), exist_ok=True)
    os.makedirs(os.path.join(HERE, "data"), exist_ok=True)
    json.dump(res, open(os.path.join(HERE, "data", "who_sells.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
