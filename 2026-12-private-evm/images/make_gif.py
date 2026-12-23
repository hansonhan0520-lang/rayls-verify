"""Turn one run log (runs/<stamp>.log) into images/run.gif: the log appears line by line, large enough to read
without pausing. Long hex values are shortened (0x6F5A…89D0); the full values are in the log and data files.
Usage: python3 images/make_gif.py runs/2026-12-03T0345Z.log"""
import os, re, sys, textwrap
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
src = sys.argv[1]
lines = [l.rstrip() for l in open(src)]
lines = [re.sub(r"0x[0-9a-fA-F]{12,}", lambda m: m.group(0)[:6] + "…" + m.group(0)[-4:], l) for l in lines]
lines = [l.replace("payment_exists", "exists").replace("client_balance", "balance").replace("recipient", "to") for l in lines]
# Wrap long lines instead of cutting them, so that nothing in the animation ends in an ellipsis. A wrapped part keeps its line's colour.
WIDTH, parts = 98, []
for l in lines:
    p = textwrap.wrap(l.strip(), WIDTH, initial_indent=l[:len(l) - len(l.lstrip())], subsequent_indent=" " * 8, break_on_hyphens=False) if len(l) > WIDTH else [l]
    parts += [(x, l) for x in p]

FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 21)
BOLD = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 21)
W, LH, PAD = 1320, 29, 28
H = PAD * 2 + LH * (len(parts) + 1)
YEL, PUR, WHT, GRY, BG = (236, 251, 62), (180, 154, 255), (235, 235, 235), (140, 148, 160), (12, 12, 16)


def colour(l):
    if re.match(r"^(T\d|who sees)", l):
        return PUR, BOLD
    if "=Y" in l and "=n" not in l:
        return YEL, FONT
    if "=n" in l and "=Y" not in l or "HTTP 401" in l or "accepted=False" in l or "found=False" in l or "peers=0" in l:
        return GRY, FONT
    return WHT, FONT


assert all(FONT.getlength(x) <= W - 2 * PAD for x, _ in parts)
frames, durations = [], []
for k in range(1, len(parts) + 1):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.text((PAD, PAD - 6), "$ MODE=docker ./run.sh      # rayls-verify / 2026-12-private-evm", font=FONT, fill=GRY)
    for i, (x, l) in enumerate(parts[:k]):
        c, f = colour(l)
        d.text((PAD, PAD + LH * (i + 1)), x, font=f, fill=c)
    frames.append(im.convert("P", palette=Image.ADAPTIVE, colors=32))
    durations.append(900 if parts[k - 1][0].startswith(("T", "who")) else 500)
durations[-1] = 6000
out = os.path.join(HERE, "run.gif")
frames[0].save(out, save_all=True, append_images=frames[1:], duration=durations, loop=0, optimize=True)
print(out, len(frames), "frames", os.path.getsize(out) // 1024, "KB")
