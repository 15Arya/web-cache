#!/usr/bin/env bash
# Adds SIEVE-AD (SieveAdaptive.c) to a libCacheSim checkout (commit 93529a1).
# Usage: bash apply.sh /path/to/libCacheSim
# Safe to rerun: each edit is skipped if it is already there.
set -euo pipefail
LCS="${1:?usage: apply.sh /path/to/libCacheSim}"
HERE="$(cd "$(dirname "$0")" && pwd)"
SRC="$LCS/libCacheSim"

cp "$HERE/SieveAdaptive.c" "$SRC/cache/eviction/SieveAdaptive.c"

# per-object metadata (lives in cache_obj_t's union)
H="$SRC/include/libCacheSim/cacheObj.h"
grep -q SieveAD_obj_metadata_t "$H" || {
  sed -i 's|^} __attribute__((packed)) Sieve_obj_params_t;|&\n\ntypedef struct {\n  int32_t freq;\n  int32_t ever_hit;\n  int64_t seq;\n} SieveAD_obj_metadata_t;|' "$H"
  sed -i 's|^    Sieve_obj_params_t sieve;|&\n    SieveAD_obj_metadata_t sieveAD;|' "$H"
}

# constructor declaration
E="$SRC/include/libCacheSim/evictionAlgo.h"
grep -q SieveAD_init "$E" || sed -i 's|^cache_t \*Sieve_init(const common_cache_params_t ccache_params,|cache_t *SieveAD_init(const common_cache_params_t ccache_params,\n                      const char *cache_specific_params);\n\n&|' "$E"

# name -> constructor ("sieve-ad" on the cachesim command line)
R="$SRC/cache/cacheAlgoRegistry.c"
grep -q SieveAD_init "$R" || sed -i 's|^    {"sieve", Sieve_init},|&\n    {"sieve-ad", SieveAD_init},|' "$R"

# build
C="$SRC/cache/CMakeLists.txt"
grep -q SieveAdaptive.c "$C" || sed -i 's|^        eviction/Sieve.c|&\n        eviction/SieveAdaptive.c|' "$C"

echo "SIEVE-AD added to $LCS"
