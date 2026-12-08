#!/usr/bin/env python3
"""Auditor-access experiment: can an auditor read a company's payments while a competitor cannot?

Run by run.sh. Every Besu check is a JSON-RPC call; every value a call returned is kept in the data file, so each
cell of the result table can be traced. The Canton part runs first (canton/audit.canton) and is parsed here.

  T0 public    Enygma Public testnet pilot (Rayls): what anyone reads of one fixed, already-public shielded payment.
  T1 shared    The company pays two suppliers on a 4-validator consortium chain that a competitor and the auditor
               also run nodes on. What do their nodes show?
  T2 login     The same two payments on a ledger the company runs alone. The auditor gets a login limited to read
               methods; the competitor has none. What can each read, and can the auditor write?
  T3 node      Two nodes join the company's ledger after the payments, configured the same way except that the
               auditor's node is on the company's node allowlist and the competitor's is not.
  T4 unpeer    The company removes the auditor's node from its allowlist and makes a third payment.
  T5 revoke    The company restarts its node without the auditor's login.
  T6 canton    Canton network, four participant nodes: the company lists the auditor as a viewer on one payment only.
"""
import argparse, json, os, platform, re, subprocess, time, urllib.error, urllib.request
from datetime import datetime, timezone
from eth_account import Account
from eth_utils import keccak, to_checksum_address
from web3 import Web3

HERE = os.path.dirname(os.path.abspath(__file__))
NETF = os.path.join(HERE, "work", "network.json")
NET = json.load(open(NETF)) if os.path.exists(NETF) else {"nodes": {}}
ART = json.load(open(os.path.join(HERE, "contracts", "DepositToken.json")))
STAMP = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H%M%SZ") + "-" + platform.machine()
TRANSFER_TOPIC = "0x" + keccak(text="Transfer(address,address,uint256)").hex()
MINT = 1_000_000                                   # 10,000.00 (2 decimals)
P1, P2, P3 = 125_000, 80_000, 30_000               # 1,250.00 to supplier 1 (in audit scope), 800.00 to supplier 2 (not), 300.00 later
LOG, OUT = [], {"stamp_utc": STAMP, "tests": {}}
TOK = {}

# Enygma Public testnet pilot: one fixed shielded payment, already published in 2026-11-private-payments.
# Fixed, never "the latest", so the check is the same in every run and never picks up an arbitrary wallet.
ENYGMA_TX = "0x5a84068136fbc126a59cea8b0dc008ccf95c05de78d906395c3ed1db2190f450"
EXPLORER = "https://testnet-explorer.rayls.com/api/v2/"
ENYGMA_KNOWN = {
    "0xa5f0c684eb49866a9f62f901cd85f98a19da0ac8": "Enygma relayer (run by Rayls)",
    "0xca11bde05977b3631167028862be2a173976ca11": "Multicall3",
    "0x12b6640048deb2e8ffda4bc10bb2a640b70eca6d": "RlsGasForwarder",
    "0x1edb224cf8637f92efadaf47ef9e70c044d75584": "Enygma vault 0 (USDr)",
    "0x97b5d78dbe06d8c8c843f87b5aa2d8587b890795": "Enygma vault 1 (RLS)",
    "0x9c5ad5e5ea5b5910e7fd1e1cc7b70ce0e4bf06c2": "Enygma shared vault 2",
}


def log(s=""):
    LOG.append(s)
    print(s, flush=True)


def rpc(node_or_url, method, params=None, token=None, raw=False):
    url = NET["nodes"][node_or_url]["rpc"] if node_or_url in NET["nodes"] else node_or_url
    hdr = {"Content-Type": "application/json", "User-Agent": "rayls-verify/auditor-access"}
    if token:
        hdr["Authorization"] = "Bearer " + token
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or []}).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=hdr), timeout=30) as r:
            res = {"http": r.status, **json.load(r)}
    except urllib.error.HTTPError as e:
        res = {"http": e.code, "body": e.read().decode(errors="replace")[:300]}
    return res if raw else res.get("result")


def login(user, password):
    req = urllib.request.Request(NET["nodes"]["company-ledger"]["rpc"] + "/login", data=json.dumps({"username": user, "password": password}).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return {"http": r.status, "token": json.load(r)["token"]}
    except urllib.error.HTTPError as e:
        return {"http": e.code, "token": None}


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
          "chainId": w3.eth.chain_id, "gas": 300_000, **tx}
    h = w3.eth.send_raw_transaction(acct.sign_transaction(tx).raw_transaction)
    rc = w3.eth.wait_for_transaction_receipt(h, timeout=120)
    assert rc.status == 1, f"tx failed {h.hex()}"
    return "0x" + h.hex().removeprefix("0x"), rc.blockNumber


