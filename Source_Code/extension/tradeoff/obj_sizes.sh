#!/usr/bin/env bash
# Measure per-trace object sizes -> results/obj_sizes.csv. Run inside WSL.
set -euo pipefail
cd "$(dirname "$0")"
TRACES=${TRACES:-$HOME/sieve/traces}
mkdir -p results
gcc -O2 -o /tmp/objsize objsize.c
out=results/obj_sizes.csv
echo "trace,n_req,n_obj,mean_size_per_req,mean_size_per_obj" > $out.tmp
for f in $(ls -Sr "$TRACES"/*.zst); do
  t=$(basename "$f"); t=${t%%.*}
  echo "$t" >&2
  read nr no mr mo < <(zstd -dc "$f" | /tmp/objsize)
  echo "$t,$nr,$no,$mr,$mo" >> $out.tmp
done
mv $out.tmp $out
cat $out
