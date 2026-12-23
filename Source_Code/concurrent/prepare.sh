#!/usr/bin/env bash
# Builds the Go tools and extracts key files from the traces (run in WSL/Linux).
# Keys go to ~/sieve/keys (Linux filesystem: much faster to load than /mnt).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
TRACES="${TRACES:-$HOME/sieve/traces}"
KEYS="${KEYS:-$HOME/sieve/keys}"
mkdir -p "$HERE/bin" "$KEYS"
cd "$HERE"
go build -o bin/ ./cmd/...
for t in "${@:-cluster50 cluster53}"; do
  for name in $t; do
    [ -s "$KEYS/$name.keys" ] && continue
    zstd -dc "$TRACES/$name".*.zst | bin/extract -o "$KEYS/$name.keys"
  done
done
