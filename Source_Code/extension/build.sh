#!/usr/bin/env bash
# Patches libCacheSim with SIEVE-AD and builds cachesim (run inside WSL/Linux).
# LCS defaults to ~/sieve/libCacheSim (a copy on the Linux filesystem builds
# much faster than one under /mnt).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
LCS="${LCS:-$HOME/sieve/libCacheSim}"
bash "$HERE/libcachesim_patch/apply.sh" "$LCS"
mkdir -p "$LCS/_build"
cd "$LCS/_build"
cmake -DCMAKE_BUILD_TYPE=Release .. > /dev/null
make -j"$(nproc)" cachesim 2>&1 | grep -E "error|Built target cachesim"
