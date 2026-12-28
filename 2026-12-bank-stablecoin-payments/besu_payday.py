"""Shared-ledger part: the payment day of plan.json on one permissioned Besu chain with four validators, one per bank.
The stablecoin is a plain ERC-20 issued by bank D. Afterwards each bank uses ONLY its own node's JSON-RPC to read the ledger."""
import json, os, time
from eth_account import Account
from eth_utils import keccak
from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware
from plan import BANKS, OPENING, PAYMENTS, ISSUER, closing, outsiders, plain

HERE = os.path.dirname(os.path.abspath(__file__))
TRANSFER = "0x" + keccak(text="Transfer(address,address,uint256)").hex()


def connect(url):
    w = Web3(Web3.HTTPProvider(url, request_kwargs={"timeout": 30}))
    w.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
    return w


def run(rpc, log=print):
    node = {b: connect(u) for b, u in zip(BANKS, rpc)}
    art = json.load(open(os.path.join(HERE, "contracts", "Token.json")))
    acct = {b: Account.create() for b in BANKS}
    abi = lambda name, *a: Web3().eth.contract(address=coin, abi=art["abi"]).encode_abi(name, args=list(a))

    def send(b, to=None, data=b""):
        w, a = node[b], acct[b]
        tx = {"from": a.address, "nonce": w.eth.get_transaction_count(a.address), "chainId": w.eth.chain_id, "gasPrice": 0, "gas": 3_000_000, "data": data}
        if to: tx["to"] = to
        rc = w.eth.wait_for_transaction_receipt(w.eth.send_raw_transaction(a.sign_transaction(tx).raw_transaction), timeout=120)
        assert rc.status == 1, "transaction failed"
        return rc

    coin = send(ISSUER, data=node[ISSUER].eth.contract(abi=art["abi"], bytecode=art["bytecode"]).constructor("Bank D dollar", "USD").data_in_transaction).contractAddress
    for b, v in OPENING.items(): send(ISSUER, coin, abi("mint", acct[b].address, v))
    for s, r, v in PAYMENTS: rc = send(s, coin, abi("transfer", acct[r].address, v))
    who = {a.address: b for b, a in acct.items()}  # every bank has paid or been paid by the other three, so it knows their addresses
    seen, balances = {}, {}
    for x in BANKS:
        w = node[x]
        while w.eth.block_number < rc.blockNumber: time.sleep(0.5)
        logs = w.eth.get_logs({"address": coin, "fromBlock": 0, "toBlock": "latest", "topics": [TRANSFER]})
        party = lambda t: who.get(Web3.to_checksum_address("0x" + t.hex()[-40:]))
        seen[x] = [(party(l.topics[1]), party(l.topics[2]), int(l.data.hex(), 16)) for l in logs if party(l.topics[1])]
        c = w.eth.contract(address=coin, abi=art["abi"])
        balances[x] = {b: c.functions.balanceOf(acct[b].address).call() for b in BANKS}
    assert balances["A"] == closing(), "the closing balances are not what the plan says"
    log(f"  12 payments settled; closing balances: " + ", ".join(f"{b} {plain(v)}" for b, v in balances['A'].items()))
    return {"client": node["A"].client_version, "peers": {b: w.net.peer_count for b, w in node.items()},
            "read": {x: [[s, r, plain(v)] for s, r, v in seen[x]] for x in BANKS},
            "closing_balances_read": {x: {b: plain(v) for b, v in balances[x].items() if b != x} for x in BANKS}}
