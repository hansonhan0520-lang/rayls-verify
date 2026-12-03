#!/usr/bin/env python3
"""Generate a fresh test network in ./work for the private-EVM visibility experiment.

Three separate Hyperledger Besu QBFT chains, all keys and accounts new on every run:
  shared   (chain 7001)  four validators: bank-a, bank-b, bank-c, operator. Node and account allowlists.
  ledger-a (chain 7101)  one validator run by bank A only. RPC needs a login (JWT). Node allowlist = itself.
  ledger-b (chain 7102)  one validator run by bank B only.
plus two nodes that join the shared chain after the payment, configured identically except for one thing:
  observer  is on the members' node allowlist (positive control)
  outsider  is not

Usage: BESU="<command that runs besu>" python3 gen_network.py
  native: BESU="/path/to/besu/bin/besu"
  docker: BESU="docker run --rm -u root -v $PWD/work:/work -w /work hyperledger/besu:26.11.3"
Everything here is throwaway test material for a local network. No key is used anywhere else.
"""
import json, os, secrets, shlex, shutil, subprocess
from eth_account import Account
from eth_keys import keys as ekeys

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "work")
BESU = shlex.split(os.environ.get("BESU", "besu"))
P = os.environ.get("NODE_WORKDIR", WORK).rstrip("/")  # how the nodes see ./work (docker: /work); all node paths are absolute
GENESIS_BASE = {"nonce": "0x0", "timestamp": "0x0", "gasLimit": "0x1fffffffffffff", "difficulty": "0x1",
                "mixHash": "0x63746963616c2062797a616e74696e65206661756c7420746f6c6572616e6365",
                "coinbase": "0x0000000000000000000000000000000000000000", "alloc": {}}
CHAINS = {"shared": (7001, 4), "ledger-a": (7101, 1), "ledger-b": (7102, 1)}
NODES = {  # name: (chain, p2p port, rpc port)
    "bank-a": ("shared", 30301, 8541), "bank-b": ("shared", 30302, 8542), "bank-c": ("shared", 30303, 8543),
    "operator": ("shared", 30304, 8544), "outsider": ("shared", 30320, 8560), "observer": ("shared", 30321, 8561),
    "bank-a-ledger": ("ledger-a", 30311, 8551), "bank-b-ledger": ("ledger-b", 30312, 8552)}
LATE = ["outsider", "observer"]
ACCOUNTS = ["bankA_treasury", "bankA_client", "bankB_treasury", "bankC_treasury", "outsider_account"]
ALLOWED_ACCOUNTS = ["bankA_treasury", "bankA_client", "bankB_treasury", "bankC_treasury"]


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
    nodes, shared_i = {}, 0
    for name, (chain, p2p, rpc) in NODES.items():
        if name in LATE:
            keyfile, pub = f"{name}/key", late_pub[name]
        elif chain == "shared":
            kd = keys[chain][shared_i]; shared_i += 1
            keyfile = f"{chain}/keys/{kd}/key"
            pub = open(os.path.join(WORK, chain, "keys", kd, "key.pub")).read().strip()[2:]
        else:
            kd = keys[chain][0]
            keyfile = f"{chain}/keys/{kd}/key"
            pub = open(os.path.join(WORK, chain, "keys", kd, "key.pub")).read().strip()[2:]
        nodes[name] = {"chain": chain, "chain_id": CHAINS[chain][0], "p2p": p2p, "rpc": f"http://127.0.0.1:{rpc}",
                       "key_file": keyfile, "enode": f"enode://{pub}@127.0.0.1:{p2p}"}

    shared_enodes = [nodes[n]["enode"] for n in ("bank-a", "bank-b", "bank-c", "operator")]
    allowed = [accts[n].address for n in ALLOWED_ACCOUNTS]
    # the only difference between the two late nodes: the observer is on the members' node allowlist
    write_toml("shared/permissions_config.toml", {"accounts-allowlist": allowed, "nodes-allowlist": shared_enodes + [nodes["observer"]["enode"]]})
    write_toml("ledger-a/permissions_config.toml", {"nodes-allowlist": [nodes["bank-a-ledger"]["enode"]]})

    # 4. login for bank A's own ledger RPC (Besu username/password -> JWT)
    pw = secrets.token_urlsafe(18)
    h = [l for l in besu("password", "hash", f"--password={pw}").splitlines() if l.startswith("$2")][-1].strip()
    open(os.path.join(WORK, "ledger-a", "auth.toml"), "w").write(f'[Users.bankA]\npassword = "{h}"\npermissions = ["*:*"]\n')

    # 5. one Besu config file per node
    for name, n in nodes.items():
        c = {"data-path": f"{P}/data/{name}", "genesis-file": f"{P}/{n['chain']}/genesis.json", "node-private-key-file": f"{P}/{n['key_file']}",
             "p2p-host": "127.0.0.1", "p2p-port": n["p2p"], "nat-method": "NONE", "sync-mode": "FULL",
             "rpc-http-enabled": True, "rpc-http-host": "127.0.0.1", "rpc-http-port": int(n["rpc"].rsplit(":", 1)[1]),
             "rpc-http-api": ["ETH", "NET", "WEB3", "ADMIN", "QBFT", "TXPOOL"], "host-allowlist": ["*"],
             "min-gas-price": 0, "metrics-enabled": False, "logging": "INFO"}
        if n["chain"] == "shared":
            c["bootnodes"] = [e for e in shared_enodes if e != n["enode"]]
            if name not in LATE:  # late nodes run without permissioning of their own, so they differ only in allowlist membership
                c["rpc-http-api"] = c["rpc-http-api"] + ["PERM"]
                c.update({"permissions-nodes-config-file-enabled": True, "permissions-nodes-config-file": f"{P}/shared/permissions_config.toml",
                          "permissions-accounts-config-file-enabled": True, "permissions-accounts-config-file": f"{P}/shared/permissions_config.toml"})
        else:
            c["discovery-enabled"] = False
        if name == "bank-a-ledger":
            c.update({"permissions-nodes-config-file-enabled": True, "permissions-nodes-config-file": f"{P}/ledger-a/permissions_config.toml",
                      "rpc-http-authentication-enabled": True, "rpc-http-authentication-credentials-file": f"{P}/ledger-a/auth.toml"})
        write_toml(f"{name}.toml", c)

    net = {"nodes": nodes, "accounts": {k: {"address": a.address, "key": a.key.hex()} for k, a in accts.items()},
           "allowed_accounts": ALLOWED_ACCOUNTS, "ledger_a_login": {"username": "bankA", "password": pw}}
    json.dump(net, open(os.path.join(WORK, "network.json"), "w"), indent=1)
    print("network written:", ", ".join(f"{k}->{v['chain']}" for k, v in nodes.items()))


if __name__ == "__main__":
    main()
