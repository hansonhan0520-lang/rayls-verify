#!/usr/bin/env bash
# Run the whole experiment once: Rayls' Enygma DvP code, Canton, then a shared Besu ledger.
#   CANTON_HOME=/path/to/canton ./run.sh      (needs Docker, Java 21, Go, Node 22, git-lfs, Python with web3 and vyper)
# Writes data/run-<time>.json and runs/<time>.log. Everything runs on this machine with throwaway keys.
set -euo pipefail
cd "$(dirname "$0")"
: "${CANTON_HOME:?set CANTON_HOME}"
export BESU_IMAGE="hyperledger/besu:${BESU_VERSION:-26.12.1}"
export ENYGMA_REF=${ENYGMA_REF:-a2f3930b574609e384463b1510ef6755fcc4de03}
mkdir -p work data runs

echo "== Enygma DvP code"; enygma/run_enygma.sh work/enygma.json 2>&1 | tee work/enygma.log | grep -vE '^\s+"|^\s*[{}\]]'

echo "== Canton"
"$CANTON_HOME/bin/canton" --version 2>/dev/null | grep -v JAVA_ | head -1 > work/canton-version.txt || true
"$CANTON_HOME/bin/canton" run canton/trade.canton -c canton/topology.conf --no-tty -Ddar=daml/balance-privacy-1.0.0.dar > work/canton.log 2>&1 \
  || { tail -30 work/canton.log; exit 1; }

echo "== Besu"
docker pull -q "$BESU_IMAGE"
NODE_WORKDIR=/work BESU="docker run --rm -u $(id -u):$(id -g) -v $PWD/work/besu:/work -w /work $BESU_IMAGE" python3 gen_network.py
docker compose up -d
trap 'rc=$?; [ $rc = 0 ] || docker compose logs --no-color --tail 25 | cut -c1-300 || true; docker compose down -t 5 >/dev/null 2>&1 || true' EXIT
python3 - <<'PY'
import time
from web3 import Web3
w = [Web3(Web3.HTTPProvider(f"http://127.0.0.1:{p}")) for p in (8541, 8542, 8543, 8544)]
for _ in range(90):
    try:
        if all(x.net.peer_count == 3 for x in w) and min(x.eth.block_number for x in w) >= 2:
            print("4 Besu nodes connected, block", w[1].eth.block_number); break
    except Exception: pass
    time.sleep(1)
else: raise SystemExit("the Besu network did not start")
PY
python3 experiment.py
STAMP=$(ls data/run-*.json | tail -1 | sed 's#data/run-##; s#.json##')
mkdir -p "runs/$STAMP-nodes"
grep -v -E '^Picked up (JAVA_TOOL_OPTIONS|_JAVA_OPTIONS)' work/canton.log | sed 's/\x1b\[[0-9;]*m//g' > "runs/$STAMP-nodes/canton.log"
sed 's/\x1b\[[0-9;]*m//g' work/enygma.log > "runs/$STAMP-nodes/enygma.log"
