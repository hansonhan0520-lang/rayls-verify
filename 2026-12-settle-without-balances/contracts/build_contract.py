"""Compile Token.vy and DvP.vy with Vyper and write Token.json / DvP.json (abi, bytecode, compiler, source hash).
The workflow rebuilds them and fails if the committed artifacts differ."""
import hashlib, json, os, subprocess, vyper
HERE = os.path.dirname(os.path.abspath(__file__))
for n in ("Token", "DvP"):
    path = os.path.join(HERE, f"{n}.vy")
    src = open(path).read()
    abi, bytecode = subprocess.run(["python3", "-m", "vyper", "-f", "abi,bytecode", "--evm-version", "shanghai", path], capture_output=True, text=True, check=True).stdout.strip().split("\n")
    art = {"contract": n, "compiler": f"vyper {vyper.__version__}, evm shanghai", "source_sha256": hashlib.sha256(src.encode()).hexdigest(),
           "abi": json.loads(abi), "bytecode": bytecode}
    json.dump(art, open(os.path.join(HERE, f"{n}.json"), "w"), indent=1)
    print(n, art["compiler"], art["source_sha256"][:12], len(bytecode) // 2 - 1, "bytes")
