#!/usr/bin/env bash
# Start a local Rayls Private Network with Rayls' own CLI, settle one trade between two member banks, then look at it
# as the counterparty. Needs Docker (Compose v2.24+), Python 3, about 12 GB of memory. Development stack only.
#   rayls/run_private_network.sh <output folder>
set -euo pipefail
OUT=$(realpath -m "${1:?output folder}"); HERE=$(cd "$(dirname "$0")" && pwd); mkdir -p "$OUT"
STACK=${STACK:-/tmp/rayls-stack}; mkdir -p "$STACK"; cd "$STACK"
ARCH=$([ "$(uname -m)" = aarch64 ] && echo arm64 || echo amd64)
[ -x ./rayls ] || { curl -fsSL "https://cli.rayls.com/rayls-linux-$ARCH" -o rayls; chmod +x rayls; }
sha256sum rayls | tee "$OUT/rayls-cli.sha256"
diag() { docker ps -a --format '{{.Names}}\t{{.Status}}' | sort; for s in contracts relayer-a relayer-b relayer-c proofs-api; do echo "--- $s"; docker logs --tail "${1:-40}" "$(docker ps -aq --filter "name=$s" | head -1)" 2>&1 | cut -c1-400 || true; done; }
timeout 1500 ./rayls init --full --members 4 --public-chain local --no-blockscout < /dev/null > "$OUT/init.log" 2>&1 || { tail -40 "$OUT/init.log"; diag; exit 1; }
tail -5 "$OUT/init.log"
C=$(docker ps -q --filter name=contracts | head -1)
echo "waiting for the contracts deployment"
for i in $(seq 1 120); do curl -sf http://127.0.0.1:7000 > /dev/null && break; sleep 10; [ "$i" = 120 ] && { diag 80; exit 1; }; done
for i in $(seq 1 60); do n=$(docker ps --format '{{.Names}}' | grep -cE 'relayer-[abcd]' || true); [ "$n" -ge 4 ] && break; sleep 5; done
sleep 45
docker ps --format '{{.Names}}\t{{.Image}}\t{{.Status}}' | sort | tee "$OUT/containers.txt"
docker images --digests --format '{{.Repository}}:{{.Tag}} {{.Digest}}' | sort > "$OUT/images.txt"
W=$(docker inspect -f '{{.Config.WorkingDir}}' "$C"); echo "contracts workdir: $W"
docker cp "$HERE/trade.ts" "$C:$W/trade_settle.ts"
docker exec -w "$W" "$C" npx hardhat run trade_settle.ts --no-compile 2>&1 | tee "$OUT/trade.log" | grep -E '^(STEP|ERROR)' || true
docker cp "$C:/tmp/trade.json" "$OUT/trade.json" || true
if ! grep -q '"done": true' "$OUT/trade.json"; then tail -30 "$OUT/trade.log" | cut -c1-600; diag 60; exit 1; fi
