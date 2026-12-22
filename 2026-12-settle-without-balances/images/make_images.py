"""Render the article images from the saved results (needs the Rayls brand kit used by the rail-quest skill).

cover-en.png / cover-zh.png    horizontal cover: the same trade on the same ledger, with and without the split
matrix-en.png / matrix-zh.png  vertical result table: which remaining balance the other bank could read
x-en.png                       simplified image for the Quick Take, three results in large type
Reads data/run-*.json (Besu, Canton, Enygma DvP code) and runs/*-rayls-private-network/look.json; stops if runs disagree."""
import glob, json, os, sys
for p in ["/mnt/skills/plugins/rayls-rail-quest/scripts", "/home/claude/skill/rayls-rail-quest/scripts",
          *glob.glob("/root/.claude/skills/synced/*/rayls-rail-quest/scripts")]:
    if os.path.exists(os.path.join(p, "brandkit.py")):
        sys.path.insert(0, p); LOGO = os.path.join(os.path.dirname(p), "assets", "logo.png"); break
import brandkit as bk

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(HERE, "..", "data", "run-*.json")))]
NET = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(HERE, "..", "runs", "*-rayls-private-network", "look.json")))]
assert len(RUNS) >= 3 and all(r["comparison"] == RUNS[0]["comparison"] for r in RUNS), "main runs disagree"
assert NET and all(n["comparison"] == NET[0]["comparison"] and not n["other_bank_store_or_chain_has_any_amount"] for n in NET), "network runs disagree"
C, N = RUNS[0]["comparison"], NET[0]["comparison"]
both = lambda d: (d["bank_b_reads_bank_a"], d["bank_a_reads_bank_b"])
assert both(C["besu_full_holding"]) == both(C["besu_split_first"]) == both(C["canton_full_holding"]) == (True, True)
assert both(C["canton_split_first"]) == both(C["enygma_split_first_received_shielded"]) == both(C["enygma_split_first_own_deposit"]) == (False, False)
assert C["enygma_full_holding"] == "refused by the circuit" and C["enygma_split_first_own_deposit"]["public_deposit_readable"]
assert N["full"] == {"bank_b_reads_bank_a_cash": False, "bank_a_reads_bank_b_bonds": True} and not any(N["split"].values())
got = RUNS[0]["canton"]["full"]["bank_b_about_bank_a_cash"]["amounts_received"]
assert got == ["98500.00", "4901500.00"] and RUNS[0]["canton"]["split"]["bank_b_about_bank_a_cash"]["amounts_received"] == []
LEFT = f"{float(got[1]):,.2f}"
OPS = [n["operator"] for n in NET if "operator" in n]
assert OPS and all({(b["token"], b["member"], b["amount"]) for b in o["balances"]} >= {("CASHSPLIT", "A", 4901500 * 10 ** 18), ("BONDSPLIT", "B", 0)} for o in OPS), "operator view"
RED = "#FF8A7A"

T = {
    "en": {"title": "Two banks, one trade: can the other bank read", "title2": "what you have left?",
           "sub": "Canton 3.6.3, same trade, same final balances. Only the order changed.",
           "cards": [("Pay out of the whole holding", LEFT, "Bank A's remaining cash reached Bank B's node", RED),
                     ("Split off 98,500.00 first, then trade", "not received", "Bank B's node got the payment, not the rest", bk.YELLOW)],
           "foot": f"Local test network · {len(RUNS)} runs · 22 Dec 2026 · Rayls and Besu results in the article",
           "mt": ["Can the other bank read", "what you have left?"],
           "ms": "98,500.00 cash for 100.00 bonds · local test networks · 22 Dec 2026",
           "cols": ["Whole holding", "Split first"],
           "rows": [("Shared Besu chain", "ERC-20 tokens", [("YES", RED)], [("YES", RED)]),
                    ("Canton 3.6.3", "one node per bank, my contract", [("YES", RED)], [("NO", bk.YELLOW)]),
                    ("Rayls Private Network", "four members, one Hub", [("cash NO", bk.YELLOW), ("bonds YES", RED)], [("NO", bk.YELLOW)]),
                    ("Rayls Enygma DvP code", "both assets shielded", [("refused", bk.GRAY)], [("NO *", bk.YELLOW)])],
           "notes": ["* A public deposit still shows the starting amount.", f"On the Rayls network, the operator can read {LEFT},",
                     "by design. Not run: production deployments."],
           "src": "rayls-verify · 2026-12-settle-without-balances"},
    "zh": {"title": "两家银行做一笔交易，对方能不能读到", "title2": "你还剩多少？",
           "sub": "Canton 3.6.3：同一笔交易、同样的最终余额，只换了先后顺序",
           "cards": [("直接用整笔持仓付款", LEFT, "A 行剩下的现金，送到了 B 行的节点", RED),
                     ("先拆出 98,500.00，再交易", "没有收到", "B 行的节点只收到付款，没收到其余部分", bk.YELLOW)],
           "foot": f"本地测试网络 · {len(RUNS)} 次运行 · 2026 年 12 月 22 日 · Rayls 和 Besu 的结果见正文",
           "mt": ["对方银行能不能读到", "你还剩多少？"],
           "ms": "98,500.00 现金换 100.00 债券 · 本地测试网络 · 2026-12-22",
           "cols": ["用整笔持仓", "先拆分"],
           "rows": [("共享的 Besu 链", "ERC-20 代币", [("能", RED)], [("能", RED)]),
                    ("Canton 3.6.3", "每家一个节点，自写合约", [("能", RED)], [("不能", bk.YELLOW)]),
                    ("Rayls 私有网络", "四个成员，一个 Hub", [("现金 不能", bk.YELLOW), ("债券 能", RED)], [("不能", bk.YELLOW)]),
                    ("Rayls Enygma DvP 代码", "两种资产都屏蔽", [("电路拒绝", bk.GRAY)], [("不能 *", bk.YELLOW)])],
           "notes": ["* 如果用公开存入，存入的总额仍然可见。", f"在 Rayls 网络上，运营方按设计能读到 {LEFT}。", "没有测试：任何生产环境。"],
           "src": "rayls-verify · 2026-12-settle-without-balances"},
}


