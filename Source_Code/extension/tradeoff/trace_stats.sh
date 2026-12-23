#!/usr/bin/env bash
# Traffic statistics of every trace (cmd/tracestats), for analyze_predictors.py.
# Run inside WSL/Linux. Output: results/trace_stats/<trace>.json
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
TRACES="${TRACES:-$HOME/sieve/traces}"
GO="$HERE/../../concurrent"
(cd "$GO" && go build -o bin/tracestats ./cmd/tracestats)
mkdir -p "$HERE/results/trace_stats"
for f in $(ls -S -r "$TRACES"/*.zst); do
  t="$(basename "$f" | cut -d. -f1)"
  out="$HERE/results/trace_stats/$t.json"
  [ -s "$out" ] && { echo "skip $t"; continue; }
  zstd -dc "$f" | "$GO/bin/tracestats" -name "$t" > "$out.tmp"
  mv "$out.tmp" "$out"
done
