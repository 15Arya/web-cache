# Is SIEVE-AD worth its cost? (trade-off study)

The TA's feedback was that the extension must justify its cost: SIEVE-AD keeps a
ghost list as long as the cache, which looks like doubling the storage. This
folder measures that cost and answers whether the gain is worth it.

## 1. What the ghost list actually costs

The ghost list stores **keys only, not data**. A cached object costs its value
plus metadata; a ghost entry costs only a key and a hash slot. Memory model
used here (bytes):

| | Cost per entry |
|---|---|
| Cached object | mean object size + 32 (8 key, 16 list prev/next, 8 hash slot) |
| Ghost entry | 16 (8 key in a ring buffer, 8 hash slot); 32 as a pessimistic case |

Mean object sizes were measured from the traces (`objsize.c`, `obj_sizes.sh` →
`results/obj_sizes.csv`). Ghost memory as a share of cache memory, at the
original ghost size (1.0 × cache):

| Trace | Mean object | Ghost = 1.0 × cache |
|---|---|---|
| cluster10 | 22 B | **29.6%** |
| cluster45 | 43 B | **21.2%** |
| cluster26 | 129 B | **10.0%** |
| cluster53 | 1.5 KB | 1.1% |
| wiki_2019t | 23 KB | 0.07% |
| cluster50 | 16 KB | 0.10% |
| meta_* (CDN) | 15–25 MB | ~0% |

**So the TA is partly right.** It is never "double the storage", but for small
key-value objects (Twitter clusters 10/45/26) a full-size ghost adds 10–30%
memory. For CDN and web objects it is free.

## 2. Experiment A: how big does the ghost need to be?

SIEVE-AD with ghost-ratio 0.05, 0.1, 0.25, 0.5, 1.0 × cache size, at the same
9 traces × 20 cache sizes (`run_tradeoff.py --phase=ghost`).

| Ghost size | Misses saved vs SIEVE (all 180 pts) | Misses saved where SIEVE loses to LRU (22 pts) | Gap to LRU closed |
|---|---|---|---|
| 0.05 | +0.33% | +1.48% | 34.0% |
| 0.10 | +0.39% | +1.94% | 44.6% |
| 0.25 | +0.40% | +2.50% | 57.0% |
| **0.50** | **+0.57%** | **+3.02%** | **69.2%** |
| 1.00 (original) | +0.60% | +3.09% | 71.5% |

Figure: `results/figures/tradeoff_ghost_size.png`.
**Half the ghost keeps ~97% of the benefit.** Below 0.25 the gain falls off
steadily, because a shorter ghost "remembers" fewer evictions, so the adaptive
rule sees fewer mistakes and protects fewer objects.

## 3. Experiment B: equal memory (the fair comparison)

The fair question is not "is SIEVE-AD better than SIEVE?" but "is SIEVE-AD better
than SIEVE **given the same bytes**?". For each ghost size r, plain SIEVE gets
the ghost's memory as extra cache space: size C × (1 + r·G / (S + M))
(`run_tradeoff.py --phase=eq`).

| Ghost size | SIEVE-AD vs equal-memory SIEVE, all pts | …where SIEVE loses to LRU | Points better / tie / worse |
|---|---|---|---|
| 0.05 | +0.30% | +1.44% | 17 / 162 / 1 |
| 0.10 | +0.35% | +1.89% | 21 / 158 / 1 |
| 0.25 | +0.29% | +2.42% | 32 / 147 / 1 |
| **0.50** | **+0.35%** | **+2.84%** | 45 / 130 / 5 |
| 1.00 | +0.18% | +2.79% | 48 / 116 / 16 |
| 1.00, 32 B ghost entries | **−0.29%** | +2.48% | 45 / 108 / 27 |

Figure: `results/figures/tradeoff_equal_memory.png` (per trace).

What this shows:

* **Spending memory on the ghost beats spending it on cache.** Giving SIEVE the
  ghost's bytes as cache helps it by only +0.02% to +0.33%. The same bytes used as
  a ghost save +0.3% overall and ~2–3% where SIEVE is weak.
* **The original 1.0 × ghost is too big.** At equal memory it is the worst setting
  that still wins, and with 32-byte ghost entries it loses overall. The losses
  are on the small-object traces, where the ghost is expensive.
* **0.25–0.5 × is the sweet spot**: nearly all the benefit, and the ghost costs
  at most 5–15% extra memory on the tiniest objects and ~0% elsewhere.

Per trace, at equal memory (ghost 0.25 ×): cluster50 +2.8%, CDN/Wiki +0.4–0.8%,
cluster53 +0.7%, cluster45 −0.2%, **cluster26 −3.0%** (SIEVE-AD already regresses
on cluster26 at the same cache size; this is a known weakness, not caused by the
memory accounting).

## 4. The other cost: throughput (from v3)

In the Go concurrent cache (v3), SIEVE-AD runs at 0.5–0.75 × SIEVE's
throughput (cluster53, 16 threads: 28.4 vs 38.1 million ops/s). Extra work is on
**misses only** (ghost lookup and insert); hits are unchanged and still lock-free.

Whether that matters: an illustrative calculation, not a measurement. A miss
usually goes to a backend (database, origin server) costing ~1 ms. At a 10% miss
ratio, saving 3% of misses removes 0.3% of requests from the backend, which is
about 3 µs saved per request on average. The extra in-cache cost is tens of
nanoseconds per miss. Even at 28 Mops/s, the cache is very unlikely to be the
bottleneck compared with the network stack. The trade-off favours SIEVE-AD
**when misses are expensive**. It does not when the cache is purely CPU-bound with
a cheap backend.

## 5. Verdict: advantages, disadvantages, when to use

**Advantages**
* Fixes most of SIEVE's weakness: closes 57–71% of the gap to LRU on the traces
  where SIEVE loses, and wins against LRU at 104–108 of 180 points (SIEVE: 91).
* Still worth it at equal memory, provided the ghost is 0.25–0.5 × the cache.
* Keeps SIEVE's key property: hits do no list work and take no lock.

**Disadvantages**
* Small average gain over SIEVE (+0.3–0.6%). Most of the value is concentrated on
  the workloads where SIEVE is weak.
* Memory: 10–30% extra on tiny key-value objects with a full-size ghost (5–15% at
  0.5 ×); negligible for objects ≥ 1 KB.
* Throughput on misses: 0.5–0.75 × SIEVE in our concurrent implementation.
* Regresses on cluster26 (−3% at equal memory). S3-FIFO, which also uses a
  ghost, is still better on average.

**When to use it**
* Use SIEVE-AD (ghost 0.25–0.5 ×) for objects of roughly 1 KB and up (CDN, web,
  blob caches), and wherever a miss costs a backend round-trip.
* Keep plain SIEVE for tiny key-value objects under tight memory, or for CPU-bound
  caches where the backend is cheap.
* **Recommended change:** default ghost-ratio 1.0 → 0.5.

## Reproduce

Inside WSL, after `../build.sh`:

```bash
bash obj_sizes.sh                          # results/obj_sizes.csv
python3 run_tradeoff.py --phase=ghost      # ~2 h; big traces use 4 threads
python3 run_tradeoff.py --phase=eq         # ~2 h
```

Then on any OS with pandas and matplotlib: `python analyze_tradeoff.py`
(→ `results/tradeoff_summary.txt`, `results/figures/tradeoff_*.png`).
`python analyze_tradeoff.py cluster` restricts the analysis to the Twitter traces.
