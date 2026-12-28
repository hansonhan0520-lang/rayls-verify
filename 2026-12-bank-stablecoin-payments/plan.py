"""The payment day that every setup runs (plan.json), and the arithmetic that follows from it."""
import json, os

P = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "plan.json")))
BANKS, OPENING, ISSUER = "ABCD", P["opening"], "D"
PAYMENTS = [tuple(p) for p in P["payments"]]
money = lambda v: f"{v / 100:,.2f}"
plain = lambda v: f"{v // 100}.{v % 100:02d}"


def closing():
    b = dict(OPENING)
    for s, r, v in PAYMENTS:
        b[s] -= v; b[r] += v
    return b


def outsiders(s, r):
    return [x for x in BANKS if x not in (s, r)]


def funding():
    """Cash needed to make the day's payments: one by one as they come, or as one net amount per bank at the end."""
    net = {b: closing()[b] - OPENING[b] for b in BANKS}
    low, bal = {b: 0 for b in BANKS}, {b: 0 for b in BANKS}
    for s, r, v in PAYMENTS:
        bal[s] -= v; bal[r] += v; low[s] = min(low[s], bal[s])
    return {"gross": sum(v for *_, v in PAYMENTS), "net_position": net, "net_total": sum(v for v in net.values() if v > 0),
            "prefunding_one_by_one": {b: -low[b] for b in BANKS}, "prefunding_total": -sum(low.values())}


assert len({v for *_, v in PAYMENTS} | set(OPENING.values())) == 16, "every amount must be distinct, so that finding one identifies one payment"
assert {(s, r) for s, r, _ in PAYMENTS} == {(a, b) for a in BANKS for b in BANKS if a != b}, "every bank pays every other bank once"
assert sum(closing().values()) == sum(OPENING.values())
if __name__ == "__main__":
    print("closing", {k: money(v) for k, v in closing().items()})
    f = funding(); print("gross", money(f["gross"]), "| net total", money(f["net_total"]), "| prefunding", money(f["prefunding_total"]), {k: money(v) for k, v in f["prefunding_one_by_one"].items()})
