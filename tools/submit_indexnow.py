#!/usr/bin/env python3
"""Tell Bing and the other IndexNow search engines about the web pages, after docs/ is pushed and live.

  python3 tools/submit_indexnow.py            all addresses in docs/sitemap.xml
  python3 tools/submit_indexnow.py <slug>     only the pages of one article

The key file in tools/static/ is public by design: it shows that the sender controls this folder of the site."""
import glob, json, os, re, sys, urllib.error, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://hansonhan0520-lang.github.io/rayls-verify/"
key = next(k for k in (os.path.basename(f)[:-4] for f in glob.glob(os.path.join(ROOT, "tools/static/*.txt"))) if re.fullmatch("[0-9a-f]{32}", k))
urls = re.findall("<loc>(.*?)</loc>", open(os.path.join(ROOT, "docs/sitemap.xml")).read())
if len(sys.argv) > 1: urls = [u for u in urls if sys.argv[1] in u]
assert urls, "no address matches"
for u in [f"{SITE}{key}.txt"] + urls:
    assert urllib.request.urlopen(u, timeout=30).status == 200, u
body = json.dumps({"host": "hansonhan0520-lang.github.io", "key": key, "keyLocation": f"{SITE}{key}.txt", "urlList": urls}).encode()
try:
    r = urllib.request.urlopen(urllib.request.Request("https://api.indexnow.org/indexnow", body, {"Content-Type": "application/json; charset=utf-8"}), timeout=30)
    print(r.status, "received," if r.status == 200 else "received, key check pending,", len(urls), "addresses")
except urllib.error.HTTPError as e:
    sys.exit(f"refused: {e.code} {e.read()[:300]}")
