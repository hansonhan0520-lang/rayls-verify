#!/usr/bin/env bash
# Run the whole auditor-access experiment once.
#   MODE=docker CANTON_HOME=/path/to/canton ./run.sh   (default; Besu in Docker, hyperledger/besu:$BESU_VERSION)
#   MODE=native BESU_HOME=/path/to/besu CANTON_HOME=/path/to/canton ./run.sh   (Besu needs Java 25, Canton Java 21)
# Writes data/run-<time>.json and runs/<time>.log. Nothing leaves this machine except one public read of the
# Rayls testnet explorer (T0). Without CANTON_HOME the Canton part is skipped.
set -euo pipefail
cd "$(dirname "$0")"
MODE=${MODE:-docker}
BESU_VERSION=${BESU_VERSION:-26.11.3}
export BESU_IMAGE="hyperledger/besu:${BESU_VERSION}"
NODES="company competitor auditor operator company-ledger auditor-node competitor-node"

if [ "$MODE" = docker ]; then
  docker pull -q "$BESU_IMAGE" >/dev/null
  NODE_WORKDIR=/work BESU="docker run --rm -u $(id -u):$(id -g) -v $PWD/work:/work -w /work $BESU_IMAGE" python3 gen_network.py
else
  BESU="$BESU_HOME/bin/besu" python3 gen_network.py
fi
mkdir -p work/logs work/data
[ "$MODE" = docker ] && chmod -R a+rwX work

# 1. Canton: four participant nodes, per-payment audit visibility (about two minutes)
if [ -n "${CANTON_HOME:-}" ]; then
  "$CANTON_HOME/bin/canton" --version | head -1 > work/canton-version.txt || true
  "$CANTON_HOME/bin/canton" run canton/audit.canton -c canton/topology.conf --no-tty \
      -Ddar="$CANTON_HOME/dars/CantonExamples.dar" > work/canton.log 2>&1 \
    || echo "canton run failed, see work/canton.log"
fi

# 2. Besu
start() {
  if [ "$MODE" = docker ]; then docker compose up -d "$@"
  else for n in "$@"; do (cd work && { nohup "$BESU_HOME/bin/besu" --config-file="$n.toml" >> "logs/$n.log" 2>&1 & echo $! > "logs/$n.pid"; }); done; fi
}
stop() {
  if [ "$MODE" = docker ]; then
    docker compose ps -a || true
    for n in $NODES; do docker compose logs --no-color "$n" > "work/logs/$n.log" 2>&1 || true; done
    docker compose down -t 5 >/dev/null 2>&1 || true
    sudo chown -R "$(id -u):$(id -g)" work 2>/dev/null || true
  else
    for f in work/logs/*.pid; do kill "$(cat "$f")" 2>/dev/null || true; done
  fi
}
keep_logs() {  # last 200 lines of every node log, and the Canton log, go next to the run's data as evidence
  local stamp; stamp=$(ls data/run-*.json 2>/dev/null | tail -1 | sed 's#data/run-##; s#.json##' || true)
  [ -n "$stamp" ] || stamp="$(date -u +%Y-%m-%dT%H%M%SZ)-FAILED"
  mkdir -p "runs/$stamp-nodes"
  for n in $NODES; do [ -f "work/logs/$n.log" ] && tail -n 200 "work/logs/$n.log" | sed 's/\x1b\[[0-9;]*m//g' > "runs/$stamp-nodes/$n.log" || true; done
  [ -f work/canton.log ] && sed 's/\x1b\[[0-9;]*m//g' work/canton.log | grep -v '^Picked up JAVA_TOOL_OPTIONS' > "runs/$stamp-nodes/canton.log" || true
}
trap 'stop; keep_logs' EXIT

if [ "$MODE" = docker ]; then
  LATE='docker compose up -d auditor-node competitor-node'
  REVOKE='cp work/ledger/auth-revoked.toml work/ledger/auth.toml && docker compose restart company-ledger'
else
  LATE="cd work && for n in auditor-node competitor-node; do { nohup $BESU_HOME/bin/besu --config-file=\$n.toml >> logs/\$n.log 2>&1 & echo \$! > logs/\$n.pid; }; done"
  REVOKE="kill \$(cat work/logs/company-ledger.pid) && sleep 5 && cp work/ledger/auth-revoked.toml work/ledger/auth.toml && cd work && { nohup $BESU_HOME/bin/besu --config-file=company-ledger.toml >> logs/company-ledger.log 2>&1 & echo \$! > logs/company-ledger.pid; }"
fi
start company competitor auditor operator company-ledger
python3 experiment.py --start-late "$LATE" --revoke-login "$REVOKE" --canton-log work/canton.log
stop; trap - EXIT; keep_logs
