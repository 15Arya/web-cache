#!/usr/bin/env bash
# Builds the demo binaries and extracts keys + object sizes (run in WSL/Linux).
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
TRACES="${TRACES:-$HOME/sieve/traces}"
KEYS="${KEYS:-$HOME/sieve/keys}"
mkdir -p "$HERE/bin" "$KEYS"
cd "$HERE"
go build -o bin/ ./cmd/...
for name in ${@:-cluster50 cluster53}; do
  [ -s "$KEYS/$name.sizes" ] && continue
  zstd -dc "$TRACES/$name".*.zst | bin/extract -o "$KEYS/$name.keys" -sizes "$KEYS/$name.sizes"
done
# Wikimedia is 207M requests: keep a 4M-request window from 40% of the trace
if [ ! -s "$KEYS/wiki_w.sizes" ]; then
  SKIP=$((207646002 * 40 / 100))
  { zstd -dc "$TRACES"/wiki_2019t.*.zst || true; } \
    | dd bs=1M iflag=skip_bytes,count_bytes,fullblock skip=$((SKIP * 24)) count=$((4000000 * 24)) status=none \
    | bin/extract -o "$KEYS/wiki_w.keys" -sizes "$KEYS/wiki_w.sizes"
fi
