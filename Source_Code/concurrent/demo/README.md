# End-to-end demo: SIEVE-AD inside a real caching proxy

The TA asked whether SIEVE-AD is useful in a real application, and what it
costs. A miss ratio from a simulator does not answer that. This demo puts the
Go cache from `../cache/` inside an HTTP caching proxy, sends it real Twitter
and Wikimedia traffic, and measures what an operator cares about:

- **how much load reaches the backend**;
- **what latency users see**;
- **how much memory the proxy uses**.

The wider adoption case is in [`../../adoption/README.md`](../../adoption/README.md).

## 1. Setup

```
loadgen ──HTTP──► proxy (:9000) ──on a miss──► origin (:9001)
 replays a real    cache: LRU / SIEVE /          sleeps 2 ms per request
 trace at          SIEVE-AD, 16 shards           (stands in for a DB or
 10K req/s         stores the bodies             remote service), returns
                                                 `size` bytes
```

* **origin** (`cmd/origin`): a slow backend. Each request waits 2 ms and then
  returns as many bytes as the trace says the object has.
* **proxy** (`cmd/proxy`): a caching reverse proxy.
  - A hit is served from memory.
  - A miss fetches from the origin, stores the body and inserts the key into the cache.
  - When the cache evicts a key, a callback (`SetOnEvict`) frees the body, so
    memory follows the algorithm's decisions.
  - Concurrent misses for the same key are merged into one origin fetch
    (singleflight, as real proxies do). See section 3 for why this matters.
* **loadgen** (`cmd/loadgen`): replays the trace's keys and sizes, with up to
  512 requests in flight.
  - It first sends 2M unmeasured requests to warm the cache.
  - It then sends 1M measured requests at a fixed **10,000 req/s, open loop**.
    Requests leave on schedule whatever the proxy does, as real users' would.
* **Scenarios.** Cache size is in objects; for Twitter it is a % of the
  window's unique objects.

  | Scenario | Why it was chosen |
  |---|---|
  | Twitter cluster50, cache 5% | SIEVE loses to LRU here; SIEVE-AD should fix it |
  | Twitter cluster53, cache 1% | SIEVE already beats LRU; can SIEVE-AD do better? |
  | Twitter cluster53, cache 15% | Big cache; no gain expected (control case) |
  | Wikimedia CDN, 40K objects | A web/CDN cache, the kind that runs LRU today |

  The Wikimedia window (`wiki_w`) is 4M requests taken from 40% into
  `wiki_2019t`; `prepare_demo.sh` extracts it.
* **Caches compared:** LRU, SIEVE, and SIEVE-AD with a ghost of 0.5× and of
  1.0× the cache. All are sharded 16 ways and hold the same number of objects.
* **Runs:**
  - 3 repetitions per Twitter configuration and 5 per Wikimedia configuration.
  - Each run takes about 3.5–4 minutes.
  - We report medians. All 56 runs had 0 errors.

## 2. Results (`results/demo_summary.txt`, `results/demo_results.png`)

![demo results](results/demo_results.png)

**Requests that reach the origin (backend load).** These are identical across
repetitions, to within 0.2%.

| | LRU | SIEVE | SIEVE-AD 0.5× | SIEVE-AD 1.0× |
|---|---|---|---|---|
| Wikimedia, 40K | 78.23% | 70.87% | **69.71%** | **69.66%** |
| cluster53, 1% | 16.78% | 15.98% | **15.73%** | **15.70%** |
| cluster50, 5% | 29.08% | 30.45% | 29.22% | 29.04% |
| cluster53, 15% | 5.48% | 5.63% | 5.59% | 5.59% |

These numbers **match the offline simulator to 3 digits.** For example,
Wikimedia offline gives 0.7823 / 0.7087 / 0.6971. So the simulation results
carry over to a real concurrent service.

**SIEVE-AD (ghost 0.5×) compared with LRU:**

| | origin requests | origin bytes | median latency | heap |
|---|---|---|---|---|
| Wikimedia | **−10.9%** | **−16.7%** | −3.9% | +14.2% |
| cluster53, 1% | **−6.3%** | **−7.9%** | −2.4% | +3.7% |
| cluster50, 5% | +0.5% | +7.7% | −3.2% | −5.3% |
| cluster53, 15% | +2.0% | −2.9% | +0.7% | −6.1% |

* **Wikimedia.** The web-cache case. SIEVE-AD sends 11% fewer requests and 17%
  fewer bytes to the origin than LRU, and 1.6% / 2.6% fewer than SIEVE.
* **cluster50.** SIEVE is 4.7% worse than LRU here. SIEVE-AD removes most of
  that gap and ties LRU on requests. Origin bytes are higher, because this
  cache counts objects and SIEVE-AD keeps smaller ones.
* **cluster53, 15%.** As expected, a big cache leaves little to gain.
* **A ghost of 0.5× gives the same result as 1.0×** in every scenario.

**Latency.**

* Median (p50) latency follows backend load: it is 2–4% lower with SIEVE-AD
  wherever it fetches less.
* Mean and p99 latency are noisy under WSL. Across repetitions, mean latency
  varies by up to 89% and p99 by up to 540%.
