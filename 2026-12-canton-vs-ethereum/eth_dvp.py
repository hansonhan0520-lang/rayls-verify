"""Ethereum part of the Canton-vs-Ethereum experiment: the same DvP trade on a geth dev chain.
Imported by experiment.py; run alone for a quick check: python3 eth_dvp.py http://127.0.0.1:8645"""
import json, os, sys
from eth_account import Account
from eth_utils import keccak, to_checksum_address
from web3 import Web3

HERE = os.path.dirname(os.path.abspath(__file__))
TRANSFER = "0x" + keccak(text="Transfer(address,address,uint256)").hex()
BOND, PRICE, SHORT = 10_000, 9_850_000, 9_800_000  # 100.00 bond units; 98,500.00 and 98,000.00 USD (2 decimals)


def load(name):
    return json.load(open(os.path.join(HERE, "contracts", f"{name}.json")))


def run(rpc_url, log=print):
    w3 = Web3(Web3.HTTPProvider(rpc_url))
    dev = w3.eth.accounts[0]  # geth --dev pre-funds one unlocked account; it only hands out gas money here
    who = {n: Account.create() for n in ("registrar", "cashbank", "seller", "buyer")}
    for a in who.values():
        w3.eth.wait_for_transaction_receipt(w3.eth.send_transaction({"from": dev, "to": a.address, "value": w3.to_wei(1, "ether")}))
    tok, dvp_art = load("Token"), load("DvP")

    def send(acct, tx, gas=None):
        tx = {"from": acct.address, "nonce": w3.eth.get_transaction_count(acct.address), "chainId": w3.eth.chain_id,
              "maxFeePerGas": w3.to_wei(5, "gwei"), "maxPriorityFeePerGas": w3.to_wei(1, "gwei"), "gas": gas or 2_000_000, **tx}
        h = w3.eth.send_raw_transaction(acct.sign_transaction(tx).raw_transaction)
        return w3.eth.wait_for_transaction_receipt(h, timeout=60)

    def deploy(acct, art, *args):
        c = w3.eth.contract(abi=art["abi"], bytecode=art["bytecode"])
        rc = send(acct, {"data": c.constructor(*args).build_transaction({"from": acct.address, "gas": 3_000_000})["data"]}, 3_000_000)
        return w3.eth.contract(address=rc.contractAddress, abi=art["abi"])

    def call(c, fn, *a):
        return {"data": getattr(c.functions, fn)(*a)._encode_transaction_data(), "to": c.address}

    bond = deploy(who["registrar"], tok, "Bond 2030", "BOND")
    cash = deploy(who["cashbank"], tok, "Cash bank USD", "USD")
    dvp = deploy(who["seller"], dvp_art)
    send(who["registrar"], call(bond, "mint", who["seller"].address, BOND))
    send(who["cashbank"], call(cash, "mint", who["buyer"].address, PRICE))
    send(who["seller"], call(bond, "approve", dvp.address, BOND))
    rc_offer = send(who["seller"], call(dvp, "offer", who["buyer"].address, bond.address, BOND, cash.address, PRICE))
    oid = dvp.functions.count().call()
    log(f"  seller offers 100.00 BOND for 98,500.00 USD (offer {oid}, tx {rc_offer.transactionHash.hex()[:10]}…)")

    def holdings():
        return {n: {"BOND": bond.functions.balanceOf(who[n].address).call() / 100, "USD": cash.functions.balanceOf(who[n].address).call() / 100}
                for n in ("seller", "buyer")}

    before = holdings()
    # failure case: the buyer approves only 98,000.00, so the cash leg cannot be pulled; the gas is set by hand so the
    # attempt is mined (as it would be on mainnet) instead of being stopped by gas estimation
    send(who["buyer"], call(cash, "approve", dvp.address, SHORT))
    rc_fail = send(who["buyer"], call(dvp, "accept", oid), gas=300_000)
    after_fail = holdings()
    log(f"  buyer accepts with 98,000.00 approved: status {rc_fail.status}, block {rc_fail.blockNumber}; holdings unchanged={after_fail == before}")
    send(who["buyer"], call(cash, "approve", dvp.address, PRICE))
    rc_ok = send(who["buyer"], call(dvp, "accept", oid), gas=300_000)
    after = holdings()
    log(f"  buyer accepts with 98,500.00 approved: status {rc_ok.status}, block {rc_ok.blockNumber}; holdings {after}")

    # what any other node, or anyone with RPC access, reads: no account, no key, just the transaction hashes
    names = {who[n].address.lower(): n for n in who} | {bond.address.lower(): "BOND token", cash.address.lower(): "USD token", dvp.address.lower(): "DvP contract"}

    def outsider_view(rc):
        r = w3.eth.get_transaction_receipt(rc.transactionHash)
        t = w3.eth.get_transaction(rc.transactionHash)
        legs = []
        for lg in r["logs"]:
            if "0x" + lg["topics"][0].hex().removeprefix("0x") == TRANSFER:
                legs.append({"token": names.get(lg["address"].lower(), lg["address"]),
                             "from": names.get("0x" + lg["topics"][1].hex()[-40:], "?"), "to": names.get("0x" + lg["topics"][2].hex()[-40:], "?"),
                             "amount": int(lg["data"].hex(), 16) / 100})
        return {"status": r["status"], "block": r["blockNumber"], "sender": names.get(t["from"].lower(), t["from"]), "target": names.get(t["to"].lower(), t["to"]),
                "input_selector": "0x" + t["input"].hex().removeprefix("0x")[:8], "transfer_legs": legs}

    terms = dvp.functions.offers(oid).call()
    view = {"trade": outsider_view(rc_ok), "failed_attempt": outsider_view(rc_fail),
            "offer_terms_by_eth_call": {"seller": names[terms[0].lower()], "buyer": names[terms[1].lower()], "asset_amount": terms[3] / 100, "cash_amount": terms[5] / 100}}
    log(f"  any node reads the trade: {view['trade']['transfer_legs']}")
    log(f"  any node reads the failed attempt too: status {view['failed_attempt']['status']}, sender {view['failed_attempt']['sender']}, call {view['failed_attempt']['input_selector']}")
    return {"client": w3.client_version, "chain_id": w3.eth.chain_id, "holdings_before": before, "holdings_after_failed": after_fail, "holdings_after_trade": after,
            "failed_status": rc_fail.status, "trade_status": rc_ok.status, "outsider_view": view,
            "atomic_failure": rc_fail.status == 0 and after_fail == before,
            "outsider_reads_both_legs": {l["token"] for l in view["trade"]["transfer_legs"]} == {"BOND token", "USD token"}}


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]), indent=1, default=str))
