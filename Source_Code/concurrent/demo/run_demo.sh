#!/usr/bin/env bash
# End-to-end demo: loadgen -> caching proxy -> slow origin, over HTTP on
# loopback, replaying real Twitter traces. Run in WSL/Linux after
# prepare_demo.sh. Appends to demo/results/demo.csv; finished runs are skipped,
# so it can be resumed.
#
# Fixed before looking at any results: the window starts at 40% of the trace,
# 2M warm-up requests, then 1M measured requests at RATE requests/s (open loop).
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
KEYS="${KEYS:-$HOME/sieve/keys}"
REPS="${REPS:-3}"
RATE="${RATE:-10000}"
LATENCY="${LATENCY:-2ms}"
# TOUCH=true: requests merged into an in-flight fetch count as one hit on the
# new object (proxy -touch-waiters), as they would have been with an instant
# fetch. demo_no_touch.csv is the first run, without it.
TOUCH="${TOUCH:-true}"
ONLY="${ONLY:-}"   # run only scenarios whose label contains this (e.g. ONLY=wiki)
cd "$HERE"
mkdir -p demo/results
OUT="${OUT:-demo/results/demo.csv}"
[ -s "$OUT" ] || bin/loadgen -header > "$OUT"

bin/origin -latency "$LATENCY" > demo/results/origin.log 2>&1 &
ORIGIN=$!
trap 'kill $ORIGIN 2>/dev/null || true' EXIT
sleep 0.5

# scenario  trace  start(40%)  cap(objects)  [cap as % of the trace's working set]
SCENARIOS=(
  "cluster50-5pct  cluster50  5593345  13274"    # SIEVE loses to LRU here
  "cluster53-1pct  cluster53  10456875 7264"     # SIEVE already beats LRU
  "cluster53-15pct cluster53  10456875 108967"   # no expected difference
  "wiki-40k        wiki_w     0        40000"    # web (CDN) cache; wiki_w = 4M requests
                                                 # from 40% of wiki_2019t (prepare_demo.sh)
)
CONFIGS=(
  "LRU-sh16 1.0"
  "SIEVE-sh16 1.0"
  "SIEVE-AD-sh16 0.5"
  "SIEVE-AD-sh16 1.0"
)

for rep in $(seq 1 "$REPS"); do
  for s in "${SCENARIOS[@]}"; do
    read -r label trace start cap <<< "$s"
    [[ -n "$ONLY" && "$label" != *"$ONLY"* ]] && continue
    for cfg in "${CONFIGS[@]}"; do
      read -r algo ghost <<< "$cfg"
      tag="$label#r$rep,$algo,$(printf %.2f "$ghost"),"
      grep -q "^$tag" "$OUT" && { echo "skip $tag"; continue; }
      bin/proxy -algo "$algo" -cap "$cap" -ghost "$ghost" -touch-waiters="$TOUCH" \
        > demo/results/proxy.log 2>&1 &
      PROXY=$!
      sleep 0.5
      echo "$(date +%T) $label rep $rep $algo ghost $ghost"
      bin/loadgen -keys "$KEYS/$trace.keys" -sizes "$KEYS/$trace.sizes" \
        -start "$start" -warm 2000000 -n 1000000 -rate "$RATE" \
        -label "$label#r$rep" >> "$OUT"
      kill $PROXY; wait $PROXY 2>/dev/null || true
    done
  done
done
echo done
