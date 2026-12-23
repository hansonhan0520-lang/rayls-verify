"""Turn one run log (runs/<stamp>.log) into images/run.gif: the log appears line by line, large enough to read
without pausing. Long hex values and JSON error bodies are shortened; the full values are in the log and data files.
Usage: python3 images/make_gif.py runs/2026-12-08T150722Z-x86_64.log"""
import os, re, sys, textwrap
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
lines = [l.rstrip() for l in open(sys.argv[1]) if l.strip()]
lines = [l for l in lines if not l.startswith(("Auditor-access experiment", "consortium chain up", "company ledger up"))]
sub = [(r"0x[0-9a-fA-F]{12,}", lambda m: m.group(0)[:6] + "…" + m.group(0)[-4:]),
       (r' error=\{"jsonrpc".*?"message":"([^"]+)"\}\}', r" \1"), (r"rejected: CommandFailure ", "rejected: "),
       (r"T6 Canton \(4 participant nodes\): .*", "T6 Canton, 4 participant nodes: company holds 2 payments, auditor 1 (the 1,250.00), competitor 0"),
       (r"\(2026-11-24T11:07:30\.000000Z\)", "(24 Nov)"), (r"all labelled as Enygma or Rayls contracts=True", "all Enygma/Rayls contracts"),
       (r"events \{'Nullifier': (\d+), 'Commitment': (\d+), 'EncryptedNote': (\d+)\}", r"\1 nullifiers, \2 commitments, \3 encrypted notes"),
       (r"remove returned Success; ", "removed; "), (r"auditor token taken just before the restart", "token issued just before the restart"),
       (r"same token after the restart", "after it"), (r"answered=", "ok="), (r"_reads_", "_"), (r"refused_after_withdrawal", "refused_after"),
       (r"keeps_copy_after_removal", "keeps_copy"), (r"gets_new_payment_after_removal", "new_payment"), (r"public_parties_or_amount", "public_sees_parties_or_amount"),
       (r"=True", "=Y"), (r"=False", "=n")]
for pat, rep in sub:
    lines = [re.sub(pat, rep, l) for l in lines]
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
    if re.match(r"^(T\d|result table)", l):
        return PUR, BOLD
    if "competitor" in l and ("=Y" in l and "=n" not in l):
        return YEL, FONT
    if "HTTP 401" in l or "rejected" in l or "peers=0" in l:
        return GRY, FONT
    return WHT, FONT


assert all(FONT.getlength(x) <= W - 2 * PAD for x, _ in parts)
frames, durations = [], []
for k in range(1, len(parts) + 1):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.text((PAD, PAD - 6), "$ MODE=docker ./run.sh      # rayls-verify / 2026-12-auditor-access", font=FONT, fill=GRY)
    for i, (x, l) in enumerate(parts[:k]):
        c, f = colour(l)
        d.text((PAD, PAD + LH * (i + 1)), x, font=f, fill=c)
    frames.append(im.convert("P", palette=Image.ADAPTIVE, colors=32))
    durations.append(1000 if re.match(r"^(T\d|result)", parts[k - 1][0]) else 550)
durations[-1] = 7000
out = os.path.join(HERE, "run.gif")
frames[0].save(out, save_all=True, append_images=frames[1:], duration=durations, loop=0, optimize=True)
frames[-1].convert("RGB").save(os.path.join("/tmp", "run-last.png"))
print(out, len(frames), "frames", os.path.getsize(out) // 1024, "KB", W, H)
