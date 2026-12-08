"""Render the article images from data/run-*.json (needs the Rayls brand kit used by the rail-quest skill).

cover-en.png / cover-zh.png    horizontal cover
matrix-en.png / matrix-zh.png  who can read what, the experiment's result table
"""
import glob, json, os, sys
for p in ["/mnt/skills/plugins/rayls-rail-quest/scripts", *glob.glob("/root/.claude/skills/synced/*/rayls-rail-quest/scripts")]:
    if os.path.exists(os.path.join(p, "brandkit.py")):
        sys.path.insert(0, p)
        LOGO = os.path.join(os.path.dirname(p), "assets", "logo.png")
        break
import brandkit as bk

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(HERE, "..", "data", "run-*.json")))]
assert RUNS and all(r["visibility_matrix"] == RUNS[0]["visibility_matrix"] for r in RUNS), "runs disagree; do not draw a single table"
R = RUNS[0]
M, T = R["visibility_matrix"], R["tests"]
machines = sorted({r["env"]["machine"] for r in RUNS})
versions = sorted({r["env"]["client_version"].split("/")[1].lstrip("v") for r in RUNS})
comp_reads = sum(T["T1_shared"]["views"]["competitor"][k]["reads_payment"] for k in ("p1", "p2"))
aud_canton = T["T6_canton"]["counts"]["auditor_node.all"]
comp_canton = T["T6_canton"]["counts"]["competitor_node.all"]
send_http = T["T2_login"]["auditor_write_attempts"]["eth_sendRawTransaction"]["http"]
assert T["T2_login"]["no_login_read"]["http"] == send_http == 401

# rows: (label en, label zh, matrix key, [competitor, auditor audited, auditor other, auditor changes]); "docs" = from Rayls docs, not tested
ROWS = [
    ("One shared chain", "一条共享链", "One shared consortium chain",
     [M["One shared consortium chain"]["competitor_reads_p1"], M["One shared consortium chain"]["auditor_reads_p1"], M["One shared consortium chain"]["auditor_reads_p2"], None]),
    ("Own ledger + auditor login", "自有账本 + 审计方登录", "Own ledger, auditor login (read methods)",
     [M["Own ledger, auditor login (read methods)"]["competitor_reads_p1"], M["Own ledger, auditor login (read methods)"]["auditor_reads_p1"],
      M["Own ledger, auditor login (read methods)"]["auditor_reads_p2"], M["Own ledger, auditor login (read methods)"]["auditor_can_send"]]),
    ("Own ledger + auditor node", "自有账本 + 审计方节点", "Own ledger, auditor node",
     [M["Own ledger, auditor node"]["competitor_reads_p1"], M["Own ledger, auditor node"]["auditor_reads_p1"], M["Own ledger, auditor node"]["auditor_reads_p2"], None]),
    ("Canton: auditor as viewer", "Canton：审计方作为查看方", "Canton, auditor as viewer of payment 1",
     [M["Canton, auditor as viewer of payment 1"]["competitor_reads_p1"], M["Canton, auditor as viewer of payment 1"]["auditor_reads_p1"],
      M["Canton, auditor as viewer of payment 1"]["auditor_reads_p2"], M["Canton, auditor as viewer of payment 1"]["auditor_can_change"]]),
    ("Enygma Public (testnet pilot)", "Enygma Public（测试网试点）", "Enygma Public testnet pilot, anyone",
     [M["Enygma Public testnet pilot, anyone"]["public_reads_parties_or_amount"], "docsY", "docsY", "docsN"]),
]

