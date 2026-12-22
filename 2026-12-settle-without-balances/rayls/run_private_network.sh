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
diag() { docker ps -a --format '{{.Names}}\t{{.Status}}' | sort; for s in contracts stack-relayer-a stack-relayer-b stack-relayer-c proofs-api governance-listener; do echo "--- $s"; docker logs --tail "${1:-40}" "$(docker ps -aq --filter "name=$s" | head -1)" 2>&1 | cut -c1-400 || true; done; }
# Amazon's public registry limits anonymous pulls per address. The CLI's own advice is to wait and run it again.
up() { timeout 1500 ./rayls init --full --members 4 --public-chain local --no-blockscout "$@" < /dev/null >> "$OUT/init.log" 2>&1; }
: > "$OUT/init.log"
if ! up; then
  grep -q toomanyrequests "$OUT/init.log" || { tail -40 "$OUT/init.log"; diag; exit 1; }
  echo "registry limit reached, pulling the images one at a time"
  for i in $(docker compose -f docker-compose.yaml config --images | sort -u); do
    for t in 1 2 3 4 5 6; do docker pull -q "$i" && break; sleep $((t * 20)); done; sleep 3
  done
  up --no-pull || { tail -40 "$OUT/init.log"; diag; exit 1; }
fi
tail -5 "$OUT/init.log"
C=$(docker ps -q --filter name=contracts | head -1)
echo "waiting for the contracts deployment"
for i in $(seq 1 120); do curl -sf http://127.0.0.1:7000 > /dev/null && break; sleep 10; [ "$i" = 120 ] && { diag 80; exit 1; }; done
for i in $(seq 1 60); do n=$(docker ps --format '{{.Names}}' | grep -cE 'relayer-[abcd]' || true); [ "$n" -ge 4 ] && break; sleep 5; done
# The operator's three services (API, listener, flagger) read their database login from the contracts image, and it differs from the
# one the CLI gives Postgres in this version. Both are public development values; use the image's value so the services start.
GOV=$(docker exec "$C" cat /parfin/rayls-privacy-pnh-governance-api/.env | sed -n 's#^DATABASE_CONNECTIONSTRING=postgres://governance:\([^@]*\)@.*#\1#p')
docker exec "$(docker ps -q --filter name=postgres | head -1)" psql -U governance -d governance -qc "ALTER USER governance PASSWORD '$GOV'"
docker restart $(docker ps -aq --filter name=stack-governance-) > /dev/null
# Members agree a pairwise secret (ML-KEM) through the Hub after start-up. A private transfer needs the sender's and the receiver's,
# so wait until each member's key store lists the other three members; members start in parallel, and a restart makes a relayer ask again.
PG=$(docker ps -q --filter name=postgres | head -1)
missing() { local i=0; for p in A B C D; do local own=$((12345 + i)); i=$((i + 1))
  for q in 12345 12346 12347 12348; do [ "$q" = "$own" ] || docker exec "$PG" psql -U governance -d "cts$p" -At -c 'select distinct chain_id from plaintext_shared_secrets' 2>/dev/null | grep -qx "$q" || echo -n "$p-$q "; done; done; }
ready() { for i in $(seq 1 "$1"); do [ -z "$(missing)" ] && return 0; sleep 10; done; return 1; }
for t in 1 2 3; do ready 18 && break; echo "key agreements missing: $(missing), restarting the relayers"; docker restart $(docker ps -q --filter name=stack-relayer-) > /dev/null; done
echo "key agreements missing: [$(missing)]"; docker exec "$PG" psql -U governance -d ctsC -At -c 'select chain_id, initial_block from plaintext_shared_secrets order by 1,2' | xargs
sleep 30
docker ps --format '{{.Names}}\t{{.Image}}\t{{.Status}}' | sort | tee "$OUT/containers.txt"
docker images --digests --format '{{.Repository}}:{{.Tag}} {{.Digest}}' | sort > "$OUT/images.txt"
W=$(docker inspect -f '{{.Config.WorkingDir}}' "$C"); echo "contracts workdir: $W"
docker cp "$HERE/trade.ts" "$C:$W/trade_settle.ts"
docker exec -w "$W" "$C" npx hardhat run trade_settle.ts --no-compile 2>&1 | tee "$OUT/trade.log" | grep -E '^(STEP|ERROR)' || true
docker cp "$C:/tmp/trade.json" "$OUT/trade.json" || true
if ! grep -q '"done": true' "$OUT/trade.json"; then tail -30 "$OUT/trade.log" | cut -c1-600; diag 60; exit 1; fi
sleep 60  # let the operator's listener catch up
docker ps --format '{{.Names}} {{.Status}}' | grep governance || true
docker cp "$HERE/abi_names.js" "$C:$W/abi_names_settle.js"; docker exec -w "$W" "$C" node abi_names_settle.js && docker cp "$C:/tmp/abi-names.json" "$OUT/abi-names.json" || true
python3 "$HERE/look.py" "$OUT" --postgres "$(docker ps -q --filter name=postgres | head -1)" 2>&1 | tee "$OUT/look.log"
docker logs --tail 60 "$(docker ps -aq --filter name=stack-governance-listener | head -1)" > "$OUT/operator-listener.log" 2>&1 || true
grep -q '"operator"' "$OUT/look.json" || tail -40 "$OUT/operator-listener.log" | cut -c1-300
