# Extension: why SIEVE loses to LRU, and SIEVE-AD

Our course project (the sweep) found that SIEVE beats LRU at most cache sizes
but **loses at 22 of 180 (trace, size) points**, all on three Twitter traces
(cluster26, cluster50, cluster53). This extension does two things:

1. **Diagnosis**: instrument SIEVE inside libCacheSim to find out *why* it loses.
2. **Fix**: design SIEVE-AD, a small change to SIEVE guided by the diagnosis,
   implement it in C inside libCacheSim, and evaluate it on all 9 traces against
   LRU, ARC, S3-FIFO and SIEVE.

> **Cost / trade-off study:** `tradeoff/README.md` measures what the ghost list
> costs in memory, how small it can be, and whether SIEVE-AD still wins when
> plain SIEVE gets the same memory (it does, with a ghost of 0.25–0.5 × cache).

## 1. Background you need: the "ghost list"

A ghost list is a FIFO of the **keys** (IDs) of objects the cache recently
evicted. It stores no data, so it is cheap. When a request misses, we check the
ghost list: if the key is there, the cache *threw this object out recently and
it came back*, which means that eviction was a mistake. ARC and S3-FIFO both use
this idea. Plain SIEVE does not.

## 2. Diagnosis: two ways SIEVE goes wrong

We added a ghost list to SIEVE **only to measure**. In `mode=0` it evicts exactly
like the original `Sieve.c`; we checked that all 171 miss ratios match the
original sweep to 4 decimal places. For every miss, we record whether the object
was in the ghost list and whether it had **ever been hit** while it was cached.

Averages over the (trace, size) points, grouped by who won in the original
sweep (`results/diagnosis_summary.txt`):

| | SIEVE wins | SIEVE loses |
|---|---|---|
| Misses on recently evicted objects that had been hit (% of misses) | 3.6% | **9.9%** |
| Misses on recently evicted objects never hit (% of misses) | 8.0% | 9.8% |
| Evictions that were never-hit objects | 76% | **39%** |

This shows two failure modes:

* **Mode A, demotion too quick** (cluster50 at the smallest sizes).
  SIEVE gives a new object only as much time as the hand takes to reach it,
  which can be almost none. At 0.01–0.02% of the working set, 87–92% of
  evictions are never-hit objects, and 18–21% of all misses are those same
  objects coming straight back.
* **Mode B, memory too short** (cluster50 at 2–20%, cluster26, cluster53 at
  20–80%). SIEVE has one "visited" bit, so an object that *was* useful is
  protected for only one pass of the hand. Objects with steady but spaced-out
  reuse get evicted and then re-fetched: up to 38% of misses at these points.

Figure: `results/figures/diag_ghost_misses.png`. It shows a tendency, not a
perfect separation: SIEVE also has ghost misses at many points where it wins.

## 3. The design: SIEVE-AD

Code: `libcachesim_patch/SieveAdaptive.c` (about 300 lines of C, registered
in cachesim as `sieve-ad`). Everything else is the same as SIEVE: one FIFO
list, one hand, one visited bit, and nothing moves on a hit.

1. **Ghost list** of evicted keys, the same size as the cache.
2. **Ghost re-entry (fixes Mode B):** if a missing object is found in the ghost
   list, it is inserted with its visited bit **already set**, so the hand skips
   it once. It has proven that it gets reused. (`mode=1`, called SIEVE-G, is
   only this rule.)
3. **Adaptive protection of new objects (fixes Mode A):** every window of
   4 × cache-size requests, measure what fraction of requests were ghost hits
   on never-hit objects. If it is above 10%, new objects get inserted with the
   visited bit set as well (a full pass of protection, like LRU gives). If it
   falls below 5%, go back to SIEVE's quick demotion. The gap between 10% and 5%
   is hysteresis, so it does not flip-flop on noise. (`mode=2`, called SIEVE-AD.)

Cost: one ghost FIFO (keys only) and two counters. Hits still do no list
operations and take no locks, so SIEVE's main advantage is kept.

## 4. Results (9 traces × 20 sizes, `results/eval_summary.txt`)

