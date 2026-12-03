#!/usr/bin/env bash
# Run the whole private-EVM visibility experiment once.
#   MODE=docker ./run.sh   (default; needs Docker, uses hyperledger/besu:$BESU_VERSION)
#   MODE=native BESU_HOME=/path/to/besu-26.11.3 ./run.sh   (needs Java 25)
# Writes data/run-<time>.json and runs/<time>.log. Read-only towards anything outside this machine,
# except one public read of the Rayls testnet RPC (the control case).
set -euo pipefail
cd "$(dirname "$0")"
MODE=${MODE:-docker}
BESU_VERSION=${BESU_VERSION:-26.11.3}
export BESU_IMAGE="hyperledger/besu:${BESU_VERSION}"
NODES="bank-a bank-b bank-c operator bank-a-ledger bank-b-ledger outsider observer"

if [ "$MODE" = docker ]; then
  docker pull -q "$BESU_IMAGE" >/dev/null
  NODE_WORKDIR=/work BESU="docker run --rm -u $(id -u):$(id -g) -v $PWD/work:/work -w /work $BESU_IMAGE" python3 gen_network.py
else
  BESU="$BESU_HOME/bin/besu" python3 gen_network.py
fi
mkdir -p work/logs work/data
[ "$MODE" = docker ] && chmod -R a+rwX work   # the image's entry script runs Besu as its own user

start() {
  if [ "$MODE" = docker ]; then
    docker compose up -d "$@"
  else
    for n in "$@"; do (cd work && { nohup "$BESU_HOME/bin/besu" --config-file="$n.toml" > "logs/$n.log" 2>&1 & echo $! > "logs/$n.pid"; }); done
  fi
}
stop() {
  if [ "$MODE" = docker ]; then
    docker compose ps -a || true
    docker compose logs --no-color --tail 15 2>&1 | cut -c1-400 || true
    for n in $NODES; do docker compose logs --no-color "$n" > "work/logs/$n.log" 2>&1 || true; done
    docker compose down -t 5 >/dev/null 2>&1 || true
    sudo chown -R "$(id -u):$(id -g)" work 2>/dev/null || true
  else
    for f in work/logs/*.pid; do kill "$(cat "$f")" 2>/dev/null || true; done
  fi
}
trap 'stop; keep_logs; tail -n 30 work/logs/bank-a.log 2>/dev/null || true' EXIT
keep_logs() {  # last 200 lines of every node log go next to the run's data, as evidence
  local stamp; stamp=$(ls data/run-*.json 2>/dev/null | tail -1 | sed 's#data/run-##; s#.json##' || true)
  [ -n "$stamp" ] || stamp="$(date -u +%Y-%m-%dT%H%MZ)-FAILED"
  mkdir -p "runs/$stamp-nodes"
  for n in $NODES; do [ -f "work/logs/$n.log" ] && tail -n 200 "work/logs/$n.log" | sed 's/\x1b\[[0-9;]*m//g' > "runs/$stamp-nodes/$n.log" || true; done
}

# the four consortium nodes and the two single-bank ledgers first; the outsider and the observer join later (see experiment.py)
start bank-a bank-b bank-c operator bank-a-ledger bank-b-ledger
python3 experiment.py --start-late "$( [ "$MODE" = docker ] && echo 'docker compose up -d outsider observer' || echo "cd work && for n in outsider observer; do { nohup $BESU_HOME/bin/besu --config-file=\$n.toml > logs/\$n.log 2>&1 & echo \$! > logs/\$n.pid; }; done" )"
stop; trap - EXIT; keep_logs
