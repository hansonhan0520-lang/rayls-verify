"""Render the article images from data/run-*.json (needs the Rayls brand kit used by the rail-quest skill).

cover-en.png / cover-zh.png    horizontal cover
matrix-en.png / matrix-zh.png  who sees what, the experiment's result table
providers-zh.png               provider table as an image (Binance Square has no tables)
"""
import glob, json, os, sys
sys.path.insert(0, "/mnt/skills/plugins/rayls-rail-quest/scripts")
import brandkit as bk

LOGO = "/mnt/skills/plugins/rayls-rail-quest/assets/logo.png"
HERE = os.path.dirname(os.path.abspath(__file__))
ALL = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(HERE, "..", "data", "run-*.json")))]
RUNS = [r for r in ALL if "T2b_allowlisted_late_joiner" in r["tests"]]  # runs of the current version (with the late joiner)
EARLY = [r for r in ALL if r not in RUNS]
for r in EARLY:  # earlier runs had every row except the late joiner; they must agree on those rows
    assert all(RUNS[0]["visibility_matrix"][k] == v for k, v in r["visibility_matrix"].items())
R = RUNS[0]
same = all(r["visibility_matrix"] == R["visibility_matrix"] for r in RUNS)
assert same, "runs disagree; do not draw a single table"
M = R["visibility_matrix"]
shared_seen = sum(all(R["tests"]["T1_shared"]["observers"][n]["sees"].values()) for n in ("bank-a", "bank-b", "bank-c", "operator")) \
    + all(R["tests"]["T2b_allowlisted_late_joiner"]["sees"].values())
machines = sorted({r["env"]["machine"] for r in RUNS})
versions = sorted({r["env"]["client_version"].split("/")[1] for r in RUNS})

T = {
    "en": {"title": "What is a private EVM, and who offers one?",
           "sub": "Hyperledger Besu test network · who can read one 1,250.00 payment",
           "cards": [(f"{shared_seen} of 5 nodes", ["on one shared chain read it,", "a late joiner included"], bk.YELLOW),
                     ("0 fields", ["visible to bank B when each", "bank ran its own ledger"], bk.YELLOW),
                     (f"{len(RUNS)} runs, 1 result", ["x64 and ARM64", f"{len(versions)} Besu versions"], bk.PURPLE)],
           "foot": "Test network on GitHub Actions, fresh test keys each run, no real money · 3 Dec 2026",
           "mt": "Who can read bank A's payment?", "ms": f"{len(RUNS)} runs, same result · Besu {' and '.join(v.lstrip('v') for v in versions)} · x64, ARM64",
           "cols": ["exists", "sender", "to", "amount", "balance"],
           "groups": [("Public chain (control)", [("Anyone · Rayls testnet", "Anyone, Rayls public testnet (control)")]),
                      ("One shared private chain", [("Outsider node (not allowlisted)", "Outsider node, consortium chain"),
                                                    ("Late joiner on the allowlist", "Allowlisted late joiner, consortium chain"),
                                                    ("Bank B's own node", "bank-b, consortium chain"),
                                                    ("Bank C's own node", "bank-c, consortium chain"),
                                                    ("Operator's node", "operator, consortium chain")]),
                      ("A ledger per bank", [("Bank B's own node", "bank-b, separate ledgers (own node)"),
                                             ("Bank A, with its login", "bank-a, own ledger with login")])],
           "mfoot": "Y = could read it with standard JSON-RPC on its own node.",
           "src": "rayls-verify · 2026-12-private-evm · experiment.py, data/run-*.json"},
    "zh": {"title": "私有 EVM 是什么，谁在提供？",
           "sub": "What is a private EVM blockchain, and who offers one?",
           "cards": [(f"{shared_seen} 个节点全部", ["在一条共享链上读到了付款，", "包括后来加入的节点"], bk.YELLOW),
                     ("0 项", ["每家银行各一条链时", "B 银行能读到的内容"], bk.YELLOW),
                     (f"{len(RUNS)} 次运行，结果一致", ["x64 和 ARM64", f"{len(versions)} 个 Besu 版本"], bk.PURPLE)],
           "foot": "GitHub Actions 上的测试网络，每次运行新生成测试密钥，不涉及真实资金 · 2026-12-03",
           "mt": "谁能读到 A 银行这笔付款？", "ms": f"{len(RUNS)} 次运行结果一致 · Besu {' 和 '.join(v.lstrip('v') for v in versions)} · x64、ARM64",
           "cols": ["存在", "付款人", "收款人", "金额", "余额"],
           "groups": [("公链（对照组）", [("任何人 · Rayls 测试网", "Anyone, Rayls public testnet (control)")]),
                      ("一条共享的私有链", [("外部节点（不在白名单）", "Outsider node, consortium chain"),
                                          ("后加入的节点（在白名单）", "Allowlisted late joiner, consortium chain"),
                                          ("B 银行自己的节点", "bank-b, consortium chain"),
                                          ("C 银行自己的节点", "bank-c, consortium chain"),
                                          ("运营方的节点", "operator, consortium chain")]),
                      ("每家银行各自一条链", [("B 银行自己的节点", "bank-b, separate ledgers (own node)"),
                                            ("A 银行（登录后）", "bank-a, own ledger with login")])],
           "mfoot": "✓ = 用自己节点上的标准 JSON-RPC 就能读到。",
           "src": "rayls-verify · 2026-12-private-evm · experiment.py, data/run-*.json"},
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
                    footnote=t["foot"], logo_path=LOGO, title_size=50)