**Where SIEVE loses to LRU (22 points):**

| | Gap to LRU closed | Avg. fewer misses than SIEVE | Still loses to LRU at |
|---|---|---|---|
| **SIEVE-AD** | **71.5%** | **3.09%** | 13 |
| SIEVE-G | 62.6% | 2.83% | 13 |
| ARC | 95.8% | 2.63% | 8 |
| S3-FIFO | 14.8% | −0.27% | 11 |

**Against LRU everywhere (win / tie / lose, ±1% tie band):**

| SIEVE | SIEVE-AD | ARC | S3-FIFO |
|---|---|---|---|
| 91 / 67 / 22 | **108 / 59 / 13** | 94 / 73 / 13 | 111 / 58 / 11 |

Highlights:
* On cluster50 at the smallest cache, SIEVE-AD has **13.5% fewer misses than SIEVE**
  (79.8% vs 92.3% miss ratio) and **18% fewer than S3-FIFO** (97.7%).
* On cluster50 at 3–10%, where SIEVE lost to LRU, SIEVE-AD now matches LRU.
* Where SIEVE already won, SIEVE-AD is on average 0.2% better still. The fix
  costs almost nothing elsewhere.
* Most of the 13 remaining losses are tiny in absolute terms (e.g. cluster53
  at 60%: 2.89% vs 2.83%).

**Honest limitations (say these yourself before anyone asks):**
* **S3-FIFO is better on average** (+1.6% fewer misses than SIEVE across all
  points, vs +0.6% for SIEVE-AD). S3-FIFO has three queues; SIEVE-AD stays a
  single-queue SIEVE. Our claim is "fixes most of SIEVE's losses at almost no
  added complexity", not "best algorithm".
* **One regression:** cluster26 at 0.05%. Plain SIEVE had an unusually big win
  there (30.9% vs LRU's 48.1%), and SIEVE-AD lands at LRU's level (48.5%). We
  have not proven why. Our hypothesis is that, at exactly that size, plain SIEVE
  happens to keep a hot set pinned, and ghost re-entry lets returning objects
  displace it.
* Small losses against plain SIEVE (at most 2.6%) on wiki at 2–5% and
  cluster50 at 30–60%. SIEVE-AD still beats LRU at all of those points.
* Most of the gain comes from the ghost re-entry rule. The adaptive part only
  matters where Mode A happens (cluster50 at the smallest sizes).
* All sizes are counted in objects (every object has size 1), as in the
  original sweep.

Figures: `results/figures/eval_losing_traces.png` (the three losing traces),
`results/figures/eval_vs_lru_all.png` (all 9 traces, every algorithm relative
to LRU).

## 5. Reproduce

Inside WSL/Linux, with libCacheSim (commit 93529a1) at `~/sieve/libCacheSim`
and the traces in `~/sieve/traces`:

```bash
bash build.sh                                   # patch + build cachesim
bash diagnose.sh                                # step 1, about 3.5 h on 16 threads
NUM_THREADS=4 python3 run_eval.py --algos=ARC,S3-FIFO,SIEVE-G,SIEVE-AD   # step 2
```

Then, on any OS: `python collect.py`, `python analyze_diag.py`,
`python analyze_eval.py`. LRU and SIEVE numbers are taken from the original
sweep's `miss_ratios.csv`. Use 4 threads for the Meta and Wikipedia traces:
with 16 threads, S3-FIFO on meta_rnha ran out of memory with 11 GB of RAM.

## Files

| File | What it does |
|---|---|
| `libcachesim_patch/SieveAdaptive.c` | The algorithm (modes 0/1/2) and the diagnostic counters |
| `libcachesim_patch/apply.sh` | Registers it in libCacheSim (metadata struct, header, registry, CMake) |
| `build.sh` | Applies the patch and builds cachesim |
| `diagnose.sh`, `analyze_diag.py` | Step 1 |
| `run_eval.py`, `collect.py`, `analyze_eval.py` | Step 2 |
| `results/` | Raw output, CSVs, summaries, figures |
