# Adopting SIEVE-AD in a real cache: is it worth it?

This answers the TA's three questions:

1. Is the extension useful in the real world?
2. What does it cost, and is that cost reasonable?
3. Doesn't a ghost as large as the cache double the storage?

Short answer: a service provider running an LRU cache can swap in SIEVE-AD with a
one-line code change. On web/CDN workloads it cuts backend traffic by 11–18%
at the **same memory** and uses less CPU. The ghost costs 0.03% of the cache's
memory on CDN traces, not 2×. The cases where it loses are known and small, and
one of them (tiny-object key-value caches) is easy to spot in advance.

## 1. Who would switch

Most deployed caches evict with LRU or FIFO:

- the SIEVE paper (NSDI'24) lists Apache Traffic Server, Varnish, Nginx, Redis
  and groupcache;
- memcached uses a segmented LRU.

The SIEVE authors showed SIEVE can be added to production libraries in under
20 lines on average. SIEVE-AD keeps SIEVE's structure: one queue, one hand and
one visited bit, plus a small ghost list of keys.

Sources:
- [SIEVE paper](https://www.usenix.org/conference/nsdi24/presentation/zhang-yazhuo) ([PDF](https://www.pdl.cmu.edu/PDL-FTP/Storage/nsdi24-SIEVE.pdf))
- [memcached's modern LRU](https://memcached.org/blog/modern-lru/)

## 2. It is implementable: a drop-in replacement

`../concurrent/dropin/lru` is SIEVE-AD with **exactly the API of groupcache's
`lru` package** (`New`, `Add`, `Get`, `Remove`, `RemoveOldest`, `Len`, `Clear`,
`MaxEntries`, `OnEvicted`).

- **Switching is one line.** Change the import path; the rest of the code stays the same.
- **Size:** 166 lines of Go, excluding comments.
- **Tests:**
  - groupcache's own LRU tests pass unchanged.
  - Extra tests cover the visited bit, ghost hits and hand movement.
  - One test replays 3M real Twitter requests. It confirms the package gives
    the same miss ratio as the validated SIEVE-AD simulator.
- **Concurrent version:** `../concurrent` is a sharded, thread-safe cache, and
  it runs inside a real HTTP caching proxy (section 5).

Operational knobs: `GhostRatio` (default 0.5). Rolling back means switching
the import or flag back.

## 3. Benefit, at equal memory

**How the comparison is fair.** LRU is always given SIEVE-AD's ghost memory
as extra cache space ("LRU-eq"). Any win therefore comes from better
decisions, not from more memory. "Saved" means fewer requests (or bytes) sent
to the backend. A tie means the difference is within ±1%.

### 3a. Object-count caches (key-value stores)

9 real traces × 20 cache sizes. Ghost ratio 0.5, 16 B per ghost entry. Source:
`../extension/tradeoff/results/vs_lru_summary.txt`.

| | win / tie / loss | mean | median | worst | best |
|---|---|---|---|---|---|
| SIEVE-AD vs LRU-eq | 94 / 70 / 16 | +2.6% | +1.4% | −9.4% | +20.8% |

Every loss over 1% is on a Twitter trace. CDN traces never lose more than 0.22%.

### 3b. Byte-limited caches (web caches, CDNs, proxies)

Real web caches limit by bytes, not object count. These runs use real object
sizes, with cache = 0.05%–40% of the working set in bytes. Source:
`../extension/tradeoff/results/bytes_summary.txt`, figure
`../extension/tradeoff/results/figures/bytes_vs_lru.png`.

| SIEVE-AD vs LRU-eq | backend requests (mean, W/T/L) | backend bytes (mean, W/T/L) |
|---|---|---|
| Wikimedia CDN | **+11.6%**, 10/0/0 (worst +5.8%) | **+14.9%**, 10/0/0 (worst +7.4%) |
| Meta CDN | −1.2%, 0/16/14 (worst −4.9%) | −0.3%, 0/27/3 (worst −3.3%) |
| Twitter | +2.9%, 27/19/4 (worst −9.8%) | +2.2%, 23/20/7 (worst −8.3%) |
| all 90 points | +2.5%, 37/35/18 | +2.7%, 33/47/10 |

**On Meta CDN, any SIEVE-family policy is slightly worse than LRU.** Plain
SIEVE loses 1.9% there, and SIEVE-AD's adaptive rule recovers part of that
(+0.6% vs SIEVE). For bandwidth, which is what a CDN pays for, SIEVE-AD and
LRU are effectively tied on Meta.

### 3c. In money terms (per 1 billion requests, from `cost_model.txt`)

| trace, cache | backend requests saved | backend bytes saved |
|---|---|---|
| Wikimedia, 1% (4.3 GB cache) | 81.9 M (15.5%) | ~2.7 TB |
| Wikimedia, 10% | 40.7 M (18.2%) | ~1.4 TB |
| Twitter cluster53, 1% | 10.3 M (7.0%) | ~72 GB |
| Twitter cluster50, 10% | −0.9 M (−0.5%) | −17 GB |

Bytes saved are estimated as requests saved × mean size per request.

## 4. Cost: is it reasonable?

**Memory (the TA's "doubling" concern).** The ghost stores only keys (about
16 B each), never values. At ghost ratio 0.5 it has half as many entries as
the cache. Its size relative to the cache depends on how big cached objects
are:

| workload | mean object | ghost as % of cache memory |
|---|---|---|
| Wikimedia CDN | 23 KB | 0.034% (1.5 MB for a 4.3 GB cache) |
| Meta CDN | 14–25 MB | ~0.000% |
| Twitter cluster50 / 53 | — | 0.05% / 0.5% |
| Twitter cluster45 / 10 (tiny values) | tens of bytes | 10.6% / 14.8% |

All the benefit numbers above already charge this memory to SIEVE-AD.

**CPU.** Measured on 16 threads, Twitter cluster53, cache 10%:

| | throughput | thread-seconds per 1M requests | p99 latency |
|---|---|---|---|
| LRU, 16 shards | 10.8 M ops/s | 1.48 | 19.8 µs |
| SIEVE-AD, 16 shards | 28.4 M ops/s | 0.56 | 3.1 µs |

That is **62% less CPU**. A hit only sets a bit; it never moves the entry or
takes a list lock, as LRU must.

**Latency.**

- Median latency is 2–4% lower wherever SIEVE-AD fetches less (section 5).
- **p99 tail spikes on Wikimedia: investigated.** Some SIEVE-AD runs reached
  15–75 ms, against a typical 8–9 ms.
  - **The cache is not the cause.** An insert holds its shard lock for at most
    0.5 ms (3.7 µs at the 99.9th percentile), and the hand never scans more
    than 140 nodes.
  - **The GC is not worse.** SIEVE-AD's GC pauses are no longer than LRU's,
    and it runs fewer GCs.
  - **The test machine spikes for every policy.** With the run order
    reversed, LRU and SIEVE also reached 13–21 ms.
  - **A weak difference remains.** SIEVE-AD exceeded 13 ms in 8 of 14 runs,
    against 3 of 14 for LRU and SIEVE (p ≈ 0.03–0.06). That can't be settled
    on a laptop under WSL.
  - Watch p99 in the canary.

**Losses.** These are where SIEVE-AD sends more requests to the backend:

- small Twitter caches, worst −9.4% to −9.8%, at the smallest cache sizes;
- Meta CDN in byte mode, about −1% in requests (bytes tied).

## 5. End-to-end proof: a real caching proxy

`../concurrent/demo` puts the policies inside an HTTP caching proxy:

- a load generator replays real traces;
- the proxy has 16 shards;
- the origin adds 2 ms per fetch.

Results come from `demo/results/demo_summary.txt`: medians of 3 Twitter and
5 Wikimedia runs, 1M measured requests each, 0 errors.

| scenario | origin requests vs LRU | origin bytes vs LRU | median latency vs LRU |
|---|---|---|---|
| Wikimedia CDN, 40K objects | **−10.9%** | **−16.7%** | −3.9% |
| Twitter c53, cache 1% | −6.3% | −7.9% | −2.4% |
| Twitter c50, cache 5% | +0.5% | +7.7% | −3.2% |
| Twitter c53, cache 15% | +2.0% | −2.9% | +0.7% |

The proxy's miss ratios match the offline simulator to 3 digits; for example,
Wikimedia LRU / SIEVE / SIEVE-AD = 78.2 / 70.9 / 69.7%. So the simulation
results carry over to a real service.

**Lesson for implementers: request coalescing.** Proxies merge concurrent
misses for the same key into one origin fetch. The merged requests never
touched the cache, so SIEVE never saw that the object was popular. Its miss
ratio rose from 28.6% to 32.8% on one trace.

The fix is the proxy flag `-touch-waiters`: after a fetch that others waited
on, mark the new object as hit once. Any production integration of SIEVE or
SIEVE-AD behind a coalescing layer needs this one line.

## 6. Which providers benefit, and how to tell from your own logs

SIEVE-AD does not help every provider. To find out who it helps, we measured
simple statistics of each trace that any provider can compute from a request
log, and compared them with SIEVE-AD's gain.

- **Tools:** `../concurrent/cmd/tracestats` and
  `../extension/tradeoff/trace_stats.sh`.
- **Analysis:** `../extension/tradeoff/analyze_predictors.py`.
- **Results:** `../extension/tradeoff/results/predictors_summary.txt` and
  `../extension/tradeoff/results/figures/predictors.png`.

### What we found

1. **SIEVE-AD's gain follows SIEVE's gain.**
   - The two correlate strongly (Spearman 0.91 in object-count caches, 0.85 in
     byte-limited ones). SIEVE-AD wins where SIEVE's idea, evicting new
     objects quickly unless they are reused, fits the traffic.
   - Its adaptive rule is a partial safety net. Of the 22 points where SIEVE
     loses more than 1% to LRU, SIEVE-AD repairs 9 and still loses at 13.

2. **The best single guide is the share of objects requested only once**
   ("one-hit wonders", OHW). In object-count caches:

   | OHW | traces | win / tie / loss | mean gain | worst |
   |---|---|---|---|---|
   | above 30% | Wikimedia, Meta ×3, cluster45 | **72 / 26 / 2** | +3.7% | **−1.1%** |
   | below 30% | cluster10, 26, 50, 53 | 22 / 44 / 14 | +1.2% | −9.4% |

   - Many one-hit objects is exactly what SIEVE exploits: it throws them out
     quickly, which keeps space for reused objects.
   - With few one-hit objects, the outcome depends on details. All the large
     losses are in this group.

3. **In byte-limited caches, also check object size by popularity.**
   - Meta is a win in object-count caches but a loss in byte-limited ones.
   - The reason is size. In Meta, objects requested 10+ times are 4–16× larger
     than one-hit objects (in Wikimedia, 1.5×). Evicting a small one-hit
     object frees little space, so SIEVE's advantage disappears once space is
     counted in bytes.

   | trace (OHW > 30%) | popular size / one-hit size | gain, object caches | gain, byte caches |
   |---|---|---|---|
   | cluster45 | 1.1 | +0.7% | +1.8% |
   | Wikimedia | 1.5 | +11.7% | **+11.6%** |
   | Meta reag | 4.1 | +1.5% | −0.8% |
   | Meta rprn | 4.1 | +2.6% | −0.8% |
   | Meta rnha | 15.6 | +2.2% | **−2.1%** |

4. **Cache size matters.**
   - The largest and safest gains come when LRU's miss ratio is 10–30%:
     12 wins, 10 ties and 0 losses, with a mean gain of +5.8%.
   - Very large caches (LRU miss ratio < 10%) gain about nothing, with
     occasional losses.
   - Very small caches (> 70%) include the worst losses.

5. **No single number predicts win or loss on an unseen trace.**
   - A small decision rule trained on 8 traces and tested on the 9th scores
     52%, no better than always guessing the most common outcome.
   - With 9 traces from 3 providers there is too little variety to learn a
     reliable formula.
   - The checks below are therefore a screen, not a guarantee.

### Decision guide for a provider

1. Compute the OHW share and object sizes from a day of logs (one pass,
   minutes even for 200M requests).
2. Decide:

   | your traffic | expectation | action |
   |---|---|---|
   | OHW > 30% and popular objects about as large as one-hit ones (≤ ~2×) | Wikimedia-like: likely large win | **Switch** (after the shadow test) |
   | OHW > 30%, object-count cache (e.g. memcached-style slots) | Small, safe win (worst −1.1% in our data) | Switch |
   | OHW > 30%, byte-limited, popular objects ≥ 4× larger | Meta-like: about −1 to −2% in requests | **Don't switch** |
   | OHW < 30% | Anything from −9% to +20% | **Shadow-test first**; decide only on the replay |
   | Tiny values (tens of bytes) | ~0 gain; ghost is 10–15% of memory | Don't switch |
   | Cache already holds almost everything (LRU miss < 10%) | ~0 gain | Switch only for the CPU savings |

3. In every case, the deciding test is replaying your own logs (section 7,
   step 1). It is cheap: our largest trace, 208M requests, takes about
   9 minutes per policy on a laptop.

## 7. Rollout plan for a provider

1. **Shadow.** Replay a day of logged requests through libCacheSim, or the
   drop-in package, at the production cache size. Compare against LRU at equal
   memory, as in section 3.
2. **Canary.** Run SIEVE-AD on a few cache nodes and route a share of traffic
   to them. Watch the origin fetch ratio, origin bytes, p99 latency and heap
   size.
3. **Roll out or roll back.** The policy is a config or import switch, so
   rolling back is a redeploy. As with any cache restart, a node starts cold
   and warms up again.

## 8. Limitations (stated honestly)

- **Small test setup.** Everything ran on one laptop under WSL. The proxy demo
  uses loopback HTTP and an artificial 2 ms origin.
- **The demo cache counts objects, not bytes.** The byte-limited case is
  covered by simulation (section 3b) only.
- **Byte savings in section 3c are estimates.** Section 3b measures them directly.
- **The Wikimedia p99 difference (section 4) is unresolved.** The cache's
  lock and the GC are ruled out. Longer runs on a bare Linux server would
  settle whether any of it is real.
- **Limited data.** 9 traces from 3 sources. The results are strongest for
  Wikimedia-like web traffic and mixed for the rest.
- **The size explanation for Meta rests on few traces.** It covers 5 traces
  with many one-hit objects, 3 of them from Meta. It fits all 5, but more
  providers' traces are needed to confirm it.