def matrix(lang):
    t = T[lang]
    b, y = "", 410
    cx = [560, 650, 740, 830, 920]
    for i, c in enumerate(t["cols"]):
        b += bk.text(cx[i], y, c, bk.GRAY, 20 if lang == "en" else 21, 700, "middle")
    y += 26
    for g, rows in t["groups"]:
        y += 16
        b += bk.text(90, y + 18, g, bk.PURPLE, 26, 800)
        y += 30
        for label, key in rows:
            sees = list(M[key].values()) + ([None] if len(M[key]) == 4 else [])
            hi = any(s for s in sees if s)
            b += bk.rr(90, y, 900, 58, 14, bk.BOX, "#2E2E36", 1.5)
            b += bk.text(118, y + 39, label, bk.WHITE, 24, 700)
            for i, s in enumerate(sees):
                mark, col = ("—", bk.DIM) if s is None else (("✓" if lang == "zh" else "Y"), bk.YELLOW) if s else ("×" if lang == "zh" else "n", bk.GRAY)
                b += bk.text(cx[i], y + 40, mark, col, 28, 800, "middle")
            y += 66
    bk.render_body(os.path.join(HERE, f"matrix-{lang}.png"), title=t["mt"], subtitle=t["ms"], body=b,
                   footnote=t["mfoot"], source=t["src"], logo_path=LOGO, title_size=52 if lang == "en" else 54)
    return y


def providers_zh():
    q = "其他成员能读你的交易吗？"
    rows = [("Hyperledger Besu", "开源；节点和账户白名单", q + "能。共享链上每个节点都有全部交易（本文实测）"),
            ("Avalanche L1", "交易和部署白名单", q + "白名单只管谁能发交易，文档没写对验证者隐藏数据"),
            ("ZKsync Prividium", "机构自运营，代理 RPC 按角色授权", q + "运营方和授权方能看；只把状态根和证明发到以太坊"),
            ("Rayls Sovereign", "每家机构一条自己的 EVM 链", q + "看不到对方链内交易；跨机构消息加密，运营方持查看密钥"),
            ("GoQuorum", "Consensys 的 Quorum 客户端", "已不再积极维护（Kaleido，2024 年 1 月），建议迁移到 Besu")]
    b, y = "", 430
    b += bk.text(90, y, "方案", bk.GRAY, 22, 700) + bk.text(430, y, "怎么做到“私有”", bk.GRAY, 22, 700)
    y += 22
    for name, how, others in rows:
        hi = name.startswith("Rayls")
        b += bk.rr(90, y, 900, 120, 14, bk.BOX, bk.YELLOW if hi else "#2E2E36", 2 if hi else 1.5)
        b += bk.text(116, y + 44, name, bk.YELLOW if hi else bk.WHITE, 26, 800)
        b += bk.text(430, y + 44, how, bk.WHITE, 22, 700)
        b += bk.text(116, y + 90, others, bk.GRAY, 20, 400)
        y += 132
    bk.render_body(os.path.join(HERE, "providers-zh.png"), title="谁在提供私有 EVM", subtitle="差别在于：链上其他成员能不能读到你的交易",
                   body=b, footnote="来源见文末；部署情况多为厂商自述", source="rayls-verify · 2026-12-private-evm", logo_path=LOGO, title_size=54)
    return y


if __name__ == "__main__":
    for lang in ("en", "zh"):
        cover(lang)
        print(lang, "matrix bottom y", matrix(lang))
    print("providers bottom y", providers_zh())
    print("ok", len(RUNS), "runs", machines, versions)
