#!/bin/bash
# Download the 9 public web-cache traces (oracleGeneral, zstd, ~4.8 GB total) used in our study
# from the libCacheSim S3 mirror. Source: https://github.com/cacheMon/cache_dataset
#
# Safe to rerun: complete files are skipped and partial ones are resumed.
cd "$(dirname "$0")"
S=https://s3.amazonaws.com/cache-datasets/cache_dataset_oracleGeneral

TRACES=(
  2020_twitter/cluster26.oracleGeneral.sample10.zst
  2020_twitter/cluster10.oracleGeneral.sample10.zst
  2020_twitter/cluster50.oracleGeneral.sample10.zst
  2020_twitter/cluster53.oracleGeneral.sample10.zst
  2020_twitter/cluster45.oracleGeneral.sample10.zst
  2022_metaCDN/meta_reag.oracleGeneral.zst
  2022_metaCDN/meta_rprn.oracleGeneral.zst
  2022_metaCDN/meta_rnha.oracleGeneral.zst
  2019_wiki/wiki_2019t.oracleGeneral.zst
)

fetch() {
  f=$(basename "$1")
  remote=$(curl -sSI "$S/$1" | tr -d '\r' | awk 'tolower($1)=="content-length:" {print $2}')
  local_size=$(wc -c < "$f" 2>/dev/null || echo 0)
  if [ -n "$remote" ] && [ "$local_size" -eq "$remote" ]; then echo "have $f"; return 0; fi
  if curl -sSL --retry 5 -C - -o "$f" "$S/$1"; then echo "done $f"; else echo "FAILED $f"; return 1; fi
}

# 4 parallel downloads
pids=()
for t in "${TRACES[@]}"; do
  while [ "$(jobs -rp | wc -l)" -ge 4 ]; do sleep 1; done
  fetch "$t" &
  pids+=($!)
done
failed=0
for p in "${pids[@]}"; do wait "$p" || failed=1; done
[ "$failed" -eq 0 ] || { echo "some downloads failed; rerun this script to resume" >&2; exit 1; }
