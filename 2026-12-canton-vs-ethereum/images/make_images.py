"""Render the article images from data/run-*.json (needs the Rayls brand kit used by the rail-quest skill).

cover-en.png / cover-zh.png    horizontal cover
matrix-en.png / matrix-zh.png  the result table: one DvP trade on Canton and on Ethereum
"""
import glob, json, os, sys
for p in ["/mnt/skills/plugins/rayls-rail-quest/scripts", "/home/claude/skill/rayls-rail-quest/scripts",
          *glob.glob("/root/.claude/skills/synced/*/rayls-rail-quest/scripts")]:
    if os.path.exists(os.path.join(p, "brandkit.py")):
        sys.path.insert(0, p)
        LOGO = os.path.join(os.path.dirname(p), "assets", "logo.png")
        break
import brandkit as bk

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(HERE, "..", "data", "run-*.json")))]
assert RUNS and all(r["comparison"] == RUNS[0]["comparison"] for r in RUNS), "runs disagree; do not draw a single table"
C = RUNS[0]["comparison"]
fin = [r["tests"]["T3_finality"] for r in RUNS]
eth_s = (min(f["ethereum_summary"]["lag_seconds_min"] for f in fin), max(f["ethereum_summary"]["lag_seconds_max"] for f in fin))
eth_b = (min(f["ethereum_summary"]["lag_blocks_min"] for f in fin), max(f["ethereum_summary"]["lag_blocks_max"] for f in fin))
rayls_b = max(f["rayls_summary"]["lag_blocks_max"] for f in fin)
mins = (eth_s[0] / 60, eth_s[1] / 60)
outsider_tx = RUNS[0]["tests"]["T1_canton"]["transactions_received"]["outsider"]
machines = sorted({r["env"]["machine"] for r in RUNS})
date = RUNS[0]["stamp_utc"][:10]

ROWS = [("Another bank on the network gets the trade", "网络上的另一家银行收到这笔交易", "Another bank on the network sees the trade"),
        ("The cash bank sees the bond leg", "现金银行看到债券那一腿", "Cash bank sees the bond leg"),
        ("The registrar sees the cash leg", "登记机构看到付款那一腿", "Registrar sees the cash leg"),
        ("Others see a failed attempt", "其他人看到失败的尝试", "Failed attempt visible to others"),
        ("Both legs settle, or neither", "两腿同时完成，或都不发生", "Both legs or neither")]

T = {
    "en": {"title": "Canton vs Ethereum for banks: which is better?",
           "sub": "One delivery-versus-payment trade, run on both · who sees it, and when it is final",
           "cards": [(f"{outsider_tx} transactions", ["reached the other bank's", "Canton node"], bk.YELLOW),
                     ("2 of 2 legs", ["readable by any Ethereum node,", "plus the failed attempt"], bk.YELLOW),
                     (f"{mins[0]:.0f}-{mins[1]:.0f} min", ["for an Ethereum block to finalize;", f"Rayls Public Chain: {rayls_b} blocks behind"], bk.PURPLE)],
           "foot": f"Canton 3.6.3 and geth on GitHub Actions, test keys, no real money · finality read live on mainnet · {date}",
           "mt": "Who sees one DvP trade?", "ms": f"{len(RUNS)} runs, same result · Canton 3.6.3 · geth 1.16, 1.17 · x64, ARM",
           "cols": ["Canton", "Ethereum"], "yes": "Y", "no": "n",
           "fin": [("Finalized block trails the newest", None),
                   (f"Ethereum mainnet: {mins[0]:.1f}-{mins[1]:.1f} min ({eth_b[0]}-{eth_b[1]} blocks)", bk.WHITE),
                   (f"Rayls Public Chain: {rayls_b} blocks · Canton: final at confirmation (docs)", bk.WHITE)],
           "mfoot": f"Y = yes. Finality read live on mainnet, {date}.",
           "src": "rayls-verify · 2026-12-canton-vs-ethereum · data/run-*.json"},
    "zh": {"title": "银行选 Canton 还是以太坊？",
           "sub": "Canton vs Ethereum for banks: which is better?",
           "cards": [(f"{outsider_tx} 笔交易", ["到达另一家银行的", "Canton 节点"], bk.YELLOW),
                     ("2 腿全可见", ["任何以太坊节点都能读到，", "连失败的尝试也能读到"], bk.YELLOW),
                     (f"{mins[0]:.0f}-{mins[1]:.0f} 分钟", ["以太坊区块达到最终确定；", f"Rayls 公链：落后 {rayls_b} 个区块"], bk.PURPLE)],
           "foot": f"GitHub Actions 上运行 Canton 3.6.3 和 geth，测试密钥，不涉及真实资金 · 终局性为主网实时读取 · {date}",
           "mt": "一笔券款对付交易，谁能看到？", "ms": f"{len(RUNS)} 次运行结果一致 · Canton 3.6.3 · geth 1.16 和 1.17 · x64、ARM64",
           "cols": ["Canton", "以太坊"], "yes": "✓", "no": "×",
           "fin": [("最终确定的区块落后最新区块", None),
                   (f"以太坊主网：{mins[0]:.1f}-{mins[1]:.1f} 分钟（{eth_b[0]}-{eth_b[1]} 个区块）", bk.WHITE),
                   (f"Rayls 公链：{rayls_b} 个区块 · Canton：确认即最终（文档）", bk.WHITE)],
           "mfoot": f"✓ = 是。终局性为 {date} 主网实时读取。",
           "src": "rayls-verify · 2026-12-canton-vs-ethereum · data/run-*.json"},
}


