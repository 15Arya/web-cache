#!/usr/bin/env bash
# Step 1 (diagnosis): run plain SIEVE with the ghost-list counters (sieve-ad
# mode=0, which evicts exactly like Sieve.c) on every trace and size, and keep
# the DIAG lines it prints.  Output: results/diag/<trace>.txt
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
CACHESIM="${CACHESIM:-$HOME/sieve/libCacheSim/_build/bin/cachesim}"
TRACES="${TRACES:-$HOME/sieve/traces}"
SIZES=0.0001,0.0002,0.0005,0.001,0.002,0.003,0.005,0.0075,0.01,0.02,0.03,0.05,0.075,0.1,0.15,0.2,0.3,0.4,0.6,0.8
OUT="$HERE/results/diag"
mkdir -p "$OUT"
for t in "$TRACES"/*.zst; do
  name="$(basename "$t" | cut -d. -f1)"
  [ -s "$OUT/$name.txt" ] && continue
  echo "$name"
  "$CACHESIM" "$t" oracleGeneral sieve-ad "$SIZES" -e mode=0,diag=1 \
    --ignore-obj-size 1 --num-thread "$(nproc)" 2>&1 \
    | grep -E "^DIAG|miss ratio [0-9.]+, throughput|working set" > "$OUT/$name.tmp"
  mv "$OUT/$name.tmp" "$OUT/$name.txt"
done