def issue(node, token=None):
    """The company deploys a deposit token and mints 10,000.00 to its treasury."""
    w3, tre = w3_for(node, token), NET["accounts"]["company_treasury"]
    c = w3.eth.contract(abi=ART["abi"], bytecode=ART["bytecode"])
    dep_h, _ = send(w3, tre["key"], {"data": c.constructor("Company A deposit token", "CDA").build_transaction({"gasPrice": 0, "from": tre["address"]})["data"], "gas": 2_000_000})
    addr = w3.eth.get_transaction_receipt(dep_h).contractAddress
    tok = w3.eth.contract(address=addr, abi=ART["abi"])
    send(w3, tre["key"], {"to": addr, "data": tok.functions.mint(tre["address"], MINT)._encode_transaction_data()})
    return addr


def pay(node, token_addr, to, amount, label, token=None):
    w3 = w3_for(node, token)
    tok = w3.eth.contract(address=token_addr, abi=ART["abi"])
    h, b = send(w3, NET["accounts"]["company_treasury"]["key"], {"to": token_addr, "data": tok.functions.transfer(NET["accounts"][to]["address"], amount)._encode_transaction_data()})
    log(f"  {label}: paid {amount / 100:,.2f} to {to} in tx {h} (block {b})")
    return {"token": token_addr, "to": to, "to_address": NET["accounts"][to]["address"], "amount": amount, "tx": h, "block": b}


def balance_slot(holder):
    slot = ART["storage_layout"]["storage_layout"]["balanceOf"]["slot"]  # Vyper 0.4 HashMap slot = keccak256(slot ++ key)
    return "0x" + keccak(slot.to_bytes(32, "big") + bytes.fromhex(holder[2:].rjust(64, "0"))).hex()


