"""Turn the saved run logs into images/run.gif: the payment day on Besu and Canton, the same day on the Rayls Private Network, and
the finality readings (both sessions, as added up by recheck.py), line by line and large enough to read without pausing. Lines are shortened, not changed; full logs are in runs/.
Usage: python3 images/make_gif.py runs/<stamp>.log runs/<stamp>-rayls-private-network/look.log"""
import json, os, re, sys
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
main, look = [open(f).read() for f in sys.argv[1:3]]; fin = json.load(open(os.path.join(HERE, "..", "data", "summary.json")))["finality"]
L = [("h", "$ ./run.sh"), ("w", "4 banks, 12 payments, " + re.search(r"([\d,]+\.\d\d) in total", main)[1] + " in total"), ("w", "Which payments between OTHER banks can each bank read?")]
for name, title in (("shared Besu ledger", "1. One shared Besu ledger"), ("Canton", "2. Canton 3.6.3, one node per bank")):
    m = re.search(rf"  {name}\s+banks A, B, C: (\d+ of \d+)\s+issuing bank D: (\d+ of \d+)\s+\(control, own payments found: (\d+ of \d+)\)", main)
    L += [("s", title), ("r" if m[1][0] != "0" else "y", f"  banks A, B, C read:    {m[1]}"), ("r" if name[0] == "s" else "w", f"  issuing bank D reads:  {m[2]}"), ("g", f"  own payments found:    {m[3]}  (control)")]
sc, op = json.loads(re.search(r"^score (.*)$", look, re.M)[1]), json.loads(re.search(r"^operator (.*)$", look, re.M)[1])
hub = re.search(r"Hub: (\d+) transactions, (\d+) logs\. Payment amounts found: (\d+) of 12", look)
L += [("h", "$ rayls/run_private_network.sh"), ("s", "3. Rayls Private Network, 4 members"), ("w", f"  Hub searched: {hub[1]} transactions, {hub[2]} logs"), ("y", f"  payment amounts on the Hub:    {hub[3]} of 12"),
      ("y", f"  banks A, B, C read:    {sc['by_banks_that_do_not_issue']}"), ("y", f"  issuing bank D reads:  {sc['by_the_issuing_bank']}"), ("g", f"  own payments found:    {sc['own_payments_found']}  (control)"),
      ("w", f"  network operator reads:  {op['payments_read_with_payer_payee_and_amount']}  (by design)")]
L += [("h", "$ python3 finality.py --minutes 25   (two sessions)"), ("h", "$ python3 recheck.py"), ("s", "4. Is the newest block already final? (both sessions)")]
for c in ("Rayls Public Chain", "Tempo", "Arc", "Solana", "Ethereum", "Base"):
    m = fin[c]; s = m["seconds_median"]; behind = "" if s == 0 else f"median {s / 60:.1f} minutes behind" if s > 60 else f"median {s:.1f} seconds behind"
    L.append(("y" if m["newest_was_final"] > 190 else "w", f"  {c:20s}{m['newest_was_final']:>4d} of {m['readings']}   {behind}".rstrip()))
mono = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono%s.ttf"
F, B = ImageFont.truetype(mono % "", 26), ImageFont.truetype(mono % "-Bold", 26)
C = {"h": (150, 158, 170), "s": (180, 154, 255), "w": (235, 235, 235), "y": (236, 251, 62), "r": (255, 138, 122), "g": (170, 176, 188)}
LH, PAD, W = 40, 34, 1180
H = PAD * 2 + LH * len(L)
assert max(F.getlength(t) for _, t in L) < W - 2 * PAD, [t for _, t in L if F.getlength(t) >= W - 2 * PAD]
frames, dur = [], []; im = Image.new("RGB", (W, H), (12, 12, 16)); d = ImageDraw.Draw(im)
for i, (k, t) in enumerate(L):
    d.text((PAD, PAD + i * LH), t, font=B if k == "s" else F, fill=C[k])
    frames.append(im.copy()); dur.append(700 if k in "hsg" else 1200)
dur[-1] = 8000
pal = im.convert("P", palette=Image.ADAPTIVE, colors=128)  # one palette for all frames, so colors do not shift
frames = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
frames[0].save(os.path.join(HERE, "run.gif"), save_all=True, append_images=frames[1:], duration=dur, loop=0)
im.save("/tmp/run-last.png"); print(len(L), "lines", W, H, os.path.getsize(os.path.join(HERE, "run.gif")) // 1024, "KB,", sum(dur) / 1000, "s")
