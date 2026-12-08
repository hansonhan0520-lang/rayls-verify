#!/usr/bin/env python3
"""Generate a fresh Besu test network in ./work for the auditor-access experiment.

Two Hyperledger Besu QBFT chains, all keys, accounts and passwords new on every run:
  shared  (chain 7001)  four validators run by the company, a competitor, the auditor and an operator,
                        with node and account allowlists (the setup measured in 2026-12-private-evm).
  ledger  (chain 7101)  one validator run by the company alone. Its RPC needs a login, with one role per user:
                          company  every method
                          auditor  read methods only (see AUDITOR_METHODS)
                        Node allowlist = the company's node + the auditor's node.
plus two nodes that join the company's ledger after the payments, configured identically except for one thing:
  auditor-node     is on the company's node allowlist (positive control)
  competitor-node  is not

Usage: BESU="<command that runs besu>" python3 gen_network.py
  native: BESU="/path/to/besu/bin/besu"
  docker: NODE_WORKDIR=/work BESU="docker run --rm -v $PWD/work:/work -w /work hyperledger/besu:26.11.3"
Everything here is throwaway test material for a local network. No key is used anywhere else.
"""
import json, os, secrets, shlex, shutil, subprocess
from eth_account import Account
from eth_keys import keys as ekeys

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "work")
BESU = shlex.split(os.environ.get("BESU", "besu"))
P = os.environ.get("NODE_WORKDIR", WORK).rstrip("/")  # how the nodes see ./work (docker: /work)
GENESIS_BASE = {"nonce": "0x0", "timestamp": "0x0", "gasLimit": "0x1fffffffffffff", "difficulty": "0x1",
                "mixHash": "0x63746963616c2062797a616e74696e65206661756c7420746f6c6572616e6365",
                "coinbase": "0x0000000000000000000000000000000000000000", "alloc": {}}
CHAINS = {"shared": (7001, 4), "ledger": (7101, 1)}
NODES = {  # name: (chain, p2p port, rpc port)
    "company": ("shared", 30301, 8541), "competitor": ("shared", 30302, 8542),
    "auditor": ("shared", 30303, 8543), "operator": ("shared", 30304, 8544),
    "company-ledger": ("ledger", 30311, 8551),
    "auditor-node": ("ledger", 30321, 8561), "competitor-node": ("ledger", 30322, 8562)}
LATE = ["auditor-node", "competitor-node"]
ACCOUNTS = ["company_treasury", "supplier1", "supplier2", "competitor_treasury"]
# what the auditor's login may call on the company's ledger: reading only (Besu permission syntax <namespace>:<method>)
AUDITOR_METHODS = ["eth:blockNumber", "eth:chainId", "eth:getBlockByNumber", "eth:getBlockByHash", "eth:getTransactionByHash",
                   "eth:getTransactionReceipt", "eth:getLogs", "eth:call", "eth:getCode", "eth:getStorageAt", "eth:getBalance",
                   "net:version"]


def besu(*args):
    r = subprocess.run(BESU + list(args), cwd=WORK, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"besu {' '.join(args)} failed:\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}")
    return r.stdout


def toml_val(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, list):
        return "[" + ",".join(json.dumps(x) for x in v) + "]"
    return json.dumps(v)


def write_toml(path, d):
    open(os.path.join(WORK, path), "w").write("".join(f"{k}={toml_val(v)}\n" for k, v in d.items()))


def pw_hash(pw):
    return [l for l in besu("password", "hash", f"--password={pw}").splitlines() if l.startswith("$2")][-1].strip()


