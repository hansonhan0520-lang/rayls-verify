#!/usr/bin/env bash
# Run counterparty_view_test.go against the public Rayls Enygma repository on a fresh local chain.
#   enygma/run_enygma.sh <output.json>
# Uses the repository's own make targets (the ones its CI runs). Needs Go, Node 22, git-lfs, clang and about 6 GB of memory.
# ENYGMA_REF pins the commit. Nothing is deployed to any public network.
set -euo pipefail
OUT=$(realpath -m "${1:?output file}"); HERE=$(cd "$(dirname "$0")" && pwd)
REF=${ENYGMA_REF:-a2f3930b574609e384463b1510ef6755fcc4de03}
SRC=${ENYGMA_SRC:-$HERE/../work/enygma}
if [ ! -d "$SRC/.git" ]; then
  git clone -q https://github.com/raylsnetwork/enygma "$SRC"
  git -C "$SRC" checkout -q "$REF"
  git -C "$SRC" lfs pull --include="enygma_retail_payments/gnark_circuits/scripts/keys/*.key"
fi
cd "$SRC"
echo "Enygma commit: $(git rev-parse HEAD)"
(cd enygma_dvp && npm ci --no-audit --no-fund --silent)
make dvp-keygen > /dev/null
make dvp-stack
trap 'make -C "$SRC" dvp-stack-stop || true' EXIT
cp "$HERE/counterparty_view_test.go" enygma_dvp/test/
cd enygma_dvp/test
# first Rayls' own DvP test as a sanity check that the stack is healthy, then ours
go test -count=1 -run 'TestV2DvP_WithDeadline$' -v -timeout 600s . | grep -E '^\s*--- |^ok|^FAIL|^PASS'
COUNTERPARTY_VIEW_OUT="$OUT" go test -count=1 -run 'TestCounterpartyView$' -v -timeout 900s . | grep -vE 'Response from|loadVaultMerkleTree'
