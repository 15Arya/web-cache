#!/usr/bin/env bash
# One-time setup on Linux, macOS or WSL (Windows): installs build dependencies,
# fetches libCacheSim at the commit our results were produced with (if not
# already present), builds its `cachesim` binary, and creates the Python venv
# used by the scripts in experiments/.
#
# Usage:
#   ./setup.sh             # install system packages, build cachesim, create venv
#   ./setup.sh --no-deps   # skip system packages (already installed)
set -euo pipefail
cd "$(dirname "$0")"

LIBCACHESIM_REPO=https://github.com/1a1a11a/libCacheSim.git
LIBCACHESIM_COMMIT=93529a1faef2c57bbdb9323213b78cad2adec1cd

INSTALL_DEPS=true
[[ "${1:-}" == "--no-deps" ]] && INSTALL_DEPS=false

install_deps() {
	case "$(uname -s)" in
	Linux)
		if ! command -v apt-get >/dev/null; then
			echo "Only Debian/Ubuntu are scripted. Install manually: cmake, ninja, pkg-config," \
				"glib-2.0 dev, zstd dev, python3 venv; then rerun with --no-deps." >&2
			exit 1
		fi
		sudo apt-get update
		sudo apt-get install -y build-essential git cmake ninja-build pkg-config \
			libglib2.0-dev libzstd-dev python3-venv python3-pip
		;;
	Darwin)
		command -v brew >/dev/null || { echo "Install Homebrew first: https://brew.sh" >&2; exit 1; }
		brew install cmake ninja pkg-config glib zstd argp-standalone python3
		;;
	*)
		echo "Unsupported OS '$(uname -s)'. On Windows, run this script inside WSL (Ubuntu)." >&2
		exit 1
		;;
	esac
}

$INSTALL_DEPS && install_deps

if [[ ! -f libCacheSim/CMakeLists.txt ]]; then
	echo "fetching libCacheSim @ ${LIBCACHESIM_COMMIT:0:7}"
	git init -q libCacheSim
	git -C libCacheSim remote add origin "$LIBCACHESIM_REPO"
	git -C libCacheSim fetch -q --depth 1 origin "$LIBCACHESIM_COMMIT"
	git -C libCacheSim checkout -q FETCH_HEAD
fi

# Build only the cachesim binary (tests are not needed for the experiments).
cmake -S libCacheSim -B libCacheSim/_build -G Ninja \
	-DCMAKE_BUILD_TYPE=Release -DENABLE_TESTS=OFF
ninja -C libCacheSim/_build cachesim
echo "built $(pwd)/libCacheSim/_build/bin/cachesim"

python3 -m venv experiments/.venv
experiments/.venv/bin/pip install --upgrade pip
experiments/.venv/bin/pip install -r experiments/requirements.txt
echo "venv ready: source experiments/.venv/bin/activate"