TXT = {
    "en": {"title": "Let auditors see payments, keep competitors out",
           "sub": "How can a company let auditors see its on-chain payments but hide them from competitors?",
           "cards": [(f"{comp_reads} of 2", ["payments a competitor's node", "read on one shared Besu chain"], bk.YELLOW),
                     (f"HTTP {send_http}", ["competitor without a login,", "and the auditor trying to send"], bk.YELLOW),
                     (f"{aud_canton} of 2", ["payments the auditor's Canton", f"node received; competitor's: {comp_canton}"], bk.PURPLE)],
           "foot": f"Test networks on GitHub Actions, fresh test keys, no real money · {len(RUNS)} runs, x64 and ARM64 · 8 Dec 2026",
           "mt": "Who can read the company's payments?",
           "ms": f"{len(RUNS)} runs, same result · Besu {' and '.join(versions)}, Canton 3.6.3",
           "cols": [["Competitor", "reads"], ["Auditor:", "audited"], ["Auditor:", "not audited"], ["Auditor", "changes"]],
           "yes": "Y", "no": "n",
           "mfoot": "Y = yes. Purple = from Rayls docs, not tested. · = not tested.",
           "src": "rayls-verify · 2026-12-auditor-access · data/run-*.json"},
    "zh": {"title": "让审计方看到付款，竞争对手看不到",
           "sub": "How can a company let auditors see its on-chain payments but hide them from competitors?",
           "cards": [(f"{comp_reads} 笔全读到", ["一条共享 Besu 链上，", "竞争对手的节点读到的付款"], bk.YELLOW),
                     (f"HTTP {send_http}", ["竞争对手没有登录；", "审计方想发交易也被拒"], bk.YELLOW),
                     (f"2 笔只收到 {aud_canton} 笔", ["Canton 上审计方的节点；", f"竞争对手的节点：{comp_canton} 笔"], bk.PURPLE)],
           "foot": f"GitHub Actions 上的测试网络，每次新生成测试密钥，不涉及真实资金 · {len(RUNS)} 次运行，x64 和 ARM64 · 2026-12-08",
           "mt": "谁能读到公司的付款？",
           "ms": f"{len(RUNS)} 次运行结果一致 · Besu {' 和 '.join(versions)}，Canton 3.6.3",
           "cols": [["竞争对手", "能读到"], ["审计方：", "被审计的"], ["审计方：", "其他付款"], ["审计方", "能改动"]],
           "yes": "✓", "no": "×",
           "mfoot": "紫色 = 来自 Rayls 文档，未实测；· = 未测试。",
           "src": "rayls-verify · 2026-12-auditor-access · data/run-*.json"},
}


def cover(lang):
    t = TXT[lang]
    W, H, y0, gap, M0 = 460, 214, 318, 40, 80
    body = ""
    for i, (big, small, col) in enumerate(t["cards"]):
        x = M0 + i * (W + gap)
        body += bk.rr(x, y0, W, H, 18, bk.BOX, col if i == 2 else "#2E2E36", 3 if i == 2 else 2)
        body += bk.text(x + 32, y0 + 88, big, col, 44, 800)
        for j, line in enumerate(small):
            body += bk.text(x + 32, y0 + 140 + j * 34, line, bk.WHITE, 24, 700)
    bk.render_cover(os.path.join(HERE, f"cover-{lang}.png"), title=t["title"], subtitle=t["sub"], body=body,
                    footnote=t["foot"], logo_path=LOGO, title_size=50 if lang == "en" else 52)


def matrix(lang):
    t = TXT[lang]
    b, y = "", 420
    cx = [600, 720, 840, 960]
    for i, (l1, l2) in enumerate(t["cols"]):
        b += bk.text(cx[i], y, l1, bk.GRAY, 20, 700, "middle") + bk.text(cx[i], y + 26, l2, bk.GRAY, 20, 700, "middle")
    y += 50
    for en, zh, _key, cells in ROWS:
        b += bk.rr(90, y, 900, 112, 14, bk.BOX, bk.YELLOW if en.startswith("Enygma") else "#2E2E36", 2 if en.startswith("Enygma") else 1.5)
        label = en if lang == "en" else zh
        b += bk.text(116, y + 66, label, bk.WHITE, 25 if lang == "en" else 26, 700)
        for i, c in enumerate(cells):
            if c is None:
                mark, col = "·", bk.DIM
            elif isinstance(c, str):  # from the docs
                mark, col = (t["yes"] if c == "docsY" else t["no"]), bk.PURPLE
            else:
                mark, col = (t["yes"], bk.YELLOW) if c else (t["no"], bk.GRAY)
            b += bk.text(cx[i], y + 68, mark, col, 34, 800, "middle")
        y += 128
    bk.render_body(os.path.join(HERE, f"matrix-{lang}.png"), title=t["mt"], subtitle=t["ms"], body=b,
                   footnote=t["mfoot"], source=t["src"], logo_path=LOGO, title_size=46 if lang == "en" else 54)
    return y


if __name__ == "__main__":
    for lang in ("en", "zh"):
        cover(lang)
        print(lang, "matrix bottom y", matrix(lang))
    print("ok", len(RUNS), "runs", machines, versions)
