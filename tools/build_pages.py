#!/usr/bin/env python3
"""Build the web pages in docs/ from the article READMEs, in English and Chinese.

  pip install markdown==3.11 pillow
  python3 tools/build_pages.py

The READMEs stay the source: this script changes no wording. It turns each one into a page with a title, a description, a canonical
address and language links, copies the images it uses, and points links to code and data at GitHub. GitHub Pages serves docs/.
To add an article, add one entry to ARTICLES and run the script again."""
import html, json, os, posixpath, re, shutil, sys
import markdown
from markdown.extensions.toc import slugify_unicode
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs")
REPO = "https://github.com/hansonhan0520-lang/rayls-verify"
RAW = "https://raw.githubusercontent.com/hansonhan0520-lang/rayls-verify/main"
SITE = "https://hansonhan0520-lang.github.io/rayls-verify/"

ARTICLES = [  # newest first; "tested" is the day of the runs, "published" the day the article went out
    {"dir": "2026-12-settle-without-balances", "slug": "settle-tokenized-assets-without-revealing-balances", "published": "2026-12-23", "tested": "2026-12-22",
     "en": "Split off the exact amount first, then swap both sides in one atomic step. One trade tested on Besu, Canton, a Rayls Private Network and Rayls' Enygma DvP code.",
     "zh": "先拆出准确金额，再一次性原子互换。同一笔交易在 Besu、Canton、Rayls 私有网络和 Rayls 的 Enygma DvP 代码上各测一遍，看对方银行能读到什么。"},
    {"dir": "2026-12-canton-vs-ethereum", "slug": "canton-vs-ethereum-for-banks", "published": "2026-12-17", "tested": "2026-12-15",
     "en": "Canton fits confidential trades between banks; Ethereum fits tokens meant for public markets. One bond-for-cash trade run on both, plus live finality readings.",
     "zh": "银行之间需要保密的交易更适合 Canton，要进入公开市场的代币更适合以太坊。同一笔债券换现金的交易两边各跑一遍，并实时读取终局时间。"},
    {"dir": "2026-12-auditor-access", "slug": "auditors-see-onchain-payments-competitors-do-not", "published": "2026-12-12", "tested": "2026-12-08",
     "en": "Keep the payments on a ledger no competitor's node stores, then give the auditor its own view. Besu, Canton and Rayls Enygma Public compared, with a test.",
     "zh": "别把付款放在竞争对手节点会存储的账本上，再单独给审计方一个查看入口。Besu、Canton 和 Rayls Enygma Public 的对比，附实测。"},
    {"dir": "2026-12-private-evm", "slug": "what-is-a-private-evm-blockchain", "published": "2026-12-03", "tested": "2026-12-03",
     "en": "A private EVM blockchain is an Ethereum-compatible ledger where only approved organisations run nodes, send and read. Besu, Avalanche, Prividium and Rayls compared.",
     "zh": "私有 EVM 区块链是兼容以太坊的账本，只有获准的机构能运行节点、发送交易和读取数据。Besu、Avalanche、Prividium 和 Rayls 的对比，附实测。"},
]
T = {
    "en": {"lang": "en", "site": "rayls-verify", "tag": "Questions about blockchains for banks, answered with tests you can rerun", "published": "Published", "tested": "tested", "by": "By",
           "code": "Code and data", "other": "中文", "binance": "Binance Square", "x": "Short version on X", "all": "All articles",
           "intro": "Each article answers one question, names the options, and checks the answer with an experiment. The code, the raw logs and the saved results are public, so you can repeat every test.",
           "foot": "Independent work by hansonhan, a community contributor in The Rail, Rayls' contributor program, which rewards articles like these. This is not an official Rayls website. Not investment advice."},
    "zh": {"lang": "zh-CN", "site": "rayls-verify", "tag": "银行用区块链会问的问题，用可以重跑的测试来回答", "published": "发布于", "tested": "测试于", "by": "作者",
           "code": "代码和数据", "other": "English", "binance": "币安广场版", "x": "X 上的短版", "all": "全部文章",
           "intro": "每篇文章回答一个问题，列出可选方案，再用实验检验答案。代码、原始日志和保存的结果都是公开的，每个测试你都可以重跑。",
           "foot": "由 hansonhan 独立完成。作者是 Rayls 贡献者计划 The Rail 的社区贡献者，该计划会奖励这类文章。这里不是 Rayls 官方网站。不构成投资建议。"},
}
MONTHS = "January February March April May June July August September October November December".split()
DIRS = {a["dir"]: a for a in ARTICLES}
CSS = """
:root{--bg:#fbfaf7;--ink:#1b1a22;--soft:#5d5a6b;--line:#dcd9e3;--accent:#5b3fd1;--panel:#f1eff6;--mark:#ecfb3e}
@media (prefers-color-scheme:dark){:root{--bg:#121117;--ink:#e9e7f0;--soft:#a5a1b5;--line:#33303f;--accent:#b49aff;--panel:#1c1a24;--mark:#ecfb3e}}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%;scroll-behavior:smooth}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
body{margin:0;background:var(--bg);color:var(--ink);font:1.0625rem/1.65 Charter,"Bitstream Charter","Iowan Old Style",Georgia,"Songti SC","Noto Serif CJK SC",serif;overflow-wrap:break-word}
:lang(zh-CN) body,body:lang(zh-CN){font-family:-apple-system,"PingFang SC","Microsoft YaHei","Noto Sans CJK SC",sans-serif;line-height:1.8}
header,main,footer{max-width:46rem;margin:0 auto;padding:0 1.25rem}
header{display:flex;justify-content:space-between;gap:1rem;padding-top:1.5rem;padding-bottom:1rem;font:600 .9rem/1.4 ui-monospace,SFMono-Regular,Menlo,Consolas,"Noto Sans CJK SC",monospace}
a{color:var(--accent);text-underline-offset:.18em;text-decoration-thickness:1px}a:focus-visible{outline:3px solid var(--accent);outline-offset:3px}
header a{color:var(--ink);text-decoration:none;border-bottom:3px solid var(--mark)}
h1,h2,h3{line-height:1.22;text-wrap:balance;font-weight:700}h1{font-size:clamp(1.75rem,5.2vw,2.5rem);margin:1.6rem 0 .8rem}
h2{font-size:1.45rem;margin:2.8rem 0 .7rem}h3{font-size:1.15rem;margin:2rem 0 .5rem}p,ul,ol{margin:0 0 1.1rem}li{margin:.3rem 0}
.meta{color:var(--soft);font-size:.92rem;margin-bottom:1.8rem}.meta a{white-space:nowrap}
img{display:block;width:100%;height:auto;border-radius:6px;margin:1.6rem 0}
.table{overflow-x:auto;margin:1.4rem 0;border-top:2px solid var(--ink);border-bottom:1px solid var(--line)}
@media (min-width:66rem){.table.wide{margin-left:-8.75rem;margin-right:-8.75rem}}
table{border-collapse:collapse;width:100%;font-size:.92rem;line-height:1.5}th,td{text-align:left;vertical-align:top;min-width:7rem;padding:.6rem .8rem .6rem 0;border-bottom:1px solid var(--line)}
tr:last-child td{border-bottom:0}code{font:.88em ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;background:var(--panel);padding:.1em .3em;border-radius:3px}
pre{overflow-x:auto;background:var(--panel);padding:1rem;border-radius:6px}pre code{background:none;padding:0}
.list{list-style:none;padding:0;margin:2rem 0}.list li{padding:1.4rem 0;border-top:1px solid var(--line);margin:0}.list h2{margin:0 0 .4rem;font-size:1.3rem}.list h2 a{color:var(--ink)}.list p{margin:0;color:var(--soft)}
footer{margin-top:3.5rem;padding-top:1.2rem;padding-bottom:3rem;border-top:1px solid var(--line);color:var(--soft);font-size:.88rem}
"""


