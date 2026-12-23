#!/usr/bin/env bash
# Step 3: correctness check against libCacheSim, then the throughput benchmark.
# Run in WSL/Linux after prepare.sh. Writes results/validation.txt and
# results/bench.csv (appends one workload at a time, so it can be resumed).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
KEYS="${KEYS:-$HOME/sieve/keys}"
REPS="${REPS:-5}"
cd "$HERE"
mkdir -p results
export GOGC=400   # fewer GC cycles; the same for every cache

# 1. single-threaded miss ratios, to compare with the simulator's
#    (sizes = 0.01%, 0.1%, 1%, 10% of each trace's working set)
{
  bin/validate -keys "$KEYS/cluster50.keys" -sizes 26,265,2654,26549 | sed 's/^/cluster50 /'
  bin/validate -keys "$KEYS/cluster53.keys" -sizes 72,726,7264,72644 | sed 's/^/cluster53 /'
} > results/validation.txt

# 2. throughput / latency
OUT=results/bench.csv
[ -s "$OUT" ] || bin/bench -header -reps 0 > "$OUT"
run() { # label, then bench flags
  local label=$1; shift
  grep -q "^$label," "$OUT" && { echo "skip $label"; return; }
  echo "$label"
  bin/bench -label "$label" -reps "$REPS" "$@" >> "$OUT"
}
run zipf-0.99      -workload zipf -alpha 0.99 -universe 1000000 -cap 100000
run cluster53-10pct -workload trace -keys "$KEYS/cluster53.keys" -cap 72644
run cluster50-1pct  -workload trace -keys "$KEYS/cluster50.keys" -cap 2654
