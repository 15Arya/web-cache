# Part 3: a real concurrent cache (Go)

v2 measured miss ratios in a simulator, with one thread. The SIEVE paper's
other claim is about **speed with many threads**: SIEVE should scale better
than LRU because a hit needs no lock. Here we build a real thread-safe cache
library with LRU, SIEVE and SIEVE-AD and measure that claim on 1–16 threads.

## 1. The idea in one picture

What each design must do on a **hit** (most requests are hits):

| | Work on a hit | Lock on a hit? |
|---|---|---|
| LRU | move the object to the front of one shared list | **yes, a global lock** |
| SIEVE | set the object's visited bit | **no** |
| SIEVE-AD | same as SIEVE, plus a sampled request count for the adaptive rule | **no** |

On a **miss** (insert and evict), every design takes a lock.

## 2. What we built (`cache/`)

* **Index** (`cache.go`): a hash table whose lookups take **no lock**. Only
  one thread at a time may change it (the one holding the cache's lock), so
  readers can safely follow its links using atomic pointer reads.
* **LRU** (`lru.go`): a standard LRU guarded by one mutex.
* **SIEVE / SIEVE-G / SIEVE-AD** (`sieve.go`): the same algorithm as
  `SieveAdaptive.c` in v2, with the same hand, ghost list, window and
  thresholds. Concurrency changes:
  - On a hit, the visited bit is written only when it changes, so frequently
    hit objects are only read, never written.
  - SIEVE-AD counts requests by *sampling* (1 in 64 requests adds 64), so the
    hit path has no shared counter that every thread writes to.
  - The ghost list uses a fixed slab and a purpose-built hash table
    (`slottable.go`), so it allocates nothing inside the lock.
* **Sharding** (`sharded.go`): `X-sh16` splits any cache into 16 independent
  pieces with their own locks, routed by key hash. This is how production
  caches scale, and we apply it to every algorithm so the comparison is fair.
* **For real use:** `NewSieveGhost(capacity, mode, sampleShift, ghostRatio)`
  sets the ghost size. For example, 0.5 gives a ghost half the cache's size;
  `NewSieve` keeps 1.0. `SetOnEvict(func(key))` (on LRU, SIEVE and sharded
  caches) tells the application which key was evicted, so it can free the
  stored value.

> **End-to-end demo:** `demo/` runs this cache inside an HTTP caching proxy in
> front of a slow backend, using real Twitter and Wikimedia traffic. It
> measures backend load, latency and memory. See [`demo/README.md`](demo/README.md).
>
> **Drop-in replacement:** `dropin/lru` is SIEVE-AD with the exact API of
> groupcache's `lru` package (166 lines), so an LRU user switches with one
> import line. See [`dropin/README.md`](dropin/README.md) and the adoption case
> in [`../adoption/README.md`](../adoption/README.md).

## 3. Correctness

* `go test -race ./cache/` passes. It covers unit tests, a comparison of the
  ghost hash table against a Go map, and 8 goroutines on a small cache, all
  under Go's race detector, which flags unsafe concurrent memory access.
* **Run single-threaded on real traces, the Go caches give exactly the same
  miss ratios as libCacheSim**: 32 of 32 cases (4 algorithms × 8 sizes on
  cluster50 and cluster53). See `results/validation.txt`; for example,
  SIEVE-AD on cluster50 at 0.01% gives 0.7984 in both.

## 4. Benchmark (`results/bench_summary.txt`)

Each thread runs "Get; on a miss, Set" over its own key sequence, 4M
operations per thread. Every 128th operation is timed for latency. The
numbers are the median of 5 runs. Machine: AMD Ryzen AI 7 350 (8 cores /
16 threads, laptop), WSL2, Go 1.22.

**Twitter cluster53, cache 10% (about 6% misses), 16 threads:**

| | Throughput (M ops/s) | p99 latency |
|---|---|---|
| LRU | 3.4 | 160 µs |
| LRU-sh16 | 10.8 | 19.8 µs |
| SIEVE-sh16 | **38.1** | **1.8 µs** |
| SIEVE-AD-sh16 | 28.4 | 3.1 µs |

* SIEVE-sh16 is **3.5× faster than sharded LRU** and **11× faster than LRU**.
  Its slowest 1% of requests take 1.8 µs, against 20 µs and 160 µs.
* SIEVE-AD-sh16 is **2.6× faster than sharded LRU**, and it also has the
  better miss ratios from v2.
* Going from 1 to 16 threads, SIEVE-sh16 speeds up 3.1×. LRU gets *slower*
  (0.4×), and sharded LRU stays flat (0.9×), because LRU's hits still queue
  for a lock.
* On synthetic Zipf, SIEVE-sh16 is 3.0× faster than sharded LRU (23.3 vs 7.7).

Figures: `results/figures/bench_throughput.png`, `results/figures/bench_p99.png`.

## 5. What we learned, including the limits

* **A lock-free hit path alone is not enough.** Unsharded SIEVE is 3–4× faster
  than LRU, but it still *slows down* as threads are added. Misses still go
  through one lock: in a profile, only about 1.3 of the 16 CPUs were busy,
  with the rest waiting for that lock. SIEVE scales once the miss lock is
  split by sharding. Our first version also lost speed because every lookup
  took a read lock on a hash-table shard, which made all threads write to the
  same shared counter for popular keys. The lock-free index fixed that.
* **When most requests miss, SIEVE has little speed advantage.** On cluster50
  with a 1% cache (55%+ misses), every design is limited by the miss lock:
  SIEVE-sh16 reaches 9.9 vs 8.5 for sharded LRU. SIEVE speeds up hits, not
  misses.
* **SIEVE-AD costs throughput:** 0.5–0.75× of SIEVE-sh16. Its ghost-list work
  runs inside the miss lock, and its hits also do the sampled count. This is
  the price of its lower miss ratio. Whether that's worth it depends on how
  expensive a miss is (for example, a database read).
* **Results vary between runs** (up to 66% between the best and worst of 5 runs
  for one setting), so we report medians. This is a laptop under WSL2; numbers
  on a server would differ. With 1 thread, the sharded versions are slower
  than the unsharded ones (e.g. SIEVE 22.2 vs SIEVE-sh16 12.2 on cluster53).
  We have not investigated why.
* The concurrent miss ratios differ from the single-threaded ones, because 16
  threads replay the trace from different starting points at once. The
  single-threaded check in section 3 is the correctness check.

## 6. Reproduce (inside WSL/Linux)

```bash
bash prepare.sh          # build tools, extract keys of cluster50/cluster53 to ~/sieve/keys
go test -race ./cache/
bash run_bench.sh        # validation + benchmark, about 30 min
```

Then `python analyze_bench.py` on any OS.

| File | What it is |
|---|---|
| `cache/` | The cache library (index, LRU, SIEVE/SIEVE-G/SIEVE-AD, sharding, tests) |
| `cmd/extract` | Trace (oracleGeneral) → flat file of keys |
| `cmd/validate` | Single-threaded miss ratios, to compare with libCacheSim |
| `cmd/bench` | Multi-threaded throughput and latency benchmark |
| `results/` | validation.txt, bench.csv, bench_summary.txt, figures |
| `cmd/origin`, `cmd/proxy`, `cmd/loadgen`, `cmd/window` | End-to-end demo: slow backend, caching proxy, load generator, offline check |
| `demo/` | Demo scripts, analysis and results (see `demo/README.md`) |
| `cmd/tracestats` | One pass over a trace: one-hit-wonder share, object size by popularity, reuse-distance histograms (input to `extension/tradeoff/analyze_predictors.py`) |
| `cmd/lockprobe` | Replays a trace through 16 SIEVE/SIEVE-AD shards and reports hand scan lengths and insert lock-hold times (used to rule out the cache as the cause of demo p99 spikes) |
| `dropin/lru` | SIEVE-AD with groupcache's `lru` API; tests incl. a check against `cache/` on 3M real requests |
