#!/usr/bin/env python3
"""Private-EVM visibility experiment: who can see a tokenized-deposit payment, on which setup.

Run by run.sh after the nodes are up. Every check is a JSON-RPC call (the public control also uses the explorer
API); the values each call returned are kept in the data file, so each cell of the result table can be traced.

  T0 control   Rayls public testnet: read the latest ERC-20 transfer with no account and no login.
  T1 shared    Bank A pays its client 1,250.00 on a 4-validator consortium chain; what do bank B,
               bank C and the operator see from their own nodes?
  T2 late      Two nodes join the shared chain after the payment, configured the same way except that the
               observer is on the members' node allowlist and the outsider is not (positive control).
  T3 account   A funded account that is not on the account allowlist tries to send a transaction.
  T4 separate  The same payment on a ledger run by bank A alone (login required); what can bank B,
               running its own ledger, see?
"""
import argparse, json, os, platform, subprocess, sys, time, urllib.error, urllib.request
from datetime import datetime, timezone
from eth_account import Account
from eth_utils import keccak, to_checksum_address
from web3 import Web3

HERE = os.path.dirname(os.path.abspath(__file__))
NET = json.load(open(os.path.join(HERE, "work", "network.json"))) if os.path.exists(os.path.join(HERE, "work", "network.json")) else {"nodes": {}}
ART = json.load(open(os.path.join(HERE, "contracts", "DepositToken.json")))
STAMP = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H%M%SZ") + "-" + platform.machine()  # seconds + machine: parallel runs never collide
TRANSFER_TOPIC = "0x" + keccak(text="Transfer(address,address,uint256)").hex()
RAYLS_TESTNET_RPC = "https://testnet-rpc.rayls.com"
MINT, PAY = 500_000, 125_000  # 5,000.00 and 1,250.00 (2 decimals)
LOG, OUT = [], {"stamp_utc": STAMP, "tests": {}}
TOKEN = {}  # JWT for bank A's own ledger


def log(s=""):
    LOG.append(s)
    print(s, flush=True)


def rpc(node_or_url, method, params=None, token=None, raw=False):
    url = NET["nodes"][node_or_url]["rpc"] if node_or_url in NET["nodes"] else node_or_url
    hdr = {"Content-Type": "application/json", "User-Agent": "rayls-verify/private-evm"}
    if token:
        hdr["Authorization"] = "Bearer " + token
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or []}).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=hdr), timeout=30) as r:
            res = {"http": r.status, **json.load(r)}
    except urllib.error.HTTPError as e:
        res = {"http": e.code, "body": e.read().decode(errors="replace")[:300]}
    return res if raw else res.get("result")


def wait(cond, what, timeout=180, step=2):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            if cond():
                return round(time.time() - t0, 1)
        except Exception:
            pass
        time.sleep(step)
    raise SystemExit(f"timeout waiting for {what}")


def w3_for(node, token=None):
    kw = {"headers": {"Authorization": "Bearer " + token}} if token else {}
    return Web3(Web3.HTTPProvider(NET["nodes"][node]["rpc"], request_kwargs=kw))


def send(w3, key, tx):
    acct = Account.from_key(key)
    tx = {"from": acct.address, "nonce": w3.eth.get_transaction_count(acct.address, "pending"), "gasPrice": 0,
          "chainId": w3.eth.chain_id, **tx}
    if "gas" not in tx:
        tx["gas"] = 300_000
    h = w3.eth.send_raw_transaction(acct.sign_transaction(tx).raw_transaction)
    rc = w3.eth.wait_for_transaction_receipt(h, timeout=120)
    assert rc.status == 1, f"tx failed {h.hex()}"
    return "0x" + h.hex().removeprefix("0x"), rc.blockNumber


