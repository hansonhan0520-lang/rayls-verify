#!/usr/bin/env python3
"""Generate a throwaway shared Besu ledger in ./work: one QBFT chain with four validators (bank-a, bank-b, cash issuer,
registrar) and a node allowlist that lists exactly these four. New keys on every run; nothing here is used anywhere else.
  BESU="docker run --rm -u $(id -u):$(id -g) -v $PWD/work:/work -w /work hyperledger/besu:<version>" NODE_WORKDIR=/work python3 gen_network.py"""
import json, os, shlex, shutil, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "work", "besu")
BESU = shlex.split(os.environ.get("BESU", "besu"))
P = os.environ.get("NODE_WORKDIR", WORK).rstrip("/")
NODES = {"bank-a": (30301, 8541), "bank-b": (30302, 8542), "cash-issuer": (30303, 8543), "registrar": (30304, 8544)}


def main():
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(WORK)
    cfg = {"genesis": {"config": {"chainId": 7301, "berlinBlock": 0, "londonBlock": 0, "shanghaiTime": 0, "zeroBaseFee": True,
                                  "qbft": {"blockperiodseconds": 1, "epochlength": 30000, "requesttimeoutseconds": 4}},
                       "nonce": "0x0", "timestamp": "0x0", "gasLimit": "0x1fffffffffffff", "difficulty": "0x1",
                       "mixHash": "0x63746963616c2062797a616e74696e65206661756c7420746f6c6572616e6365",
                       "coinbase": "0x" + "0" * 40, "alloc": {}},
           "blockchain": {"nodes": {"generate": True, "count": len(NODES)}}}
    json.dump(cfg, open(os.path.join(WORK, "qbft.json"), "w"))
    r = subprocess.run(BESU + ["operator", "generate-blockchain-config", "--config-file=qbft.json", "--to=net", "--private-key-file-name=key"],
                       cwd=WORK, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stdout[-1500:] + r.stderr[-1500:])
    keys = sorted(os.listdir(os.path.join(WORK, "net", "keys")))
    enodes = {}
    for (name, (p2p, _)), k in zip(NODES.items(), keys):
        enodes[name] = f"enode://{open(os.path.join(WORK, 'net', 'keys', k, 'key.pub')).read().strip()[2:]}@127.0.0.1:{p2p}"
    open(os.path.join(WORK, "permissions.toml"), "w").write("nodes-allowlist=" + json.dumps(list(enodes.values())) + "\n")
    for (name, (p2p, rpc)), k in zip(NODES.items(), keys):
        c = {"data-path": f"{P}/data/{name}", "genesis-file": f"{P}/net/genesis.json", "node-private-key-file": f"{P}/net/keys/{k}/key",
             "p2p-host": "127.0.0.1", "p2p-port": p2p, "nat-method": "NONE", "sync-mode": "FULL", "rpc-http-enabled": True,
             "rpc-http-host": "127.0.0.1", "rpc-http-port": rpc, "rpc-http-api": ["ETH", "NET", "WEB3", "PERM"], "host-allowlist": ["*"],
             "min-gas-price": 0, "logging": "INFO", "bootnodes": [e for n, e in enodes.items() if n != name],
             "permissions-nodes-config-file-enabled": True, "permissions-nodes-config-file": f"{P}/permissions.toml"}
        lit = lambda v: str(v).lower() if isinstance(v, bool) else str(v) if isinstance(v, int) else json.dumps(v)
        open(os.path.join(WORK, f"{name}.toml"), "w").write("".join(f"{a}={lit(b)}\n" for a, b in c.items()))
    # Newer Besu images step down from root to their own user, so the throwaway work folder must be writable by any user.
    for d, _, files in list(os.walk(WORK)):
        os.chmod(d, 0o777)
        for f in files:
            os.chmod(os.path.join(d, f), 0o666)
    for name in NODES:
        os.makedirs(os.path.join(WORK, "data", name)); os.chmod(os.path.join(WORK, "data", name), 0o777)
    os.chmod(os.path.join(WORK, "data"), 0o777)
    print("Besu network written:", ", ".join(NODES))


if __name__ == "__main__":
    main()
