#!/usr/bin/env bash
# Run the whole Canton-vs-Ethereum experiment once.
#   CANTON_HOME=/path/to/canton GETH=/path/to/geth ./run.sh
# Canton needs Java 21. Writes data/run-<time>.json and runs/<time>.log. The only outside reads are public RPC
# calls to Ethereum mainnet and the Rayls Public Chain mainnet (T3); no keys, no accounts.
set -euo pipefail
cd "$(dirname "$0")"
: "${CANTON_HOME:?set CANTON_HOME}" "${GETH:?set GETH}"
rm -rf work && mkdir -p work

# 1. Canton: five participant nodes and one DvP trade (about two minutes)
"$CANTON_HOME/bin/canton" --version 2>/dev/null | grep -v JAVA_ | head -1 > work/canton-version.txt || true
"$CANTON_HOME/bin/canton" run canton/dvp.canton -c canton/topology.conf --no-tty -Ddar="$CANTON_HOME/dars/CantonExamples.dar" \
  > work/canton.log 2>&1 || echo "canton run failed, see work/canton.log"

# 2. Ethereum: a geth dev chain on this machine
"$GETH" --dev --dev.period 2 --datadir work/geth --http --http.addr 127.0.0.1 --http.port 8645 --http.api eth,net,web3 \
  --verbosity 2 > work/geth.log 2>&1 &
GETH_PID=$!
trap 'kill $GETH_PID 2>/dev/null || true' EXIT
for i in $(seq 1 30); do curl -s -o /dev/null -X POST -H 'Content-Type: application/json' \
  --data '{"jsonrpc":"2.0","id":1,"method":"eth_blockNumber","params":[]}' http://127.0.0.1:8645 && break; sleep 1; done

# 3. the experiment, then keep the evidence next to the data
python3 experiment.py --canton-log work/canton.log --geth-rpc http://127.0.0.1:8645
STAMP=$(ls data/run-*.json | tail -1 | sed 's#data/run-##; s#.json##')
mkdir -p "runs/$STAMP-nodes"
sed 's/\x1b\[[0-9;]*m//g' work/canton.log | grep -v -E '^Picked up (JAVA_TOOL_OPTIONS|_JAVA_OPTIONS)' > "runs/$STAMP-nodes/canton.log" || true
tail -n 200 work/geth.log > "runs/$STAMP-nodes/geth.log" || true