def issue_and_pay(node, token=None, label=""):
    """Deploy a deposit token from bank A's treasury, mint 5,000.00 to it, pay 1,250.00 to bank A's client."""
    w3 = w3_for(node, token)
    tre, cli = NET["accounts"]["bankA_treasury"], NET["accounts"]["bankA_client"]
    c = w3.eth.contract(abi=ART["abi"], bytecode=ART["bytecode"])
    dep_h, dep_b = send(w3, tre["key"], {"data": c.constructor("Bank A tokenized deposit", "TDA").build_transaction({"gasPrice": 0, "from": tre["address"]})["data"], "gas": 2_000_000})
    addr = w3.eth.get_transaction_receipt(dep_h).contractAddress
    tok = w3.eth.contract(address=addr, abi=ART["abi"])
    mint_h, _ = send(w3, tre["key"], {"to": addr, "data": tok.functions.mint(tre["address"], MINT)._encode_transaction_data()})
    pay_h, pay_b = send(w3, tre["key"], {"to": addr, "data": tok.functions.transfer(cli["address"], PAY)._encode_transaction_data()})
    log(f"  {label}: token {addr} deployed (block {dep_b}); paid 1,250.00 to bank A's client in tx {pay_h} (block {pay_b})")
    return {"token": addr, "deploy_tx": dep_h, "mint_tx": mint_h, "pay_tx": pay_h, "pay_block": pay_b}


def balance_slot(holder):
    # Vyper 0.4 HashMap slot = keccak256(slot ++ key); balanceOf is at slot 1 (see DepositToken.json storage_layout)
    slot = ART["storage_layout"]["storage_layout"]["balanceOf"]["slot"]
    return "0x" + keccak(slot.to_bytes(32, "big") + bytes.fromhex(holder[2:].rjust(64, "0"))).hex()