* **p99 spikes on Wikimedia: investigated, mostly the test machine.**

  In the first 5 repetitions, SIEVE-AD's p99 went above 13 ms in 5 of 10 runs,
  while LRU and SIEVE never did. In that schedule SIEVE-AD always ran 3rd and
  4th. We tested three explanations:

  1. **Long hand sweeps under the shard lock: ruled out.**
     - `cmd/lockprobe` replays the same requests through the same 16-shard caches.
     - SIEVE-AD's longest hand scan is 123–140 nodes. A 99.9th-percentile
       insert holds the lock for 3.7 µs, and the slowest for 0.5 ms (SIEVE:
       3.5 µs, 2.0 ms).
     - That is far too short to cause 15–66 ms tails.
  2. **Garbage-collection pauses: ruled out as SIEVE-AD-specific.**
     - With `GODEBUG=gctrace=1`, SIEVE-AD's worst stop-the-world pause was
       5–12 ms. LRU's was 4–19 ms.
     - SIEVE-AD runs fewer GCs (199–204 vs LRU's 258), because it misses less
       and so allocates fewer bodies.
  3. **Run order: partly confirmed.**
     - We ran the 4 caches in reverse order, 2 more repetitions
       (`results/demo_wiki_reversed.csv`).
     - LRU, now running last, spiked in both: 13.2 and 14.5 ms. SIEVE reached
       21.2 ms.
     - So LRU and SIEVE spike too; the machine (WSL2 on a laptop) produces these tails.

  Over all 7 runs per configuration, median p99 is:

  | | LRU | SIEVE | SIEVE-AD 1.0× | SIEVE-AD 0.5× |
  |---|---|---|---|---|
  | median p99 | 9.1 ms | 8.7 ms | 8.6 ms | 24.7 ms |

  A weak signal remains. SIEVE-AD runs exceed 13 ms more often: 8 of 14,
  against 3 of 14 for LRU and SIEVE (Fisher p = 0.06; Mann-Whitney on p99,
  p = 0.03). Because the cache's own lock times and the GC are both ruled out,
  we cannot attribute it on this machine. Settling it needs longer runs on a
  bare Linux server.

  Median latency is not affected: SIEVE-AD's is 4–6% lower than LRU's. A
  production canary should still watch p99 (see `../../adoption/README.md`).

**Memory (Go heap after GC).**

* The heap differs by −6% to +14% between policies.
* This is **not** the ghost: 20K ghost keys take well under 1 MB.
* The caches count *objects*, not bytes, so each policy keeps a different set
  of objects with different sizes. Byte-limited caches are evaluated by
  simulation in `../../extension/tradeoff/run_bytes.py`.

## 3. The request-coalescing lesson

The first run (`results/demo_no_touch.csv`) showed SIEVE doing much worse in
the proxy than in the simulator: 39% origin fetches on cluster50, against
30.5% offline.

**Cause.**

- While one request fetches a missing object, other requests for that key wait
  and share the result.
- Those waiting requests never call the cache, so SIEVE never sets the
  object's *visited* bit, even though the object was just requested several
  times.
- SIEVE then evicts it as if it were unpopular. LRU is unaffected, because
  inserting an object already puts it at the head of the queue.

**Fix.** Use the proxy flag `-touch-waiters`, which `run_demo.sh` turns on by
default. After a fetch that other requests waited on, the proxy calls
`Get(key)` once, so the cache sees the object as hit.

- SIEVE on a 300K-request cluster50 test: 32.8% → 28.6%.
- With the fix, every scenario matches the simulator.

Any real integration of SIEVE or SIEVE-AD behind a coalescing layer, such as a
CDN, needs this one line.

## 4. Caveats

* **Absolute latencies are inflated by WSL2.**
  - An idle cache hit over loopback takes about 0.64 ms.
  - An origin fetch takes about 3.1 ms instead of 2 ms, because sleeps overshoot.
  - The inflation affects every algorithm equally, so comparisons still hold.
* **The origin is simulated.** A real backend gets *slower* under more load.
  That would make SIEVE-AD's lower backend load matter more than shown here.
* **Hit/miss counts in the proxy include merged requests.** Read the
  "origin fetch %" column instead: it counts only requests that actually went
  to the backend.

## 5. Verdict for a real deployment

* **What you gain.** On a web/CDN workload, 11% fewer origin requests and 17%
  less origin bandwidth than LRU, at the same object count. It also fixes
  SIEVE's weak cases (cluster50) without losing its wins.
* **What it costs.**
  - A ghost of keys: 0.5× is enough, and it is a tiny fraction of memory when
    objects are KB-sized.
  - The cache CPU is lower than sharded LRU's (`../README.md`).
  - A weak p99 tail signal on Wikimedia. The cache's lock and the GC are ruled
    out, and LRU and SIEVE spike on this machine too; it is unresolved (section 2).
* **When it is worth it.** When backend requests or bandwidth cost money (a
  database, a cross-region fetch, CDN egress) and the cache is small compared
  with the working set.

## 6. Reproduce (inside WSL/Linux)

```bash
bash demo/prepare_demo.sh        # build bin/, extract keys + sizes (cluster50/53, wiki window)
bash demo/run_demo.sh            # 48 runs, ~3 hours; resumable (skips finished rows)
REPS=5 ONLY=wiki bash demo/run_demo.sh   # the 2 extra Wikimedia repetitions
```

Then run `python demo/analyze_demo.py` on any OS. It writes
`results/demo_summary.txt` and `results/demo_results.png`. The raw rows are in
`results/demo.csv`.
