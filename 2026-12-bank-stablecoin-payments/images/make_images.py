"""Render the article images from data/summary.json (needs the Rayls brand kit used by the rail-quest skill; run recheck.py first).

cover-en.png / cover-zh.png    horizontal cover: how many payments between other banks a bank could read, per setup
matrix-en.png / matrix-zh.png  vertical result table: other banks, issuing bank, network operator
table-zh.png                   the choice table as an image, for platforms without tables
x-en.png                       simplified image for the Quick Take"""
import glob, json, os, sys
for p in ["/home/claude/skill/rayls-rail-quest/scripts", *glob.glob("/root/.claude/skills/synced/*/rayls-rail-quest/scripts")]:
    if os.path.exists(os.path.join(p, "brandkit.py")):
        sys.path.insert(0, p); LOGO = os.path.join(os.path.dirname(p), "assets", "logo.png"); break
import brandkit as bk

HERE = os.path.dirname(os.path.abspath(__file__)); S = json.load(open(os.path.join(HERE, "..", "data", "summary.json")))
B, C, N = S["besu"], S["canton"], S["rayls_private_network"][0]["score"]
assert (B["by_banks_that_do_not_issue"], B["by_the_issuing_bank"]) == ("18 of 18", "6 of 6") and (C["by_banks_that_do_not_issue"], C["by_the_issuing_bank"]) == ("0 of 18", "6 of 6")
assert (N["by_banks_that_do_not_issue"], N["by_the_issuing_bank"]) == ("0 of 18", "0 of 6")
RED, F = "#FF8A7A", S["finality"]
mins = f"{F['Ethereum']['seconds_median'] / 60:.0f}"
T = {
    "en": {"title": "Which blockchains are best for", "title2": "stablecoin payments between banks?",
           "sub": "One test: 4 banks, 12 payments. How many payments between other banks can a bank read?",
           "cards": [("Shared EVM ledger", "24 of 24", "every bank reads every payment", RED), ("Canton", "6 of 24", "all 6 by the issuing bank", bk.YELLOW),
                     ("Rayls Private Network", "0 of 24", "the operator can read all 12", bk.YELLOW)],
           "foot": "Local test networks · 28 Dec 2026 · no production deployment was tested",
           "mt": ["Who can read a payment", "between two other banks?"], "ms": "4 banks · 12 payments · local test networks · 28 Dec 2026",
           "cols": ["Other banks", "Issuing bank", "Operator"],
           "rows": [("Shared Besu ledger", "one chain, four validators", [("18 of 18", RED), ("6 of 6", RED), ("no such role", bk.GRAY)]),
                    ("Canton 3.6.3", "one node per bank", [("0 of 18", bk.YELLOW), ("6 of 6", bk.PURPLE), ("not tested", bk.GRAY)]),
                    ("Rayls Private Network", "one chain per bank, one Hub", [("0 of 18", bk.YELLOW), ("0 of 6", bk.YELLOW), ("12 of 12", bk.PURPLE)])],
           "notes": ["Each payment has two banks outside it: 24 chances to look,", "6 of them for bank D, which issues the coin. Purple: by design.",
                     "On the Rayls Hub the other banks still see who sent a", "payment and when, but not the amount or the receiver."],
           "src": "rayls-verify · 2026-12-bank-stablecoin-payments"},
    "zh": {"title": "银行之间用稳定币付款，", "title2": "哪些区块链最合适？",
           "sub": "一个测试：4 家银行，12 笔付款。别家之间的付款，一家银行能读到多少？",
           "cards": [("共享的 EVM 账本", "24 / 24", "每家银行都能读到每一笔", RED), ("Canton", "6 / 24", "这 6 次都来自发行银行", bk.YELLOW),
                     ("Rayls 私有网络", "0 / 24", "运营方能读到全部 12 笔", bk.YELLOW)],
           "foot": "本地测试网络 · 2026 年 12 月 28 日 · 没有测试任何生产环境",
           "mt": ["两家银行之间的付款，", "还有谁能读到？"], "ms": "4 家银行 · 12 笔付款 · 本地测试网络 · 2026-12-28",
           "cols": ["其他银行", "发行银行", "运营方"],
           "rows": [("共享的 Besu 账本", "一条链，四个验证节点", [("18 / 18", RED), ("6 / 6", RED), ("没有这个角色", bk.GRAY)]),
                    ("Canton 3.6.3", "每家银行一个节点", [("0 / 18", bk.YELLOW), ("6 / 6", bk.PURPLE), ("没有测试", bk.GRAY)]),
                    ("Rayls 私有网络", "每家一条链，共用一个 Hub", [("0 / 18", bk.YELLOW), ("0 / 6", bk.YELLOW), ("12 / 12", bk.PURPLE)])],
           "notes": ["每笔付款都有两家局外银行，共 24 次查看机会，", "其中 6 次属于发行稳定币的 D 行。紫色：按设计可读。",
                     "在 Rayls 的 Hub 上，其他银行仍能看到谁付了款、", "什么时候付的，但看不到金额和收款方。"],
           "src": "rayls-verify · 2026-12-bank-stablecoin-payments"},
}


