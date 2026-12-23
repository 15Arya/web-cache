# From SIEVE to SIEVE-AD: source code

COL724/COL7524 Advanced Computer Networks, final project.
Aryan Rana (2026MCS2489), Soham Malvadkar (2026MCS2493).

This folder holds all the code behind the report and the presentation, plus the
results it produced, so every number and figure can be checked or regenerated.
It follows the order of the report:

| Part | Folder | What it does | Main language |
|---|---|---|---|
| Extension 1: cache-size sweep | `experiments/` | 9 traces × 4 algorithms × 20 sizes = 720 libCacheSim runs, analysis and figures | Python |
| Extension 2: diagnosis + SIEVE-AD | `extension/` | Ghost-list diagnosis of SIEVE, the SIEVE-AD algorithm inside libCacheSim, evaluation against LRU/ARC/S3-FIFO | C, Python |
| Cost study | `extension/tradeoff/` | Ghost memory, ghost size, equal-memory comparison with LRU, byte-limited caches, "who benefits" analysis | Python, C |
| Concurrent cache | `concurrent/` | Thread-safe Go LRU / SIEVE / SIEVE-AD with sharding, validation and benchmark | Go |
| Real-world demo | `concurrent/demo/`, `concurrent/cmd/{proxy,origin,loadgen}` | HTTP caching proxy replaying real traffic against a slow origin | Go, Bash |
| Drop-in package | `concurrent/dropin/lru` | SIEVE-AD with the API of groupcache's `lru` (166 lines) | Go |
| Adoption case | `adoption/` | Who would switch, cost model, rollout plan | Markdown, Python |
| Presentation | `presentation/` | Generates the 40-slide deck (33 main + 7 backup) from the results | Python |

Each folder has its own `README.md` with details and results. A good reading
order is `extension/README.md`, `extension/tradeoff/README.md`,
`concurrent/README.md`, `concurrent/demo/README.md`, then `adoption/README.md`.

## What is not included, and how to get it

| Item | Size | How to get it |
|---|---|---|
| libCacheSim simulator source (commit `93529a1`) | ~230 MB | `setup.sh` clones and builds it |
| The 9 traces | ~4.8 GB | `traces/download_traces.sh` (resumable) |
| Go binaries (`concurrent/bin/`) | ~36 MB | `concurrent/prepare.sh` or `go build -o bin/ ./cmd/...` |
| Python virtual environment | – | `setup.sh` creates it from `experiments/requirements.txt` |

All raw simulator output, CSVs, summaries and figures from our runs are included
under the `results/` folders, so the analysis and figures can be regenerated
without the simulator or the traces.

## Requirements

- **Simulations, Go tools and the demo:** Linux, or WSL (Ubuntu 24.04) on Windows.
  libCacheSim does not build natively on Windows. Needs cmake, ninja, pkg-config,
  glib and zstd (installed by `setup.sh` on Debian/Ubuntu or macOS), Go 1.22+ for
  `concurrent/`, and 8+ GB RAM (use `NUM_THREADS=4` on the Meta and Wikimedia
  traces; 16 threads ran out of memory with 11 GB).
- **Analysis, figures and the deck only:** Python 3.9+ on any OS, with the
  packages in `experiments/requirements.txt`.

## Quick start: regenerate the figures and the deck (any OS)

```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r experiments/requirements.txt
cd experiments && python analyze.py && python make_slide_figures.py && cd ..
cd extension && python analyze_diag.py && python analyze_eval.py && cd ..
cd extension/tradeoff && python analyze_tradeoff.py && python analyze_vs_lru.py \
   && python analyze_bytes.py && python analyze_predictors.py && cd ../..
python concurrent/analyze_bench.py
python concurrent/demo/analyze_demo.py
python adoption/cost_model.py
python presentation/build_short_deck.py            # writes presentation/SIEVE_Final_Presentation.pptx
```

## Full reproduction (Linux or WSL)

The extension scripts look for the simulator, traces and key files under
`~/sieve/` (a Linux-filesystem location, much faster than `/mnt/c` in WSL).
Override with the variables `LCS`, `CACHESIM`, `TRACES` and `KEYS` if you keep
them elsewhere.