def main():
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(WORK)
    accts = {n: Account.create() for n in ACCOUNTS}
    alloc = {a.address[2:].lower(): {"balance": "0xd3c21bcecceda1000000"} for a in accts.values()}

    # 1. QBFT genesis + validator keys for each chain, made by Besu itself
    keys = {}
    for chain, (cid, n) in CHAINS.items():
        cfg = {"genesis": {"config": {"chainId": cid, "berlinBlock": 0, "londonBlock": 0, "shanghaiTime": 0, "zeroBaseFee": True,
                                      "qbft": {"blockperiodseconds": 2, "epochlength": 30000, "requesttimeoutseconds": 4}},
                           **GENESIS_BASE},
               "blockchain": {"nodes": {"generate": True, "count": n}}}
        json.dump(cfg, open(os.path.join(WORK, f"{chain}-qbft.json"), "w"))
        besu("operator", "generate-blockchain-config", f"--config-file={chain}-qbft.json", f"--to={chain}", "--private-key-file-name=key")
        g = json.load(open(os.path.join(WORK, chain, "genesis.json")))
        g["alloc"] = alloc
        json.dump(g, open(os.path.join(WORK, chain, "genesis.json"), "w"), indent=1)
        keys[chain] = sorted(os.listdir(os.path.join(WORK, chain, "keys")))

    # 2. keys for the two late nodes (made here, so neither is a validator)
    late_pub = {}
    for late in LATE:
        os.makedirs(os.path.join(WORK, late))
        pk = secrets.token_bytes(32)
        open(os.path.join(WORK, late, "key"), "w").write("0x" + pk.hex())
        late_pub[late] = ekeys.PrivateKey(pk).public_key.to_hex()[2:]

    # 3. node table
    nodes, idx = {}, {"shared": 0, "ledger": 0}
    for name, (chain, p2p, rpc) in NODES.items():
        if name in LATE:
            keyfile, pub = f"{name}/key", late_pub[name]
        else:
            kd = keys[chain][idx[chain]]; idx[chain] += 1
            keyfile = f"{chain}/keys/{kd}/key"
            pub = open(os.path.join(WORK, chain, "keys", kd, "key.pub")).read().strip()[2:]
        nodes[name] = {"chain": chain, "chain_id": CHAINS[chain][0], "p2p": p2p, "rpc": f"http://127.0.0.1:{rpc}",
                       "key_file": keyfile, "enode": f"enode://{pub}@127.0.0.1:{p2p}"}

    shared_enodes = [nodes[n]["enode"] for n in ("company", "competitor", "auditor", "operator")]
    allowed = [accts[n].address for n in ("company_treasury", "supplier1", "supplier2", "competitor_treasury")]
    write_toml("shared/permissions_config.toml", {"accounts-allowlist": allowed, "nodes-allowlist": shared_enodes})
    # the only difference between the two late nodes: the auditor's node is on the company's node allowlist
    write_toml("ledger/permissions_config.toml", {"nodes-allowlist": [nodes["company-ledger"]["enode"], nodes["auditor-node"]["enode"]]})

    json.dump([nodes["company-ledger"]["enode"]], open(os.path.join(WORK, "ledger", "static-nodes.json"), "w"))

    # 4. logins for the company's ledger RPC (Besu username/password -> JWT, permissions per user)
    logins = {"company": secrets.token_urlsafe(18), "auditor": secrets.token_urlsafe(18)}
    users = {"company": ["*:*"], "auditor": AUDITOR_METHODS}
    auth = "".join(f'[Users.{u}]\npassword = "{pw_hash(logins[u])}"\npermissions = {toml_val(users[u])}\n\n' for u in users)
    open(os.path.join(WORK, "ledger", "auth.toml"), "w").write(auth)
    # the same file with the auditor removed, used to show that a login can be withdrawn (experiment.py, T5)
    open(os.path.join(WORK, "ledger", "auth-revoked.toml"), "w").write(auth.split("[Users.auditor]")[0])

    # 5. one Besu config file per node
    for name, n in nodes.items():
        c = {"data-path": f"{P}/data/{name}", "genesis-file": f"{P}/{n['chain']}/genesis.json", "node-private-key-file": f"{P}/{n['key_file']}",
             "p2p-host": "127.0.0.1", "p2p-port": n["p2p"], "nat-method": "NONE", "sync-mode": "FULL",
             "rpc-http-enabled": True, "rpc-http-host": "127.0.0.1", "rpc-http-port": int(n["rpc"].rsplit(":", 1)[1]),
             "rpc-http-api": ["ETH", "NET", "WEB3", "ADMIN", "QBFT", "TXPOOL"], "host-allowlist": ["*"],
             "min-gas-price": 0, "metrics-enabled": False, "logging": "INFO"}
        if n["chain"] == "shared":
            c["bootnodes"] = [e for e in shared_enodes if e != n["enode"]]
            c["rpc-http-api"] += ["PERM"]
            c.update({"permissions-nodes-config-file-enabled": True, "permissions-nodes-config-file": f"{P}/shared/permissions_config.toml",
                      "permissions-accounts-config-file-enabled": True, "permissions-accounts-config-file": f"{P}/shared/permissions_config.toml"})
        elif name == "company-ledger":
            c["rpc-http-api"] += ["PERM"]
            c["discovery-enabled"] = False  # the company's node does not advertise itself; peers must be on its allowlist
            c.update({"permissions-nodes-config-file-enabled": True, "permissions-nodes-config-file": f"{P}/ledger/permissions_config.toml",
                      "rpc-http-authentication-enabled": True, "rpc-http-authentication-credentials-file": f"{P}/ledger/auth.toml"})
        else:  # late nodes: no permissioning of their own, so they differ only in allowlist membership
            c.update({"discovery-enabled": False, "static-nodes-file": f"{P}/ledger/static-nodes.json"})  # both keep dialling the company's node
        write_toml(f"{name}.toml", c)

    net = {"nodes": nodes, "accounts": {k: {"address": a.address, "key": a.key.hex()} for k, a in accts.items()},
           "logins": {u: {"username": u, "password": logins[u]} for u in logins}, "auditor_methods": AUDITOR_METHODS}
    json.dump(net, open(os.path.join(WORK, "network.json"), "w"), indent=1)
    print("network written:", ", ".join(f"{k}->{v['chain']}" for k, v in nodes.items()))


if __name__ == "__main__":
    main()