def day(iso, lang):
    y, m, d = map(int, iso.split("-"))
    return f"{d} {MONTHS[m - 1]} {y}" if lang == "en" else f"{y} 年 {m} 月 {d} 日"


def path(slug, lang):
    return ("" if lang == "en" else "zh/") + (slug + "/" if slug else "")


def page(lang, slug, title, desc, body, extra=""):
    here, t, up = path(slug, lang), T[lang], "../" * path(slug, lang).count("/")
    other = "zh" if lang == "en" else "en"
    esc = lambda s: html.escape(s, quote=True)
    alts = "".join(f'<link rel="alternate" hreflang="{h}" href="{SITE}{path(slug, l)}">\n' for h, l in (("en", "en"), ("zh-CN", "zh"), ("x-default", "en")))
    doc = f"""<!DOCTYPE html>
<html lang="{t['lang']}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="author" content="hansonhan">
<link rel="canonical" href="{SITE}{here}">
{alts}<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{SITE}{here}">
<meta property="og:site_name" content="rayls-verify by hansonhan">
<meta property="og:locale" content="{'en_US' if lang == 'en' else 'zh_CN'}">
{extra}<link rel="stylesheet" href="{up}style.css">
</head>
<body>
<header><a href="{up}{path('', lang)}">{t['site']}</a><a href="{up}{path(slug, other)}" lang="{T[other]['lang']}" hreflang="{T[other]['lang']}">{t['other']}</a></header>
<main>
{body}
</main>
<footer><p>{esc(t['foot'])}</p></footer>
</body>
</html>
"""
    dst = os.path.join(OUT, here, "index.html"); os.makedirs(os.path.dirname(dst), exist_ok=True)
    open(dst, "w", encoding="utf-8").write(doc)


