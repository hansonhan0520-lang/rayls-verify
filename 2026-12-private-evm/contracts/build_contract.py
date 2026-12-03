"""Compile DepositToken.vy with Vyper (pip package, pure Python) and write DepositToken.json.
Run: pip install vyper==0.4.3 && python3 contracts/build_contract.py"""
import hashlib, json, os, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(HERE, "DepositToken.vy")
out = subprocess.run(["vyper", "--evm-version", "shanghai", "-f", "abi,bytecode,layout", src], capture_output=True, text=True, check=True).stdout.strip().split("\n")
abi, bytecode, layout = json.loads(out[0]), out[1], json.loads(out[2])
ver = subprocess.run(["vyper", "--version"], capture_output=True, text=True).stdout.strip()
art = {"compiler": "vyper " + ver, "evm_version": "shanghai", "source_sha256": hashlib.sha256(open(src, "rb").read()).hexdigest(),
       "abi": abi, "bytecode": bytecode, "storage_layout": layout}
json.dump(art, open(os.path.join(HERE, "DepositToken.json"), "w"), indent=1)
print(art["compiler"], "bytecode bytes", (len(bytecode) - 2) // 2, "balanceOf slot", layout)
