"""Shared-ledger part: the same bond-for-cash trade on one permissioned Besu chain, twice.
  full  : each bank trades from its main account (an ERC-20 pays the exact amount, so no split is needed)
  split : each bank first moves exactly the traded amount to a fresh account and trades from that one
Afterwards each bank uses ONLY its own node's JSON-RPC to look at the other bank.
Run alone: python3 besu_trade.py <bank A's RPC> <bank B's RPC> <cash issuer's RPC> <registrar's RPC>"""
import json, os, sys, time
from eth_account import Account
from eth_utils import keccak
from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

HERE = os.path.dirname(os.path.abspath(__file__))
TRANSFER = "0x" + keccak(text="Transfer(address,address,uint256)").hex()
CASH_ALL, CASH_PAY, BOND_ALL, BOND_PAY = 500_000_000, 9_850_000, 200_000, 10_000  # hundredths: 5,000,000.00 / 98,500.00 / 2,000.00 / 100.00
ZERO = "0x" + "0" * 40


def money(v):
    return f"{v // 100}.{v % 100:02d}"


def connect(url):
    w = Web3(Web3.HTTPProvider(url, request_kwargs={"timeout": 30}))
    w.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
    return w


def run(rpc, log=print):
    node = {n: connect(u) for n, u in rpc.items()}
    art = {n: json.load(open(os.path.join(HERE, "contracts", f"{n}.json"))) for n in ("Token", "DvP")}

    def send(w, acct, to=None, data=b""):
        tx = {"from": acct.address, "nonce": w.eth.get_transaction_count(acct.address), "chainId": w.eth.chain_id, "gasPrice": w.eth.gas_price if fee else 0, "gas": 3_000_000, "data": data}
        if to:
            tx["to"] = to
        rc = w.eth.wait_for_transaction_receipt(w.eth.send_raw_transaction(acct.sign_transaction(tx).raw_transaction), timeout=120)
        assert rc.status == 1, "transaction failed"
        return rc

    fee = False
    issuer, registrar, deployer = Account.create(), Account.create(), Account.create()
    if os.environ.get("DEV_FUNDS"):  # only for a local dry run on a geth --dev chain, where gas costs money
        fee = True
        w = node["bank_a"]
        for a in (issuer, registrar, deployer):
            w.eth.wait_for_transaction_receipt(w.eth.send_transaction({"from": w.eth.accounts[0], "to": a.address, "value": 10**18}))

    def deploy(w, acct, a, *args):
        c = w.eth.contract(abi=a["abi"], bytecode=a["bytecode"])
        rc = send(w, acct, data=c.constructor(*args).data_in_transaction)
        return rc.contractAddress

    def fn(addr, a, name, *args):
        return Web3().eth.contract(address=addr, abi=art[a]["abi"]).encode_abi(name, args=list(args))

    usd = deploy(node["cash_issuer"], issuer, art["Token"], "Cash token", "USD")
    bond = deploy(node["registrar"], registrar, art["Token"], "Bond 2030", "BOND")
    dvp = deploy(node["registrar"], deployer, art["DvP"])
    out = {}
    for case in ("full", "split"):
        a, b = Account.create(), Account.create()              # main accounts of bank A and bank B
        ta, tb = (Account.create(), Account.create()) if case == "split" else (a, b)  # the accounts that trade
        if fee:
            w = node["bank_a"]
            for x in {a.address, b.address, ta.address, tb.address}:
                w.eth.wait_for_transaction_receipt(w.eth.send_transaction({"from": w.eth.accounts[0], "to": x, "value": 10**18}))
        A, B = node["bank_a"], node["bank_b"]
        send(node["cash_issuer"], issuer, usd, fn(usd, "Token", "mint", a.address, CASH_ALL))
        send(node["registrar"], registrar, bond, fn(bond, "Token", "mint", b.address, BOND_ALL))
        if case == "split":
            send(A, a, usd, fn(usd, "Token", "transfer", ta.address, CASH_PAY))
            send(B, b, bond, fn(bond, "Token", "transfer", tb.address, BOND_PAY))
        send(B, tb, bond, fn(bond, "Token", "approve", dvp, BOND_PAY))
        send(B, tb, dvp, fn(dvp, "DvP", "offer", ta.address, bond, BOND_PAY, usd, CASH_PAY))
        send(A, ta, usd, fn(usd, "Token", "approve", dvp, CASH_PAY))
        oid = A.eth.contract(address=dvp, abi=art["DvP"]["abi"]).functions.count().call()
        rc = send(A, ta, dvp, fn(dvp, "DvP", "accept", oid))
        while B.eth.block_number < rc.blockNumber:
            time.sleep(0.5)

        def look(w, token, counterparty, label):
            """What one bank reads about its counterparty on its own node, starting from the address it traded with."""
            bal = lambda x: w.eth.contract(address=token, abi=art["Token"]["abi"]).functions.balanceOf(x).call()
            res = {"node": label, "balance_of_trading_account": money(bal(counterparty))}
            topic = "0x" + "0" * 24 + counterparty[2:].lower()
            src = [l for l in w.eth.get_logs({"address": token, "fromBlock": 0, "toBlock": "latest", "topics": [TRANSFER, None, topic]})]
            funders = sorted({Web3.to_checksum_address("0x" + l.topics[1].hex()[-40:]) for l in src} - {ZERO})
            res["accounts_that_funded_it"] = len(funders)
            res["balance_of_funding_accounts"] = [money(bal(f)) for f in funders]
            return res

        row = {"settled": True, "bank_b_about_bank_a_cash": look(B, usd, ta.address, "bank B's own node"),
               "bank_a_about_bank_b_bonds": look(A, bond, tb.address, "bank A's own node"),
               "truth": {"bank_a_left": money(CASH_ALL - CASH_PAY), "bank_b_left": money(BOND_ALL - BOND_PAY)}}
        left = {"a": row["truth"]["bank_a_left"], "b": row["truth"]["bank_b_left"]}
        for k, want in (("bank_b_about_bank_a_cash", left["a"]), ("bank_a_about_bank_b_bonds", left["b"])):
            r = row[k]
            r["remaining_balance_read"] = want == r["balance_of_trading_account"] or want in r["balance_of_funding_accounts"]
        out[case] = row
        log(f"  Besu {case}: bank B's node reads bank A's trading account {row['bank_b_about_bank_a_cash']['balance_of_trading_account']}, "
            f"funding account(s) {row['bank_b_about_bank_a_cash']['balance_of_funding_accounts']}")
    out["client"] = node["bank_b"].client_version
    out["peers"] = {n: w.net.peer_count for n, w in node.items()} if not fee else None
    return out


if __name__ == "__main__":
    names = ("bank_a", "bank_b", "cash_issuer", "registrar")
    print(json.dumps(run(dict(zip(names, sys.argv[1:]))), indent=1))
