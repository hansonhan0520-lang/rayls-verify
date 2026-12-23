"""Turn one run log (runs/<stamp>.log) into images/run.gif: the log appears line by line, large enough to read
without pausing. Long hex values and JSON error bodies are shortened; the full values are in the log and data files.
Usage: python3 images/make_gif.py runs/2026-12-15T153215Z-x86_64.log [runs/finality-<stamp>.log]
With a finality log, a second section shows the 25-minute reading: its first and last line, the readings on both
sides of each Ethereum finalization step, and the two summary lines, shortened."""
import os, re, sys, textwrap
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
lines = [l.rstrip() for l in open(sys.argv[1]) if l.strip()]
lines = [l for l in lines if not l.startswith("Canton vs Ethereum experiment")]
sub = [(r"0x[0-9a-fA-F]{12,}", lambda m: m.group(0)[:6] + "…" + m.group(0)[-4:]),
       (r' error=\{"jsonrpc".*?"message":"([^"]+)"\}\}', r" \1"), (r"rejected: CommandFailure ", "rejected: "),
       (r"\.0000000000", ""), (r"'Exercised ", "'"), (r"Created Iou ", "new "), (r"owned by ", "to "),
       (r"\(2026-11-24T11:07:30\.000000Z\)", "(24 Nov)"), (r"all labelled as Enygma or Rayls contracts=True", "all Enygma/Rayls contracts"),
       (r"events \{'Nullifier': (\d+), 'Commitment': (\d+), 'EncryptedNote': (\d+)\}", r"\1 nullifiers, \2 commitments, \3 encrypted notes"),
       (r"remove returned Success; ", "removed; "), (r"auditor token taken just before the restart", "token issued just before the restart"),
       (r"same token after the restart", "after it"), (r"answered=", "ok="), (r"_reads_", "_"), (r"refused_after_withdrawal", "refused_after"),
       (r"keeps_copy_after_removal", "keeps_copy"), (r"gets_new_payment_after_removal", "new_payment"), (r"public_parties_or_amount", "public_sees_parties_or_amount"),
       (r"=True", "=Y"), (r"=False", "=n")]
for pat, rep in sub:
    lines = [re.sub(pat, rep, l) for l in lines]
CMD2 = "$ python3 finality.py --minutes 25 --every 15"
if len(sys.argv) > 2:
    fl = [l.rstrip() for l in open(sys.argv[2]) if l.strip()]
    reads = [l for l in fl if re.match(r"^\d\d:\d\d:\d\d ", l)]
    fin = [re.search(r"finalized (\d+)", l).group(1) for l in reads]
    keep = {0, len(reads) - 1}
    for i in range(1, len(reads)):
        if fin[i] != fin[i - 1]:
            keep |= {i - 1, i}
    picked, last = [], -1
    for i in sorted(keep):
        if i > last + 1:
            picked.append("   …")
        picked.append(reads[i].replace("ethereum finalized ", "eth finalized ").replace(" trails newest by ", " behind newest: ").replace("  |  ", " | "))
        last = i
    summ = []
    for l in fl:
        m = re.match(r"^(ethereum|rayls): .*'readings': (\d+).*'lag_seconds_min': (\d+), 'lag_seconds_median': (\d+), 'lag_seconds_max': (\d+), 'lag_blocks_min': (\d+), 'lag_blocks_max': (\d+)", l)
        if m:
            summ.append(f"{m[1]}: {m[2]} readings, behind newest {m[3]}-{m[5]} s (median {m[4]} s), {m[6]}-{m[7]} blocks")
    lines += [CMD2, "T4 finality over 25 minutes (15 Dec, 17:45-18:10 UTC)"] + picked + summ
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
    if l.startswith("$ "):
        return GRY, FONT
    if re.match(r"^(T\d|result table)", l):
        return PUR, BOLD
    if "any node reads" in l or "Ethereum=Y" in l:
        return YEL, FONT
    if "rejected" in l or "nothing" in l or "0 transaction" in l:
        return GRY, FONT
    return WHT, FONT


assert all(FONT.getlength(x) <= W - 2 * PAD for x, _ in parts)
frames, durations = [], []
for k in range(1, len(parts) + 1):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.text((PAD, PAD - 6), "$ ./run.sh      # rayls-verify / 2026-12-canton-vs-ethereum", font=FONT, fill=GRY)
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