```bash
# 0. Setup
bash setup.sh                                   # system packages, libCacheSim, cachesim, Python venv
bash traces/download_traces.sh                  # ~4.8 GB
mkdir -p ~/sieve && cp -r libCacheSim ~/sieve/ && ln -s "$PWD/traces" ~/sieve/traces
source experiments/.venv/bin/activate

# 1. Extension 1: the cache-size sweep (720 runs)
cd experiments && python run_sweep.py --force && python analyze.py && cd ..

# 2. Extension 2: diagnosis and SIEVE-AD (patches and rebuilds cachesim)
cd extension
bash build.sh
bash diagnose.sh                                # ~3.5 h on 16 threads
NUM_THREADS=4 python3 run_eval.py --algos=ARC,S3-FIFO,SIEVE-G,SIEVE-AD
python collect.py && python analyze_diag.py && python analyze_eval.py

# 3. Cost study
cd tradeoff
bash obj_sizes.sh
python3 run_tradeoff.py --phase=ghost && python3 run_tradeoff.py --phase=eq   # ~2 h each
python3 run_bytes.py                            # byte-limited caches
bash trace_stats.sh                             # traffic statistics for analyze_predictors.py
cd ../..

# 4. Concurrent Go cache
cd concurrent
bash prepare.sh                                 # builds bin/, extracts cluster50/53 keys
go test -race ./cache/ ./dropin/...
bash run_bench.sh                               # validation + benchmark, ~30 min

# 5. End-to-end proxy demo
bash demo/prepare_demo.sh
bash demo/run_demo.sh                           # 56 runs, ~3.5-4 min each
```

Then run the analysis commands from the quick start.

## Key files

| File | What it is |
|---|---|
| `experiments/run_sweep.py` | Runs the 720 simulations (resumable; raw output cached in `results/raw/`) |
| `experiments/analyze.py` | SIEVE vs LRU comparison, crossovers, win/tie/loss with a ±1% tie band |
| `extension/libcachesim_patch/SieveAdaptive.c` | SIEVE-AD in C, registered in cachesim as `sieve-ad` (mode 0 = diagnosis, 1 = SIEVE-G, 2 = SIEVE-AD) |
| `extension/libcachesim_patch/apply.sh` | Registers the algorithm in libCacheSim (header, registry, CMake) |
| `extension/tradeoff/run_tradeoff.py` | Ghost-size and equal-memory experiments |
| `extension/tradeoff/run_bytes.py` | Byte-limited cache experiments |
| `extension/tradeoff/analyze_predictors.py` | Which traffic properties predict the gain over LRU |
| `concurrent/cache/` | Lock-free index, LRU, SIEVE/SIEVE-G/SIEVE-AD, 16-way sharding, tests |
| `concurrent/cmd/validate`, `cmd/bench` | Comparison with libCacheSim (32/32 match); throughput and latency benchmark |
| `concurrent/cmd/proxy`, `cmd/origin`, `cmd/loadgen` | Caching HTTP proxy, slow origin, open-loop load generator |
| `concurrent/cmd/lockprobe`, `cmd/tracestats` | Lock-hold and hand-scan probe; per-trace traffic statistics |
| `concurrent/dropin/lru` | groupcache-compatible SIEVE-AD drop-in |
| `adoption/cost_model.py` | Backend requests and bytes saved per billion requests |
| `presentation/build_short_deck.py`, `deckkit.py` | Builds the final 40-slide presentation (reuses slides from `build_journey_deck.py`, the earlier 49-slide version) |
| `sieve_lab.html` | Interactive page that steps through FIFO, LRU, CLOCK and SIEVE (open in a browser) |

## Main results

| Question | Answer | Where |
|---|---|---|
| Does SIEVE beat LRU at every size? | 91 wins / 67 ties / 22 losses over 180 points; all losses on 3 Twitter traces | `experiments/results/` |
| Can it be fixed? | SIEVE-AD closes 71.5% of the gap; losses 22 → 13 | `extension/results/eval_summary.txt` |
| Is the ghost list worth its memory? | Ghost 0.5× keeps ~97% of the benefit; vs LRU at equal memory 94 / 70 / 16, mean +2.6% | `extension/tradeoff/results/` |
| Is it fast in real code? | Matches libCacheSim 32/32; 2.6× sharded LRU throughput, 62% less CPU | `concurrent/results/` |
| Does it help a real service? | Wikimedia proxy: −10.9% origin requests, −16.7% origin bytes | `concurrent/demo/results/` |
| Who benefits? | One-hit share > 30%: 72 / 26 / 2, worst −1.1% | `extension/tradeoff/results/predictors_summary.txt` |