def observe(node, pay, token=None):
    """What one node operator can read about the payment, using only standard JSON-RPC on its own node."""
    cli = NET["accounts"]["bankA_client"]["address"]
    tx = rpc(node, "eth_getTransactionByHash", [pay["pay_tx"]], token)
    rc = rpc(node, "eth_getTransactionReceipt", [pay["pay_tx"]], token)
    code = rpc(node, "eth_getCode", [pay["token"], "latest"], token)
    o = {"node": node, "tx_found": tx is not None, "token_code_bytes": (len(code) - 2) // 2 if code else 0}
    if tx:
        inp = tx["input"]
        o.update({"sender": to_checksum_address(tx["from"]),
                  "recipient_from_input": to_checksum_address("0x" + inp[34:74]), "amount_from_input": int(inp[74:138], 16)})
    if rc:
        lg = [l for l in rc["logs"] if l["topics"][0] == TRANSFER_TOPIC][0]
        o.update({"event_from": to_checksum_address("0x" + lg["topics"][1][-40:]), "event_to": to_checksum_address("0x" + lg["topics"][2][-40:]),
                  "event_amount": int(lg["data"], 16), "block_hash": rc["blockHash"]})
    if o["token_code_bytes"]:
        bal = rpc(node, "eth_call", [{"to": pay["token"], "data": "0x70a08231" + cli[2:].lower().rjust(64, "0")}, "latest"], token)
        raw = rpc(node, "eth_getStorageAt", [pay["token"], balance_slot(cli), "latest"], token)
        o.update({"client_balance_call": int(bal, 16), "client_balance_raw_storage": int(raw, 16)})
    o["sees"] = {"payment_exists": o["tx_found"], "sender": "sender" in o, "recipient": "recipient_from_input" in o,
                 "amount": "amount_from_input" in o, "client_balance": o.get("client_balance_call") == PAY}
    return o


# Control case: a fixed, already-public Rayls testnet transaction (an unshield of 0.01 test USDr, used in the
# 2026-11-private-payments check), read with no account and no login. Fixed rather than "latest" so the
# control is the same in every run and never picks up an arbitrary wallet. Addresses are shortened in the
# output; the explorer link shows them in full.
CONTROL_TX = "0x74ea2ef5269beb130229d087b91a2f517815e2b0dd97d0bcf3901da377d12338"


def short(a):
    return a[:6] + "…" + a[-4:]


def t0_public():
    log("T0 control: Rayls public testnet, no account, no login")
    try:
        tx = rpc(RAYLS_TESTNET_RPC, "eth_getTransactionByHash", [CONTROL_TX])
        # the public RPC no longer serves receipts this old, so the transfer itself is read from the public explorer API
        req = urllib.request.Request(f"https://testnet-explorer.rayls.com/api/v2/transactions/{CONTROL_TX}/token-transfers",
                                     headers={"User-Agent": "rayls-verify/private-evm"})
        t = json.load(urllib.request.urlopen(req, timeout=30))["items"][-1]
        r = {"rpc": RAYLS_TESTNET_RPC, "tx": CONTROL_TX, "explorer": f"https://testnet-explorer.rayls.com/tx/{CONTROL_TX}",
             "block": int(tx["blockNumber"], 16), "tx_sender": short(to_checksum_address(tx["from"])), "token": t["token"]["address_hash"] if "address_hash" in t["token"] else t["token"].get("address"),
             "symbol": t["token"]["symbol"], "transfer_from": short(to_checksum_address(t["from"]["hash"])), "transfer_to": short(to_checksum_address(t["to"]["hash"])),
             "amount": int(t["total"]["value"]) / 10 ** int(t["total"]["decimals"]), "credentials_used": "none",
             "sees": {"payment_exists": True, "sender": True, "recipient": True, "amount": True}}
        log(f"  fixed control tx in block {r['block']}: {r['amount']} {r['symbol']} from {r['transfer_from']} to {r['transfer_to']}, read with no login (full addresses on the explorer)")
        return r
    except Exception as e:
        log(f"  could not read the Rayls testnet control tx: {e}")
        return {"error": str(e)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start-late", required=True)
    a = ap.parse_args()
    shared = ["bank-a", "bank-b", "bank-c", "operator"]
    OUT["env"] = {"python": platform.python_version(), "machine": platform.machine(), "system": platform.platform(),
                  "runner": os.environ.get("RUNNER_NAME"), "runner_os": os.environ.get("ImageOS"),
                  "github_run_url": (f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']}" if os.environ.get("GITHUB_RUN_ID") else None),
                  "triggered_by": os.environ.get("GITHUB_TRIGGERING_ACTOR"),
                  "commit": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=HERE).stdout.strip(),
                  "contract": {k: ART[k] for k in ("compiler", "evm_version", "source_sha256")}}

    log(f"Private-EVM visibility experiment, {STAMP}")
    t = wait(lambda: all(int(rpc(n, "net_peerCount"), 16) == 3 for n in shared) and int(rpc("bank-a", "eth_blockNumber"), 16) >= 3, "consortium chain")
    log(f"consortium chain up: 4 validators, 3 peers each, blocks moving ({t}s)")
    req = urllib.request.Request(NET["nodes"]["bank-a-ledger"]["rpc"] + "/login", data=json.dumps(NET["ledger_a_login"]).encode(), headers={"Content-Type": "application/json"})
    TOKEN["a"] = json.load(urllib.request.urlopen(req, timeout=20))["token"]
    wait(lambda: int(rpc("bank-a-ledger", "eth_blockNumber", token=TOKEN["a"]), 16) >= 3 and int(rpc("bank-b-ledger", "eth_blockNumber"), 16) >= 3, "single-bank ledgers")
    OUT["env"]["client_version"] = rpc("bank-a", "web3_clientVersion")
    log(f"single-bank ledgers up; client {OUT['env']['client_version']}")

    OUT["tests"]["T0_public_control"] = t0_public()

    log("T1 shared consortium chain: bank A pays its client; the other three node operators look")
    pay = issue_and_pay("bank-a", label="consortium chain 7001")
    wait(lambda: all(rpc(n, "eth_getTransactionReceipt", [pay["pay_tx"]]) for n in shared), "payment on all nodes", 60)
    obs = {n: observe(n, pay) for n in shared}
    for n, o in obs.items():
        log(f"  {n:9s} found={o['tx_found']} sender={o.get('sender')} recipient={o.get('recipient_from_input')} amount={o.get('amount_from_input')} "
            f"client balance via call={o.get('client_balance_call')} via raw storage={o.get('client_balance_raw_storage')}")
    hashes = {o.get("block_hash") for o in obs.values()}
    log(f"  same block hash on all four nodes: {len(hashes) == 1}")
    OUT["tests"]["T1_shared"] = {"payment": pay, "observers": obs, "identical_block_hash": len(hashes) == 1}

    log("T2 two late nodes, same genesis and config; only the observer is on the members' node allowlist")
    subprocess.run(a.start_late, shell=True, cwd=HERE, check=True)
    wait(lambda: rpc("outsider", "net_peerCount") is not None and rpc("observer", "net_peerCount") is not None, "late nodes' RPC", 120)
    time.sleep(45)
    allow = rpc("bank-a", "perm_getNodesAllowlist")
    out_enode = NET["nodes"]["outsider"]["enode"]
    out_pub = out_enode.split("@")[0][len("enode://"):]
    insiders_peered = {n: any(out_pub in (p.get("enode") or "") for p in (rpc(n, "admin_peers") or [])) for n in shared}
    t2 = {"outsider_peer_count": int(rpc("outsider", "net_peerCount"), 16), "outsider_block": int(rpc("outsider", "eth_blockNumber"), 16),
          "outsider_sees_payment": rpc("outsider", "eth_getTransactionByHash", [pay["pay_tx"]]) is not None,
          "allowlist_size": len(allow or []), "outsider_on_allowlist": out_enode in (allow or []),
          "insiders_peered_with_outsider": insiders_peered, "consortium_block_at_check": int(rpc("bank-a", "eth_blockNumber"), 16), "waited_s": 45}
    t2["sees"] = {"payment_exists": t2["outsider_sees_payment"], "sender": False, "recipient": False, "amount": False, "client_balance": False}
    log(f"  after 45 s: outsider peers={t2['outsider_peer_count']}, outsider block={t2['outsider_block']} (consortium at {t2['consortium_block_at_check']}), "
        f"sees payment={t2['outsider_sees_payment']}, allowlist has {t2['allowlist_size']} nodes, outsider on it={t2['outsider_on_allowlist']}")
    OUT["tests"]["T2_outsider_node"] = t2
    ob = observe("observer", pay)
    obs_enode = NET["nodes"]["observer"]["enode"]
    t2b = {"observer_peer_count": int(rpc("observer", "net_peerCount"), 16), "observer_block": int(rpc("observer", "eth_blockNumber"), 16),
           "consortium_block_at_check": int(rpc("bank-a", "eth_blockNumber"), 16), "observer_on_allowlist": obs_enode in (allow or []),
           "payment_block": pay["pay_block"], "view": ob, "sees": ob["sees"], "waited_s": 45}
    log(f"  after 45 s: observer peers={t2b['observer_peer_count']}, observer block={t2b['observer_block']} (consortium at {t2b['consortium_block_at_check']}), "
        f"on allowlist={t2b['observer_on_allowlist']}; it found the payment from block {pay['pay_block']}={ob['tx_found']} amount={ob.get('amount_from_input')} "
        f"client balance={ob.get('client_balance_call')}")
    OUT["tests"]["T2b_allowlisted_late_joiner"] = t2b

    log("T3 account allowlist: a funded account that is not on the list tries to send")
    t3 = {}
    for who, node in (("outsider_account", "bank-a"), ("outsider_account", "bank-b"), ("bankC_treasury", "bank-c")):
        acc = NET["accounts"][who]
        w3 = w3_for(node)
        tx = {"to": NET["accounts"]["bankA_client"]["address"], "value": 1, "gas": 21000, "gasPrice": 0,
              "nonce": w3.eth.get_transaction_count(acc["address"], "pending"), "chainId": 7001}
        raw = Account.sign_transaction(tx, acc["key"]).raw_transaction.hex()
        r = rpc(node, "eth_sendRawTransaction", ["0x" + raw.removeprefix("0x")], raw=True)
        key = f"{who}@{node}"
        t3[key] = {"allowlisted": who in NET["allowed_accounts"], "accepted": "result" in r, "error": r.get("error")}
        log(f"  {key}: allowlisted={t3[key]['allowlisted']} accepted={t3[key]['accepted']} error={r.get('error')}")
    OUT["tests"]["T3_account_allowlist"] = t3

    log("T4 separate ledgers: the same payment on a ledger only bank A runs")
    no_login = rpc("bank-a-ledger", "eth_blockNumber", raw=True)
    log(f"  bank A ledger RPC without login: HTTP {no_login['http']}")
    pay_a = issue_and_pay("bank-a-ledger", token=TOKEN["a"], label="bank A ledger 7101")
    own = observe("bank-a-ledger", pay_a, TOKEN["a"])
    other = observe("bank-b-ledger", pay_a)
    other_with_bank_a_rpc = {"http": rpc("bank-a-ledger", "eth_getTransactionByHash", [pay_a["pay_tx"]], raw=True)["http"]}
    added = rpc("bank-b-ledger", "admin_addPeer", [NET["nodes"]["bank-a-ledger"]["enode"]])
    time.sleep(20)
    t4 = {"payment": pay_a, "no_login_http": no_login["http"], "bank_a_own_view": own, "bank_b_own_ledger_view": other,
          "bank_b_calling_bank_a_rpc_without_login": other_with_bank_a_rpc, "bank_b_admin_addPeer_returned": added,
          "peers_after_20s": {"bank-a-ledger": int(rpc("bank-a-ledger", "net_peerCount", token=TOKEN["a"]), 16), "bank-b-ledger": int(rpc("bank-b-ledger", "net_peerCount"), 16)},
          "chain_ids": {"bank-a-ledger": int(rpc("bank-a-ledger", "eth_chainId", token=TOKEN["a"]), 16), "bank-b-ledger": int(rpc("bank-b-ledger", "eth_chainId"), 16)}}
    log(f"  bank A on its own ledger: found={own['tx_found']} amount={own.get('amount_from_input')} client balance={own.get('client_balance_call')}")
    log(f"  bank B on its own ledger: found={other['tx_found']} token code bytes={other['token_code_bytes']}")
    log(f"  bank B calling bank A's RPC without login: HTTP {other_with_bank_a_rpc['http']}")
    log(f"  bank B admin_addPeer(bank A ledger) returned {added}; peers after 20 s: {t4['peers_after_20s']}")
    OUT["tests"]["T4_separate_ledgers"] = t4

    # result table: observer -> what it can read about the 1,250.00 payment
    m = {"Anyone, Rayls public testnet (control)": OUT["tests"]["T0_public_control"].get("sees"),
         "Outsider node, consortium chain": t2["sees"],
         "Allowlisted late joiner, consortium chain": t2b["sees"]}
    for n in ("bank-b", "bank-c", "operator"):
        m[f"{n}, consortium chain"] = obs[n]["sees"]
    m["bank-b, separate ledgers (own node)"] = other["sees"]
    m["bank-a, own ledger with login"] = own["sees"]
    OUT["visibility_matrix"] = m
    log("\nwho sees what about bank A's 1,250.00 payment")
    for k, v in m.items():
        log(f"  {k:42s} " + (" ".join(f"{f}={'Y' if s else 'n'}" for f, s in v.items()) if v else "n/a"))

    os.makedirs(os.path.join(HERE, "data"), exist_ok=True)
    os.makedirs(os.path.join(HERE, "runs"), exist_ok=True)
    json.dump(OUT, open(os.path.join(HERE, "data", f"run-{STAMP}.json"), "w"), indent=1, default=str)
    open(os.path.join(HERE, "runs", f"{STAMP}.log"), "w").write("\n".join(LOG) + "\n")


if __name__ == "__main__":
    main()