def observe(node, p, token=None):
    """What one node, or one login, can read about payment p using standard JSON-RPC."""
    tx = rpc(node, "eth_getTransactionByHash", [p["tx"]], token)
    rc = rpc(node, "eth_getTransactionReceipt", [p["tx"]], token)
    code = rpc(node, "eth_getCode", [p["token"], "latest"], token)
    o = {"found": tx is not None, "token_code_bytes": (len(code) - 2) // 2 if code else 0}
    if tx:
        inp = tx["input"]
        o.update({"sender": to_checksum_address(tx["from"]), "recipient": to_checksum_address("0x" + inp[34:74]), "amount": int(inp[74:138], 16)})
    if rc:
        lg = [l for l in rc["logs"] if l["topics"][0] == TRANSFER_TOPIC][0]
        o.update({"event_to": to_checksum_address("0x" + lg["topics"][2][-40:]), "event_amount": int(lg["data"], 16), "block_hash": rc["blockHash"]})
    if o["token_code_bytes"]:
        bal = rpc(node, "eth_call", [{"to": p["token"], "data": "0x70a08231" + p["to_address"][2:].lower().rjust(64, "0")}, "latest"], token)
        raw = rpc(node, "eth_getStorageAt", [p["token"], balance_slot(p["to_address"]), "latest"], token)
        o.update({"recipient_balance_call": int(bal, 16) if bal else None, "recipient_balance_raw_storage": int(raw, 16) if raw else None})
    o["reads_payment"] = bool(o["found"] and o.get("amount") == p["amount"] and o.get("recipient") == p["to_address"])
    return o


def short(a):
    return a[:6] + "…" + a[-4:]


def t0_enygma():
    log("T0 Enygma Public testnet pilot: what anyone reads of one fixed shielded payment (no account, no login)")
    try:
        get = lambda path: json.load(urllib.request.urlopen(urllib.request.Request(EXPLORER + path, headers={"User-Agent": "rayls-verify/auditor-access"}), timeout=40))
        t, logs, tr = get(f"transactions/{ENYGMA_TX}"), get(f"transactions/{ENYGMA_TX}/logs").get("items", []), get(f"transactions/{ENYGMA_TX}/token-transfers").get("items", [])
        seen = {t["from"]["hash"].lower(): "sender", (t.get("to") or {}).get("hash", "").lower(): "target"}
        events = {}
        for l in logs:
            seen.setdefault(l["address"]["hash"].lower(), "emitted events")
            d = l.get("decoded") or {}
            for prm in d.get("parameters") or []:
                if prm["type"] == "address":
                    seen.setdefault(prm["value"].lower(), "event field")
            name = (d.get("method_call") or "undecoded").split("(")[0]
            events[name] = events.get(name, 0) + 1
        addrs = [{"address": short(to_checksum_address(a)), "role": r, "label": ENYGMA_KNOWN.get(a, "unlabelled")} for a, r in seen.items() if a]
        r = {"tx": ENYGMA_TX, "explorer": f"https://testnet-explorer.rayls.com/tx/{ENYGMA_TX}", "time_utc": t["timestamp"], "block": t["block_number"] if "block_number" in t else t.get("block"),
             "addresses": addrs, "unlabelled_addresses": sum(1 for a in addrs if a["label"] == "unlabelled"), "events": events,
             "token_transfers": len(tr), "credentials_used": "none"}
        r["reads_payment"] = False if (r["unlabelled_addresses"] == 0 and r["token_transfers"] == 0) else None
        log(f"  tx {short(ENYGMA_TX)} ({r['time_utc']}): {len(addrs)} addresses, all labelled as Enygma or Rayls contracts={r['unlabelled_addresses'] == 0}; "
            f"events {events}; token transfers {len(tr)}")
        return r
    except Exception as e:
        log(f"  could not read the Enygma testnet tx: {e}")
        return {"error": str(e)}


def t6_canton(path):
    """Parse the Canton run log written by canton/audit.canton."""
    if not path or not os.path.exists(path):
        return {"error": "no canton log"}
    txt = open(path, errors="replace").read()
    res, contracts = {}, {}
    for line in txt.splitlines():
        if line.startswith("RESULT\t"):
            _, k, v = line.split("\t", 2)
            if k.endswith(".contract"):
                contracts.setdefault(k[:-len(".contract")], []).append(dict(zip(["template", "owner", "amount", "currency", "contract_id_prefix"], v.split("|"))))
            else:
                res[k] = v
    codes = {}
    for m in re.finditer(r"ATTEMPT-BEGIN\t(\S+)\n(.*?)ATTEMPT-END\t\1", txt, re.S):
        c = re.findall(r"code = '([A-Z_]+)'", m.group(2))
        cause = re.findall(r'cause = "([^"]{0,160})', m.group(2))
        codes[m.group(1)] = {"result": res.get("attempt." + m.group(1)), "error_code": c[0] if c else None,
                             "cause": re.sub(r"::[0-9a-f]{8,}", "::…", cause[0]) if cause else None}
    view = lambda k: [f"{c['owner']} {float(c['amount']):,.2f} {c['currency']}" for c in contracts.get(k, [])]
    vf = os.path.join(os.path.dirname(path), "canton-version.txt")
    r = {"canton_version": open(vf).read().strip() if os.path.exists(vf) else None, "views": {k: view(k) for k in contracts}, "counts": {k[:-6]: int(v) for k, v in res.items() if k.endswith(".count")},
         "attempts": codes, "completed": res.get("done") == "ok"}
    r["auditor_reads_p1"] = any(s.startswith("Supplier1 1,250.00") for s in r["views"].get("auditor_node.all", []))
    r["auditor_reads_p2"] = any(s.startswith("Supplier2") for s in r["views"].get("auditor_node.all", []))
    r["competitor_contracts"] = r["counts"].get("competitor_node.all")
    log("T6 Canton (4 participant nodes): " + json.dumps({k: r["views"].get(k, []) for k in ("company_node.CompanyA", "auditor_node.all", "competitor_node.all")}))
    for k, v in codes.items():
        log(f"  {k}: {v['result']} {v['error_code']}")
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start-late", required=True)
    ap.add_argument("--revoke-login", required=True, help="shell command: restart the company's node with auth-revoked.toml")
    ap.add_argument("--canton-log", default="")
    a = ap.parse_args()
    shared = ["company", "competitor", "auditor", "operator"]
    OUT["env"] = {"python": platform.python_version(), "machine": platform.machine(), "system": platform.platform(),
                  "github_run_url": (f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']}" if os.environ.get("GITHUB_RUN_ID") else None),
                  "triggered_by": os.environ.get("GITHUB_TRIGGERING_ACTOR"),
                  "commit": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=HERE).stdout.strip(),
                  "contract": {k: ART[k] for k in ("compiler", "evm_version", "source_sha256")}, "auditor_methods": NET.get("auditor_methods"),
                  "canton_tarball_sha256": os.environ.get("CANTON_SHA256")}
    log(f"Auditor-access experiment, {STAMP}")
    OUT["tests"]["T6_canton"] = t6_canton(a.canton_log)

    t = wait(lambda: all(int(rpc(n, "net_peerCount"), 16) == 3 for n in shared) and int(rpc("company", "eth_blockNumber"), 16) >= 3, "consortium chain")
    log(f"consortium chain up: 4 validators, 3 peers each ({t}s)")
    co = login("company", NET["logins"]["company"]["password"])
    TOK["company"] = co["token"]
    wait(lambda: int(rpc("company-ledger", "eth_blockNumber", token=TOK["company"]), 16) >= 3, "company ledger")
    OUT["env"]["client_version"] = rpc("company", "web3_clientVersion")
    log(f"company ledger up; client {OUT['env']['client_version']}")

    OUT["tests"]["T0_enygma_public"] = t0_enygma()

    # T1 shared consortium chain
    log("T1 shared consortium chain: the company pays two suppliers; the competitor's and the auditor's nodes look")
    tk = issue("company")
    s1 = pay("company", tk, "supplier1", P1, "consortium chain 7001")
    s2 = pay("company", tk, "supplier2", P2, "consortium chain 7001")
    wait(lambda: all(rpc(n, "eth_getTransactionReceipt", [s2["tx"]]) for n in shared), "payments on all nodes", 60)
    t1 = {"payments": [s1, s2], "views": {n: {"p1": observe(n, s1), "p2": observe(n, s2)} for n in ("competitor", "auditor", "operator")}}
    for n, v in t1["views"].items():
        log(f"  {n:10s} reads payment 1 (1,250.00)={v['p1']['reads_payment']} payment 2 (800.00)={v['p2']['reads_payment']} "
            f"supplier 1 balance={v['p1'].get('recipient_balance_call')} raw storage={v['p1'].get('recipient_balance_raw_storage')}")
    OUT["tests"]["T1_shared"] = t1

    # T2 company's own ledger, logins with roles
    log("T2 the company's own ledger: the same two payments; the auditor has a read-only login, the competitor none")
    tl = issue("company-ledger", TOK["company"])
    l1 = pay("company-ledger", tl, "supplier1", P1, "company ledger 7101", TOK["company"])
    l2 = pay("company-ledger", tl, "supplier2", P2, "company ledger 7101", TOK["company"])
    au = login("auditor", NET["logins"]["auditor"]["password"])
    TOK["auditor"] = au["token"]
    guess = login("auditor", "auditor")
    no_login = rpc("company-ledger", "eth_getTransactionByHash", [l1["tx"]], raw=True)
    auditor_view = {"p1": observe("company-ledger", l1, TOK["auditor"]), "p2": observe("company-ledger", l2, TOK["auditor"])}
    logs_all = rpc("company-ledger", "eth_getLogs", [{"fromBlock": "0x0", "toBlock": "latest", "address": tl, "topics": [TRANSFER_TOPIC]}], TOK["auditor"]) or []
    # write attempts with the auditor's login
    stranger = Account.create()
    signed = Account.sign_transaction({"to": NET["accounts"]["supplier1"]["address"], "value": 0, "gas": 21000, "gasPrice": 0, "nonce": 0, "chainId": 7101}, stranger.key).raw_transaction.hex()
    attempts = {}
    for m, params in (("eth_sendRawTransaction", ["0x" + signed.removeprefix("0x")]),
                      ("admin_addPeer", [NET["nodes"]["competitor-node"]["enode"]]),
                      ("perm_addNodesToAllowlist", [[NET["nodes"]["competitor-node"]["enode"]]]),
                      ("admin_peers", [])):
        r = rpc("company-ledger", m, params, TOK["auditor"], raw=True)
        attempts[m] = {"http": r.get("http"), "accepted": "result" in r, "error": r.get("error") or r.get("body")}
    t2 = {"payments": [l1, l2], "auditor_login_http": au["http"], "guessed_password_login_http": guess["http"],
          "no_login_read": {"http": no_login.get("http"), "body": no_login.get("body")}, "auditor_view": auditor_view,
          "auditor_getLogs_transfers": len(logs_all), "auditor_write_attempts": attempts}
    log(f"  no login: HTTP {no_login.get('http')}; login with a guessed password: HTTP {guess['http']}; auditor login: HTTP {au['http']}")
    log(f"  auditor reads payment 1={auditor_view['p1']['reads_payment']} payment 2={auditor_view['p2']['reads_payment']}; "
        f"eth_getLogs returns {len(logs_all)} transfers (mint + both payments)")
    for m, v in attempts.items():
        log(f"  auditor calls {m}: HTTP {v['http']} accepted={v['accepted']} error={v['error']}")
    OUT["tests"]["T2_login"] = t2

    # T3 two late nodes join the company's ledger
    log("T3 two nodes join the company's ledger after the payments; only the auditor's is on the allowlist")
    subprocess.run(a.start_late, shell=True, cwd=HERE, check=True)
    wait(lambda: rpc("auditor-node", "net_peerCount") is not None and rpc("competitor-node", "net_peerCount") is not None, "late nodes' RPC", 120)
    t_sync = wait(lambda: int(rpc("auditor-node", "eth_blockNumber"), 16) >= l2["block"], "auditor node to reach the payments", 120)
    time.sleep(30)  # both late nodes have had at least 30 s more to connect
    allow = rpc("company-ledger", "perm_getNodesAllowlist", token=TOK["company"]) or []
    head = int(rpc("company-ledger", "eth_blockNumber", token=TOK["company"]), 16)
    t3 = {"allowlist_size": len(allow), "ledger_block": head, "auditor_node_reached_payments_s": t_sync, "extra_wait_s": 30,
          "company_peers": int(rpc("company-ledger", "net_peerCount", token=TOK["company"]), 16)}
    for n in ("auditor-node", "competitor-node"):
        t3[n] = {"on_allowlist": NET["nodes"][n]["enode"] in allow, "peers": int(rpc(n, "net_peerCount"), 16), "block": int(rpc(n, "eth_blockNumber"), 16),
                 "p1": observe(n, l1), "p2": observe(n, l2)}
    log(f"  company node peers={t3['company_peers']}")
    for n in ("auditor-node", "competitor-node"):
        log(f"  {n:15s} on allowlist={t3[n]['on_allowlist']} peers={t3[n]['peers']} block={t3[n]['block']} (ledger at {head}) "
            f"reads payment 1={t3[n]['p1']['reads_payment']} payment 2={t3[n]['p2']['reads_payment']}")
    OUT["tests"]["T3_node"] = t3

    # T4 the company removes the auditor's node and pays again
    log("T4 the company removes the auditor's node from its allowlist, then pays 300.00")
    peers_before = int(rpc("company-ledger", "net_peerCount", token=TOK["company"]), 16)
    removed = rpc("company-ledger", "perm_removeNodesFromAllowlist", [[NET["nodes"]["auditor-node"]["enode"]]], TOK["company"], raw=True)
    time.sleep(15)
    peers_after = int(rpc("company-ledger", "net_peerCount", token=TOK["company"]), 16)
    l3 = pay("company-ledger", tl, "supplier1", P3, "company ledger 7101", TOK["company"])
    time.sleep(20)
    head2 = int(rpc("company-ledger", "eth_blockNumber", token=TOK["company"]), 16)
    t4 = {"remove_result": removed.get("result", removed.get("error")), "company_peers_before": peers_before, "company_peers_15s_after": peers_after, "ledger_block": head2,
          "auditor_node_block": int(rpc("auditor-node", "eth_blockNumber"), 16), "auditor_node_peers": int(rpc("auditor-node", "net_peerCount"), 16),
          "auditor_node_p3": observe("auditor-node", l3), "auditor_node_p1_still": observe("auditor-node", l1), "auditor_node_p2_still": observe("auditor-node", l2), "payment3": l3}
    log(f"  company peers before={peers_before}; remove returned {t4['remove_result']}; company peers 15 s later={peers_after}; auditor node block={t4['auditor_node_block']} (ledger at {head2})")
    log(f"  auditor node reads payment 3={t4['auditor_node_p3']['reads_payment']}; still reads payment 1={t4['auditor_node_p1_still']['reads_payment']} payment 2={t4['auditor_node_p2_still']['reads_payment']}")
    OUT["tests"]["T4_unpeer"] = t4

    # T5 the company withdraws the auditor's login
    log("T5 the company restarts its node with the auditor's login removed")
    # a fresh auditor token just before the restart, well inside Besu's five-minute token lifetime,
    # so a refusal afterwards comes from the restart and not from the token expiring
    fresh = login("auditor", NET["logins"]["auditor"]["password"])
    fresh_ok = rpc("company-ledger", "eth_getTransactionByHash", [l1["tx"]], fresh["token"], raw=True)
    t_fresh = time.time()
    subprocess.run(a.revoke_login, shell=True, cwd=HERE, check=True)
    wait(lambda: login("company", NET["logins"]["company"]["password"])["http"] == 200, "company ledger after restart", 120)
    TOK["company2"] = login("company", NET["logins"]["company"]["password"])["token"]
    wait(lambda: int(rpc("company-ledger", "eth_blockNumber", token=TOK["company2"]), 16) > head2, "blocks after restart", 60)
    old = rpc("company-ledger", "eth_getTransactionByHash", [l1["tx"]], fresh["token"], raw=True)
    t5 = {"auditor_login_after_http": login("auditor", NET["logins"]["auditor"]["password"])["http"],
          "fresh_token_before_restart_http": fresh_ok.get("http"), "fresh_token_before_restart_answered": bool(fresh_ok.get("result")),
          "fresh_token_age_at_check_s": round(time.time() - t_fresh, 1),
          "old_auditor_token_http": old.get("http"), "old_auditor_token_result": "result" in old,
          "company_still_reads_p1": observe("company-ledger", l1, TOK["company2"])["reads_payment"]}
    log(f"  auditor token taken just before the restart: HTTP {t5['fresh_token_before_restart_http']} answered={t5['fresh_token_before_restart_answered']}; "
        f"same token after the restart ({t5['fresh_token_age_at_check_s']} s old): HTTP {t5['old_auditor_token_http']} answered={t5['old_auditor_token_result']}")
    log(f"  auditor login after restart: HTTP {t5['auditor_login_after_http']}; company still reads payment 1={t5['company_still_reads_p1']}")
    OUT["tests"]["T5_revoke_login"] = t5

    # result table: per setup, who reads the in-scope payment (P1) and the out-of-scope payment (P2), and what the auditor can do
    c = OUT["tests"]["T6_canton"]
    OUT["visibility_matrix"] = {
        "One shared consortium chain": {"competitor_reads_p1": t1["views"]["competitor"]["p1"]["reads_payment"], "auditor_reads_p1": t1["views"]["auditor"]["p1"]["reads_payment"],
                                        "auditor_reads_p2": t1["views"]["auditor"]["p2"]["reads_payment"]},
        "Own ledger, auditor login (read methods)": {"competitor_reads_p1": no_login.get("http") == 200 and bool(no_login.get("result")),
                                                     "auditor_reads_p1": auditor_view["p1"]["reads_payment"], "auditor_reads_p2": auditor_view["p2"]["reads_payment"],
                                                     "auditor_can_send": attempts["eth_sendRawTransaction"]["accepted"],
                                                     "refused_after_withdrawal": t5["auditor_login_after_http"] == 401 and not t5["old_auditor_token_result"]},
        "Own ledger, auditor node": {"competitor_reads_p1": t3["competitor-node"]["p1"]["reads_payment"], "auditor_reads_p1": t3["auditor-node"]["p1"]["reads_payment"],
                                     "auditor_reads_p2": t3["auditor-node"]["p2"]["reads_payment"],
                                     "keeps_copy_after_removal": t4["auditor_node_p1_still"]["reads_payment"], "gets_new_payment_after_removal": t4["auditor_node_p3"]["reads_payment"]},
        "Canton, auditor as viewer of payment 1": {"competitor_reads_p1": (c.get("competitor_contracts") or 0) > 0, "auditor_reads_p1": c.get("auditor_reads_p1"),
                                                   "auditor_reads_p2": c.get("auditor_reads_p2"),
                                                   "auditor_can_change": any(v.get("result") == "accepted" for k, v in c.get("attempts", {}).items() if k.startswith("auditor"))},
        "Enygma Public testnet pilot, anyone": {"public_reads_parties_or_amount": OUT["tests"]["T0_enygma_public"].get("reads_payment")},
    }
    log("\nresult table")
    for k, v in OUT["visibility_matrix"].items():
        log(f"  {k:42s} " + " ".join(f"{f}={'Y' if s else ('n' if s is False else '?')}" for f, s in v.items()))

    os.makedirs(os.path.join(HERE, "data"), exist_ok=True)
    os.makedirs(os.path.join(HERE, "runs"), exist_ok=True)
    json.dump(OUT, open(os.path.join(HERE, "data", f"run-{STAMP}.json"), "w"), indent=1, default=str)
    open(os.path.join(HERE, "runs", f"{STAMP}.log"), "w").write("\n".join(LOG) + "\n")


if __name__ == "__main__":
    main()