def cover(lang):
    t = T[lang]
    b = bk.text(80, 184, t["title"], bk.WHITE, 52, 800) + bk.text(80, 246, t["title2"], bk.WHITE, 52, 800) + bk.text(82, 297, t["sub"], bk.PURPLE, 27 if lang == "en" else 28, 700)
    for i, (label, big, small, col) in enumerate(t["cards"]):
        x = 80 + i * 488
        b += bk.rr(x, 324, 464, 222, 18, bk.BOX, col, 3) + bk.text(x + 30, 376, label, bk.WHITE, 30, 800)
        b += bk.text(x + 30, 460, big, col, 66, 800) + bk.text(x + 30, 518, small, bk.WHITE, 25, 700)
    bk.render_cover(os.path.join(HERE, f"cover-{lang}.png"), title="", subtitle="", body=b, footnote=t["foot"], logo_path=LOGO, title_size=50)


def matrix(lang):
    t = T[lang]; cx = [540, 720, 896]
    b = bk.text(90, 240, t["mt"][0], bk.WHITE, 54, 800) + bk.text(90, 304, t["mt"][1], bk.WHITE, 54, 800) + bk.text(92, 356, t["ms"], bk.PURPLE, 26, 700)
    y = 404
    for name, sub, cells in t["rows"]:
        b += bk.rr(90, y, 900, 200, 16, bk.BOX, bk.PURPLE if "Rayls" in name else "#2E2E36", 2)
        b += bk.text(118, y + 48, name, bk.WHITE, 33, 800) + bk.text(118 + (390 if lang == "en" else 330), y + 47, sub, bk.GRAY, 25, 700)
        for i, (s, col) in enumerate(cells):
            x = 118 + i * 290
            b += bk.text(x, y + 94, t["cols"][i], bk.GRAY, 25, 700) + bk.text(x, y + 156, s, col, 50 if any(c.isdigit() for c in s) else 32, 800)
        y += 214
    for j, l in enumerate(t["notes"]): b += bk.text(96, y + 30 + j * 36, l, bk.WHITE, 25, 700)
    bk.render_body(os.path.join(HERE, f"matrix-{lang}.png"), title="", subtitle="", body=b, footnote="", source=t["src"], logo_path=LOGO, title_size=54)
    return y + 30 + 36 * len(t["notes"])


def table_zh():
    rows = [("以太坊", "想要别家也能持有的银行稳定币", "任何人", f"约 {mins} 分钟"), ("Solana", "和 Visa 用 USDC 结算", "任何人", "约 0.2 秒"),
            ("Arc", "用 USDC 付手续费", "任何人", "1 秒以内"), ("Tempo", "用美元稳定币付手续费", "任何人", "出块即确认"),
            ("Canton", "金额要保密，能接受 Daml", "双方、发行方；运营方未测", "没有测量"), ("Rayls 私有网络", "金额要保密，想继续用 Solidity", "双方和运营方", "没有测量"),
            ("Rayls 公链", "公开付款，手续费用美元稳定币 USDr", "任何人", "出块即确认")]
    b = bk.text(90, 236, "银行该怎么选？", bk.WHITE, 54, 800) + bk.text(92, 286, "谁能读到付款 · 多久算最终确认（中位数）· 2026-12-28", bk.PURPLE, 26, 700)
    y = 318
    for name, when, who, fin in rows:
        b += bk.rr(90, y, 900, 122, 14, bk.BOX, bk.PURPLE if "Rayls" in name else "#2E2E36", 2)
        b += bk.text(116, y + 50, name, bk.WHITE, 31, 800) + bk.text(116, y + 94, when, bk.GRAY, 25, 700)
        b += bk.text(640, y + 50, who, bk.YELLOW if "双方" in who else RED, 27, 800) + bk.text(640, y + 94, fin, bk.WHITE, 25, 700)
        y += 132
    bk.render_body(os.path.join(HERE, "table-zh.png"), title="", subtitle="", body=b, footnote="", source=T["zh"]["src"], logo_path=LOGO, title_size=54); return y


def x_image():
    rows = [("One shared EVM ledger", "24 of 24", "every bank reads all 12", RED), ("Canton", "6 of 24", "all 6 by the issuing bank", bk.YELLOW),
            ("Rayls Private Network", "0 of 24", "the operator can read all 12", bk.YELLOW)]
    b = bk.text(80, 184, "Four test banks paid each other 12 times.", bk.WHITE, 50, 800) + bk.text(80, 242, "How many payments between other banks can a bank read?", bk.WHITE, 44, 800)
    y = 268
    for name, ans, small, col in rows:
        b += bk.rr(80, y, 1440, 90, 16, bk.BOX, col, 2.5) + bk.text(112, y + 57, name, bk.WHITE, 36, 700) + bk.text(660, y + 63, ans, col, 52, 800) + bk.text(960, y + 56, small, bk.WHITE, 30, 700); y += 100
    bk.render_cover(os.path.join(HERE, "x-en.png"), title="", subtitle="", body=b, footnote="Local test networks, 28 Dec 2026 · no production deployment was tested", logo_path=LOGO, title_size=50)


if __name__ == "__main__":
    for lang in ("en", "zh"): cover(lang); print(lang, "matrix bottom", matrix(lang))
    print("table bottom", table_zh()); x_image()