def cover(lang):
    t, b = T[lang], ""
    b += bk.text(80, 186, t["title"], bk.WHITE, 50, 800) + bk.text(80, 245, t["title2"], bk.WHITE, 50, 800)
    b += bk.text(82, 293, t["sub"], bk.PURPLE, 28, 700)
    for i, (label, big, small, col) in enumerate(t["cards"]):
        x = 80 + i * 734
        b += bk.rr(x, 318, 706, 226, 18, bk.BOX, col, 3)
        b += bk.text(x + 34, 372, label, bk.WHITE, 30, 800)
        b += bk.text(x + 34, 454, big, col, 64, 800)
        b += bk.text(x + 34, 512, small, bk.WHITE, 23 if lang == "en" else 26, 700)
    bk.render_cover(os.path.join(HERE, f"cover-{lang}.png"), title="", subtitle="", body=b, footnote=t["foot"], logo_path=LOGO, title_size=50)


def matrix(lang):
    t = T[lang]; cx = [652, 868]
    b = bk.text(90, 240, t["mt"][0], bk.WHITE, 54, 800) + bk.text(90, 304, t["mt"][1], bk.WHITE, 54, 800) + bk.text(92, 356, t["ms"], bk.PURPLE, 26, 700)
    y = 420
    for i, c in enumerate(t["cols"]):
        b += bk.text(cx[i], y, c, bk.GRAY, 25, 800, "middle")
    y += 22
    for name, sub, full, split in t["rows"]:
        b += bk.rr(90, y, 900, 146, 16, bk.BOX, bk.PURPLE if "Rayls" in name else "#2E2E36", 2)
        b += bk.text(116, y + 66, name, bk.WHITE, 30 if lang == "en" else 31, 800) + bk.text(116, y + 106, sub, bk.GRAY, 25, 700)
        for i, cell in enumerate((full, split)):
            for j, (s, col) in enumerate(cell):
                size = 44 if len(cell) == 1 and len(s) <= 5 else 31
                b += bk.text(cx[i], y + (88 if len(cell) == 1 else 62 + j * 46), s, col, size, 800, "middle")
        y += 160
    for j, l in enumerate(t["notes"]):
        b += bk.text(96, y + 34 + j * 36, l, bk.WHITE, 25, 700)
    bk.render_body(os.path.join(HERE, f"matrix-{lang}.png"), title="", subtitle="", body=b, footnote="", source=t["src"], logo_path=LOGO, title_size=54)
    return y


def x_image():
    rows = [("Canton, paying out of the whole holding", "YES", LEFT + " left", RED), ("Canton, exact amount split off first", "NO", "same trade, same balances", bk.YELLOW),
            ("Rayls Private Network, cash side", "NO", "the operator can, by design", bk.YELLOW)]
    b = bk.text(80, 184, "I settled one trade between two test banks.", bk.WHITE, 50, 800) + bk.text(80, 242, "Can the other bank read your remaining balance?", bk.WHITE, 50, 800)
    y = 268
    for name, ans, small, col in rows:
        b += bk.rr(80, y, 1440, 90, 16, bk.BOX, col, 2.5)
        b += bk.text(112, y + 57, name, bk.WHITE, 34, 700) + bk.text(960, y + 63, ans, col, 52, 800) + bk.text(1098, y + 56, small, bk.WHITE, 26, 700)
        y += 100
    bk.render_cover(os.path.join(HERE, "x-en.png"), title="", subtitle="", body=b,
                    footnote="Local test networks, 22 Dec 2026 · no production deployment was tested", logo_path=LOGO, title_size=50)


if __name__ == "__main__":
    for lang in ("en", "zh"):
        cover(lang); print(lang, "matrix bottom", matrix(lang))
    x_image(); print("ok", len(RUNS), "main runs,", len(NET), "network runs")
