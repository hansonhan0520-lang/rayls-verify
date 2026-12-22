"""Turn two run logs into images/run.gif: the main run (Besu, Canton, Enygma DvP code) and the Rayls Private Network reading,
line by line and large enough to read without pausing. Lines are shortened, not changed; the full logs are in runs/.
Usage: python3 images/make_gif.py runs/<stamp>.log runs/<stamp>-rayls-private-network/look.log"""
import json, os, re, sys
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
main = [l.rstrip() for l in open(sys.argv[1]) if l.strip()]
look = open(sys.argv[2]).read()
L = [("h", "$ ./run.sh")]
for l in main:
    m = re.match(r"^\s+(besu|canton|enygma)_(\w+)\s+(.*)$", l)
    if re.match(r"^[123]\. ", l): L.append(("s", l))
    elif l.startswith("  Canton full"): L.append(("r", "  pay from whole holding: B's node received " + re.search(r"cash: (\[.*?\])", l)[1]))
    elif l.startswith("  Canton split"): L.append(("y", "  split first:            B's node received " + ("none of A's cash holdings" if "cash: []" in l else "?")))
    elif l.startswith("  Besu full"): L.append(("r", "  whole holding: B's node reads A's account: " + re.search(r"account ([\d.]+)", l)[1]))
    elif l.startswith("  Besu split"): L.append(("r", "  split first:   one hop back to the funding account: " + re.search(r"\['([\d.]+)'\]", l)[1]))
    elif l.startswith("  paying 98,500.00"): L.append(("g", "  whole note: refused, constraint #5146 is not satisfied"))
    elif l.startswith("  Enygma received shielded: bank B"): L.append(("y", "  split first: B's keys open " + re.search(r"open (\[.*?\] out of \d+)", l)[1] + " ciphertexts"))
L += [("h", "$ rayls/run_private_network.sh"), ("s", "4. Rayls Private Network, four members")]
hub = look[look.index("HUB:"):look.index("CHAIN OF A")]
L.append(("w", "  " + hub.splitlines()[0]))
for k, name in (("cash issued by C", "issued by the cash issuer"), ("cash A keeps", "Bank A's remaining cash"), ("cash price", "price paid")):
    l = next(x for x in hub.splitlines() if x.strip().startswith(k)); amt = re.search(r"([\d,]+\.\d\d)", l)[1]
    L.append(("y" if "not found" in l else "w", f"  {name:26}{amt:>14}  " + ("not found in clear on the Hub" if "not found" in l else "in clear on the Hub")))
rec = json.loads(look[look.index("hubCashRecord") + 14:look.index("hubBond ")])["split"]
L.append(("w", "  A opens its own balance record on the Hub: " + ("yes" if rec["A_opens_A_record"] else "no")))
L.append(("y", "  B opens A's record with the right amount:  " + ("yes" if rec["B_opens_A_record_with_right_amount_and_own_blinding"] else "no")))
bond = json.loads(look[look.index("hubBond ") + 8:look.index("comparison ")])
L.append(("r", f"  bonds, whole holding registered: A reads {bond['full']['bank_b_balance_readable_on_hub']:,.2f}"))
L.append(("y", f"  bonds, exact amount registered:  Hub shows {bond['split']['issued_on_hub']:,.2f} only"))

op = look[look.index("OPERATOR'S DATABASE"):look.index("hubCashRecord")] if "OPERATOR'S DATABASE" in look else ""
if op:
    bal = [json.loads(l.split("balance ", 1)[1]) for l in op.splitlines() if l.strip().startswith("balance ")]
    a = next(b for b in bal if b["token"] == "CASHSPLIT" and b["member"] == "A")
    L.append(("w", f"  network operator reads: Bank A has {a['amount'] / 1e18:,.2f} left (by design)"))

mono = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono%s.ttf"
F, B = ImageFont.truetype(mono % "", 24), ImageFont.truetype(mono % "-Bold", 24)
C = {"h": (150, 158, 170), "s": (180, 154, 255), "w": (235, 235, 235), "y": (236, 251, 62), "r": (255, 138, 122), "g": (170, 176, 188)}
LH, PAD, W = 38, 32, 1240
H = PAD * 2 + LH * len(L)
assert max(F.getlength(t) for _, t in L) < W - 2 * PAD, [t for _, t in L if F.getlength(t) >= W - 2 * PAD]
frames, dur = [], []
im = Image.new("RGB", (W, H), (12, 12, 16)); d = ImageDraw.Draw(im)
for i, (k, t) in enumerate(L):
    d.text((PAD, PAD + i * LH), t, font=B if k == "s" else F, fill=C[k])
    frames.append(im.convert("P", palette=Image.ADAPTIVE, colors=32)); dur.append(600 if k in "hs" else 1200)
dur[-1] = 8000
frames[0].save(os.path.join(HERE, "run.gif"), save_all=True, append_images=frames[1:], duration=dur, loop=0)
im.save("/tmp/run-last.png"); print(len(L), "lines", W, H, os.path.getsize(os.path.join(HERE, "run.gif")) // 1024, "KB")
