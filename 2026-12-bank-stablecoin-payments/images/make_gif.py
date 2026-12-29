"""Turn the saved run logs into images/run.gif: five short screens with type large enough for a phone. Screen 1 is the payment day, 2 to 4
are the three local networks, 5 is the finality reading (both sessions, as added up by recheck.py). Lines are shortened and every screen
says so; the numbers are read from the logs, and the full logs are in runs/.
Usage: python3 images/make_gif.py runs/<stamp>.log runs/<stamp>-rayls-private-network/look.log"""
import json, os, re, sys
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
main, look = [open(f).read() for f in sys.argv[1:3]]; fin = json.load(open(os.path.join(HERE, "..", "data", "summary.json")))["finality"]
row = lambda a, b: a + b.rjust(34 - len(a))
S = [[("h", "$ ./run.sh"), ("s", "One payment day, local networks"), ("w", row("test banks", "4")), ("w", row("payments", "12")),
      ("w", row("in total", re.search(r"([\d,]+\.\d\d) in total", main)[1])), ("y", "Which payments between OTHER"), ("y", "banks can each bank read?")]]
for name, title, note in (("shared Besu ledger", "1. One shared Besu ledger", "plain ERC-20 coin"), ("Canton", "2. Canton 3.6.3", "my own small test contract")):
    m = re.search(rf"  {name}\s+banks A, B, C: (\d+ of \d+)\s+issuing bank D: (\d+ of \d+)\s+\(control, own payments found: (\d+ of \d+)\)", main)
    S.append([("s", title), ("g", note), ("r" if m[1][0] != "0" else "y", row("banks A, B, C read", m[1])), ("r" if name[0] == "s" else "w", row("issuing bank D reads", m[2])),
              ("g", row("control: own payments", m[3]))])
sc, op = json.loads(re.search(r"^score (.*)$", look, re.M)[1]), json.loads(re.search(r"^operator (.*)$", look, re.M)[1])
hub = re.search(r"Hub: (\d+) transactions, (\d+) logs\. Payment amounts found: (\d+) of 12", look)
S.append([("s", "3. Rayls Private Network"), ("g", "demo network, 4 members"), ("y", row("banks A, B, C read", sc["by_banks_that_do_not_issue"])), ("y", row("issuing bank D reads", sc["by_the_issuing_bank"])),
          ("y", row("amounts on the Hub", f"{hub[3]} of 12")), ("w", row("network operator reads", op["payments_read_with_payer_payee_and_amount"])), ("g", row("control: own payments", sc["own_payments_found"]))])
f5 = [("s", "4. Newest block already final?"), ("g", "public mainnets, 2 sessions")]
for c in ("Rayls Public Chain", "Tempo", "Arc", "Solana", "Ethereum", "Base"):
    m = fin[c]; f5.append(("y" if m["newest_was_final"] > 190 else "w", f"{c:<19s}{m['newest_was_final']:>4d} of {m['readings']}"))
f5.append(("w", f"behind: Solana {fin['Solana']['seconds_median']:.1f} s,")); f5.append(("w", f"Ethereum {fin['Ethereum']['seconds_median'] / 60:.1f}, Base {fin['Base']['seconds_median'] / 60:.1f} min"))
S.append(f5)

mono = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono%s.ttf"
SIZE, LH, PAD, W = 38, 56, 36, 860
F, B, N = ImageFont.truetype(mono % "", SIZE), ImageFont.truetype(mono % "-Bold", SIZE), ImageFont.truetype(mono % "", 30)
C = {"h": (150, 158, 170), "s": (180, 154, 255), "w": (235, 235, 235), "y": (236, 251, 62), "r": (255, 138, 122), "g": (170, 176, 188)}
H = PAD * 2 + LH * (max(map(len, S)) + 1) + 10
FOOT = "Shortened. Full logs: runs/ on GitHub"
long = [t for s in S for k, t in s if (B if k == "s" else F).getlength(t) > W - 2 * PAD] + ([FOOT] if N.getlength(FOOT) > W - 2 * PAD else [])
assert not long, long
frames, dur = [], []
for n, s in enumerate(S):
    im = Image.new("RGB", (W, H), (12, 12, 16)); d = ImageDraw.Draw(im)
    d.text((PAD, H - PAD - 34), FOOT, font=N, fill=C["h"]); d.text((W - PAD - N.getlength(f"{n + 1}/{len(S)}"), H - PAD - 34), f"{n + 1}/{len(S)}" if N.getlength(FOOT) < W - 2 * PAD - 80 else "", font=N, fill=C["h"])
    for i, (k, t) in enumerate(s):
        d.text((PAD, PAD + i * LH), t, font=B if k == "s" else F, fill=C[k]); frames.append(im.copy()); dur.append(500 if k in "hsg" else 900)
    dur[-1] = 4500 if n < len(S) - 1 else 7000
sheet = Image.new("RGB", (W, H), (12, 12, 16)); d = ImageDraw.Draw(sheet)
for i, c in enumerate(C.values()):
    d.text((PAD, PAD + i * LH), "one palette for all frames", font=F, fill=c)
pal = sheet.convert("P", palette=Image.ADAPTIVE, colors=128)
frames = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
frames[0].save(os.path.join(HERE, "run.gif"), save_all=True, append_images=frames[1:], duration=dur, loop=0)
print(len(frames), "frames", W, H, os.path.getsize(os.path.join(HERE, "run.gif")) // 1024, "KB,", sum(dur) / 1000, "s; type is", round(SIZE * 390 / W, 1), "px on a 390 px wide phone")