def convert(a, lang):
    src = open(os.path.join(ROOT, a["dir"], "README.md" if lang == "en" else "README_ZH.md"), encoding="utf-8").read()
    up = "../" * path(a["slug"], lang).count("/")
    h1 = re.search(r"^# (.+)$", src, re.M)[1].strip()
    links = next(l for l in src.splitlines() if l.startswith("[") and "README" in l and " · " in l)  # the row of links to the other copies
    binance, x = re.search(r"\((https://www\.binance\.com[^)]+)\)", links)[1], re.search(r"\((https://x\.com[^)]+)\)", links)[1]
    text = src.replace(links, "", 1).replace("# " + h1, "", 1)
    text = re.sub(r"\n\*(Not investment advice\.|不构成投资建议。)[^\n]*\*\s*$", "\n", text)  # said in the footer

    def link(m):
        bang, label, url = m[1], m[2], m[3]
        if re.match(r"(https?:|mailto:|#)", url): return m[0]
        full = posixpath.normpath(posixpath.join(a["dir"], url)); disk = os.path.join(ROOT, full)
        assert os.path.exists(disk), f"{a['dir']}: {url} does not exist"
        if bang:
            name = os.path.basename(full); dst = os.path.join(OUT, "images", a["slug"]); os.makedirs(dst, exist_ok=True)
            shutil.copyfile(disk, os.path.join(dst, name)); return f"![{label}]({up}images/{a['slug']}/{name})"
        top, _, rest = full.partition("/")
        if top in DIRS and rest in ("", "README.md", "README_ZH.md"):
            return f"[{label}]({up}{path(DIRS[top]['slug'], 'zh' if rest == 'README_ZH.md' else lang)})"
        return f"[{label}]({REPO}/{'tree' if os.path.isdir(disk) else 'blob'}/main/{full})"
    text = re.sub(r"(!?)\[((?:[^\[\]]|\[[^\[\]]*\])*)\]\(([^()\s]+)\)", link, text)
    body = markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists", "toc"], extension_configs={"toc": {"slugify": slugify_unicode}})
    body = re.sub(r"<table>.*?</table>", lambda m: f'<div class="table{" wide" if m[0].split("</tr>")[0].count("<th") > 4 else ""}" tabindex="0">{m[0]}</div>', body, flags=re.S)
    n = [0]

    def img(m):
        name = re.search(r'src="([^"]+)"', m[0])[1]
        w, h = Image.open(os.path.join(OUT, "images", a["slug"], os.path.basename(name))).size
        n[0] += 1
        return m[0].replace("<img ", f'<img width="{w}" height="{h}" ' + ("" if n[0] == 1 else 'loading="lazy" '))
    body = re.sub(r"<img [^>]+>", img, body)
    t = T[lang]; tested = f", {t['tested']} {day(a['tested'], lang)}" if lang == "en" else f"，{t['tested']} {day(a['tested'], lang)}"
    folder = f"{REPO}/tree/main/{a['dir']}"
    meta = (f'<p class="meta">{t["by"]} hansonhan. {t["published"]} <time datetime="{a["published"]}">{day(a["published"], lang)}</time>{tested}.<br>' if lang == "en" else
            f'<p class="meta">{t["by"]} hansonhan，{t["published"]} <time datetime="{a["published"]}">{day(a["published"], lang)}</time>{tested}。<br>')
    meta += f'<a href="{folder}">{t["code"]}</a> · <a href="{html.escape(binance)}">{t["binance"]}</a> · <a href="{html.escape(x)}">{t["x"]}</a></p>'
    zh = re.match(r"^(.*?)（(.+)）$", h1)
    title = f"{zh[2]} {zh[1]}" if zh else h1
    cover = f"{SITE}images/{a['slug']}/cover-{lang}.png"
    ld = {"@context": "https://schema.org", "@type": "TechArticle", "headline": h1 if len(h1) <= 110 or not zh else zh[2], "description": a[lang], "inLanguage": t["lang"], "datePublished": a["published"],
          "author": {"@type": "Person", "name": "hansonhan", "url": "https://github.com/hansonhan0520-lang"}, "image": cover, "mainEntityOfPage": SITE + path(a["slug"], lang), "isBasedOn": folder}
    extra = (f'<meta property="og:type" content="article">\n<meta property="article:published_time" content="{a["published"]}">\n<meta property="og:image" content="{cover}">\n<meta name="twitter:card" content="summary_large_image">\n'
             f'<link rel="alternate" type="text/markdown" href="{RAW}/{a["dir"]}/{"README.md" if lang == "en" else "README_ZH.md"}">\n'
             f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")}</script>\n')
    page(lang, a["slug"], title, a[lang], f"<article>\n<h1>{html.escape(h1)}</h1>\n{meta}\n{body}\n</article>", extra)
    a["h1_" + lang] = h1


def index(lang):
    t = T[lang]
    items = "".join(f'<li><h2><a href="{a["slug"]}/">{html.escape(a["h1_" + lang])}</a></h2><p>{html.escape(a[lang])}</p><p><time datetime="{a["published"]}">{day(a["published"], lang)}</time></p></li>\n' for a in ARTICLES)
    page(lang, "", f"{t['tag']} | rayls-verify", t["intro"], f'<h1>{t["tag"]}</h1>\n<p>{t["intro"]}</p>\n<ul class="list">\n{items}</ul>\n<p><a href="{REPO}">{t["code"]}</a></p>', '<meta property="og:type" content="website">\n')


if os.path.exists(OUT): shutil.rmtree(OUT)
os.makedirs(OUT)
open(os.path.join(OUT, "style.css"), "w").write(CSS.lstrip()); open(os.path.join(OUT, ".nojekyll"), "w").close()
for name in os.listdir(os.path.join(ROOT, "tools", "static")):  # files served as they are, such as the search engine ownership file
    shutil.copyfile(os.path.join(ROOT, "tools", "static", name), os.path.join(OUT, name))
for art in ARTICLES:
    for lg in ("en", "zh"): convert(art, lg)
for lg in ("en", "zh"): index(lg)
urls = [("", ARTICLES[0]["published"])] + [(a["slug"], a["published"]) for a in ARTICLES]
open(os.path.join(OUT, "sitemap.xml"), "w").write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + "".join(f"<url><loc>{SITE}{path(s, lg)}</loc><lastmod>{d}</lastmod></url>\n" for s, d in urls for lg in ("en", "zh")) + "</urlset>\n")
print("pages:", sum(f == "index.html" for _, _, fs in os.walk(OUT) for f in fs))