def cover(lang):
    t = T[lang]
    W, H, y0, gap, M0 = 460, 214, 318, 40, 80
    body = ""
    for i, (big, small, col) in enumerate(t["cards"]):
        x = M0 + i * (W + gap)
        body += bk.rr(x, y0, W, H, 18, bk.BOX, col if i == 2 else "#2E2E36", 3 if i == 2 else 2)
        body += bk.text(x + 32, y0 + 88, big, col, 44, 800)
        for j, line in enumerate(small):
            body += bk.text(x + 32, y0 + 140 + j * 34, line, bk.WHITE, 24, 700)
    bk.render_cover(os.path.join(HERE, f"cover-{lang}.png"), title=t["title"], subtitle=t["sub"], body=body,
                    footnote=t["foot"], logo_path=LOGO, title_size=48 if lang == "en" else 52)


def matrix(lang):
    t = T[lang]
    b, y = "", 420
    cx = [790, 920]
    for i, c in enumerate(t["cols"]):
        b += bk.text(cx[i], y, c, bk.GRAY, 24, 800, "middle")
    y += 24
    for en, zh, key in ROWS:
        b += bk.rr(90, y, 900, 92, 14, bk.BOX, "#2E2E36", 1.5)
        b += bk.text(118, y + 56, en if lang == "en" else zh, bk.WHITE, 25 if lang == "en" else 27, 700)
        for i, k in enumerate(("canton", "ethereum")):
            v = C[key][k]
            b += bk.text(cx[i], y + 58, t["yes"] if v else t["no"], bk.YELLOW if v else bk.GRAY, 34, 800, "middle")
        y += 104
    y += 10
    b += bk.rr(90, y, 900, 150, 14, bk.BOX, bk.PURPLE, 2)
    for j, (line, col) in enumerate(t["fin"]):
        b += bk.text(118, y + 44 + j * 42, line, bk.PURPLE if col is None else col, 24 if j else 25, 800 if j == 0 else 700)
    y += 150
    bk.render_body(os.path.join(HERE, f"matrix-{lang}.png"), title=t["mt"], subtitle=t["ms"], body=b,
                   footnote=t["mfoot"], source=t["src"], logo_path=LOGO, title_size=50 if lang == "en" else 54)
    return y


if __name__ == "__main__":
    for lang in ("en", "zh"):
        cover(lang)
        print(lang, "matrix bottom y", matrix(lang))
    print("ok", len(RUNS), "runs", machines, "eth lag s", eth_s, "blocks", eth_b, "rayls", rayls_b)
