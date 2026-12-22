"""Combine the three parts into one data file and one log: Canton (work/canton.log), Besu (live nodes), Enygma (work/enygma.json)."""
import argparse, hashlib, json, os, platform, re, sys
from datetime import datetime, timezone
import besu_trade

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = []
LEFT_A, LEFT_B, ALL_A, ALL_B, PAY, QTY = "4901500.00", "1900.00", "5000000.00", "2000.00", "98500.00", "100.00"


def log(s=""):
    print(s, flush=True)
    LOG.append(s)


def canton(path):
    rows = [l.rstrip("\n").split("\t") for l in open(path, errors="replace") if l.startswith("RESULT\t")]
    one = {r[1]: r[2] for r in rows if not r[1].endswith(".tx")}
    assert one.get("done") == "ok", "the Canton script did not finish"
    created = re.compile(r"Settle,Holding\)\),None,<ByteString[^>]*>,Some\(Record\(.*?owner,Some\(Value\(Party\((\w+)::[0-9a-f]+\).*?"
                         r"currency,Some\(Value\(Text\((\w+)\).*?amount,Some\(Value\(Numeric\(([\d.]+)\)")

    def seen(key):
        """{owner: {currency: [amounts]}} for every Holding whose contents this node received."""
        out = {}
        for r in rows:
            if r[1] == key + ".tx":
                for owner, ccy, amt in created.findall(r[2]):
                    lst = out.setdefault(owner, {}).setdefault(ccy, [])
                    v = f"{float(amt):.2f}"
                    if v not in lst:
                        lst.append(v)
        return out

    res = {}
    for case in ("full", "split"):
        b_view, a_view = seen(f"{case}.bankB"), seen(f"{case}.bankA")
        a_cash, b_bond = b_view.get(f"BankA_{case}", {}).get("USD", []), a_view.get(f"BankB_{case}", {}).get("BOND", [])
        # positive control: each bank's own node does hold its own remaining balance
        assert LEFT_A in a_view[f"BankA_{case}"]["USD"] and LEFT_B in b_view[f"BankB_{case}"]["BOND"], "own balance missing"
        assert one[f"{case}.trade"] == "settled"
        res[case] = {"settled": True, "after": {"bank_a": one[f"{case}.after.bankA"], "bank_b": one[f"{case}.after.bankB"]},
                     "bank_b_about_bank_a_cash": {"amounts_received": a_cash, "remaining_balance_read": LEFT_A in a_cash},
                     "bank_a_about_bank_b_bonds": {"amounts_received": b_bond, "remaining_balance_read": LEFT_B in b_bond}}
        log(f"  Canton {case}: bank B's node received these amounts of bank A's cash: {a_cash}; bank A's node, of bank B's bonds: {b_bond}")
    ci, reg = seen("network.cashissuer"), seen("network.registrar")
    res["issuers"] = {"cash_issuer_sees_bank_a_remaining": all(LEFT_A in ci[f"BankA_{c}"]["USD"] for c in ("full", "split")),
                      "registrar_sees_bank_b_remaining": all(LEFT_B in reg[f"BankB_{c}"]["BOND"] for c in ("full", "split"))}
    res["other_bank_transactions"] = int(one["network.otherbank.txcount"])
    log(f"  Canton: another bank on the network received {res['other_bank_transactions']} transactions; the issuers see their own token's holdings: {res['issuers']}")
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--canton-log", default="work/canton.log")
    ap.add_argument("--enygma-json", default="work/enygma.json")
    ap.add_argument("--rpc", nargs=4, default=[f"http://127.0.0.1:{p}" for p in (8541, 8542, 8543, 8544)])
    a = ap.parse_args()
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H%M%SZ") + "-" + platform.machine()
    log(f"Settle-without-balances experiment {stamp}")
    log("One trade: bank A pays 98,500.00 cash for 100.00 of bank B's bonds. Before: A holds 5,000,000.00 cash, B holds 2,000.00 bonds.")
    log("Question to each bank afterwards: how much does the other bank have left? (truth: 4,901,500.00 and 1,900.00)")
    log("\n1. Shared Besu ledger, each bank asks its own node")
    besu = besu_trade.run(dict(zip(("bank_a", "bank_b", "cash_issuer", "registrar"), a.rpc)), log)
    log("\n2. Canton, one participant node per organisation")
    can = canton(a.canton_log)
    log("\n3. Rayls' public Enygma DvP code on a local chain")
    eny = json.load(open(a.enygma_json))
    own, sh = eny["own_deposit"], eny["shielded_in"]
    log(f"  paying 98,500.00 straight out of the 5,000,000.00 note: {own['pay_from_full_note']}")
    for k, v in (("own deposit", own), ("received shielded", sh)):
        b = v["bank_b_about_bank_a_cash"]
        log(f"  Enygma {k}: bank B's keys open {b['amounts_opened']} out of {b['ciphertexts_tried']} ciphertexts; public deposits it can link to bank A: {b['public_deposits_linked_to_other_bank']}")
        log(f"  Enygma {k}: is 4,901,500.00 readable anywhere in {v['transactions_scanned']} transactions? {v['plain_number_in_any_calldata_or_log']['bank_a_left']}")

    def ey(v):  # does either bank open, read or confirm the other's remaining balance?
        return {"bank_b_reads_bank_a": LEFT_A in v["bank_b_about_bank_a_cash"]["amounts_opened"] or v["plain_number_in_any_calldata_or_log"]["bank_a_left"] or v["bank_b_about_bank_a_cash"]["correct_guess_of_remaining_balance_confirmed"],
                "bank_a_reads_bank_b": LEFT_B in v["bank_a_about_bank_b_bonds"]["amounts_opened"] or v["plain_number_in_any_calldata_or_log"]["bank_b_left"] or v["bank_a_about_bank_b_bonds"]["correct_guess_of_remaining_balance_confirmed"],
                "public_deposit_readable": bool(v["bank_b_about_bank_a_cash"]["public_deposits_linked_to_other_bank"])}

    def two(r):
        return {"bank_b_reads_bank_a": r["bank_b_about_bank_a_cash"]["remaining_balance_read"], "bank_a_reads_bank_b": r["bank_a_about_bank_b_bonds"]["remaining_balance_read"]}

    comparison = {"besu_full_holding": two(besu["full"]), "besu_split_first": two(besu["split"]), "canton_full_holding": two(can["full"]), "canton_split_first": two(can["split"]),
                  "enygma_full_holding": "refused by the circuit" if own["pay_from_full_note"].startswith("refused by the circuit") else own["pay_from_full_note"],
                  "enygma_split_first_own_deposit": ey(own), "enygma_split_first_received_shielded": ey(sh)}
    log("\nresult: does a bank read the other bank's remaining balance?")
    for k, v in comparison.items():
        log(f"  {k:38s} {v if isinstance(v, str) else ', '.join(f'{x}={chr(89) if y else chr(110)}' for x, y in v.items())}")
    env = {"machine": platform.machine(), "python": platform.python_version(), "besu_client": besu["client"],
           "canton_version": open("work/canton-version.txt").read().strip() if os.path.exists("work/canton-version.txt") else None,
           "enygma_commit": os.environ.get("ENYGMA_REF"), "dar_sha256": hashlib.sha256(open(os.path.join(HERE, "daml", "balance-privacy-1.0.0.dar"), "rb").read()).hexdigest()}
    if os.environ.get("GITHUB_RUN_ID"):
        env["github_run_url"] = f"https://github.com/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
        env["commit"] = os.environ.get("GITHUB_SHA")
    os.makedirs("data", exist_ok=True); os.makedirs("runs", exist_ok=True)
    json.dump({"stamp_utc": stamp, "env": env, "comparison": comparison, "besu": besu, "canton": can, "enygma": eny}, open(f"data/run-{stamp}.json", "w"), indent=1)
    log("\nenvironment: " + ", ".join(f"{k}={v}" for k, v in env.items() if v))
    open(f"runs/{stamp}.log", "w").write("\n".join(LOG) + "\n")


if __name__ == "__main__":
    main()
