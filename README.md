# SIEVE-AD: A Better Web Cache

Testing the SIEVE cache eviction algorithm, fixing the cases where it loses to LRU, and running the fix inside a real caching proxy.

**Authors:** Aryan Rana and Soham Malvadkar, IIT Delhi  
**Course:** Advanced Computer Networks (COL724/COL7524), final project

**Full report:** [Report.pdf](Report/Report.pdf)  
**Slides:** [SIEVE_Final_Presentation.pptx](PPT/SIEVE_Final_Presentation.pptx)  
**Code guide:** [Source_Code/README.md](Source_Code/README.md)

## The question

A web cache has limited space, so it must keep choosing which object to remove. [SIEVE](https://www.usenix.org/conference/nsdi24/presentation/zhang-yazhuo) (NSDI 2024) does this with one queue, one bit per object and a moving pointer, and beats the widely used LRU on most workloads. We ask:

> Does SIEVE beat LRU at every cache size? If not, can we fix it cheaply?

## What we did

1. **Tested SIEVE.** We ran 720 simulations: 9 real traces from Twitter, Meta and Wikimedia, 4 algorithms and 20 cache sizes.
2. **Found why it loses.** SIEVE sometimes removes new objects too quickly, and sometimes forgets objects that were useful before.
3. **Built SIEVE-AD.** It adds two things to SIEVE:
   - a **ghost list**, which remembers the keys of recently removed objects and protects them if they come back;
   - an **adaptive rule**, which protects new objects when too many are being removed early.
4. **Tested it in a real program.** We wrote a thread-safe cache in Go and put it inside an HTTP caching proxy.

## Main results

- **SIEVE does not always win:** against LRU it has 91 wins, 67 ties and 22 losses over 180 test points.
- **SIEVE-AD fixes much of this:** it closes 71.5% of the gap to LRU at those 22 points, and losses drop from 22 to 13.
- **Less load on the origin server:** on Wikimedia traffic, the proxy sent 10.9% fewer requests and 16.7% fewer bytes than with LRU.
- **Faster than LRU:** 2.6× the throughput of LRU at 16 threads, with both caches split into 16 shards.
- **Low memory cost:** the ghost list stores only keys. On Wikimedia it needs about 0.03% of the cache's memory.

![Caching proxy results on Twitter and Wikimedia traces](Source_Code/concurrent/demo/results/demo_results.png)

*g0.5 and g1.0 are the ghost list size compared with the cache size. Lower is better in all three charts.*

## Limits

- SIEVE-AD does not help everywhere. It still loses on some small Twitter caches, and is slightly worse than LRU on Meta traffic when the cache is limited by bytes.
- When cached values are very small, the ghost list can take 10–15% of the cache's memory.
- Everything ran on one laptop, and the proxy used a simulated origin server with a 2 ms delay.

## What is in this repo

| Folder | Contents |
|---|---|
| [`Report/`](Report) | Final report |
| [`PPT/`](PPT) | Final presentation |
| [`Source_Code/experiments/`](Source_Code/experiments) | The 720 simulations and their analysis (Python) |
| [`Source_Code/extension/`](Source_Code/extension) | SIEVE-AD in C, the diagnosis and the memory cost study |
| [`Source_Code/concurrent/`](Source_Code/concurrent) | Go cache, benchmark and caching proxy |
| [`Source_Code/adoption/`](Source_Code/adoption) | Who should switch from LRU, and what it would save |

## Try it

**See how the algorithms work:** download [`Source_Code/sieve_lab.html`](Source_Code/sieve_lab.html) and open it in a browser. It steps through FIFO, LRU, CLOCK and SIEVE.

**Redo the main analysis from our saved results** (Python 3.9+):

```bash
git clone https://github.com/15Arya/web-cache.git
cd web-cache/Source_Code
python3 -m venv .venv && source .venv/bin/activate
pip install -r experiments/requirements.txt
cd experiments && python analyze.py
```

Running everything again needs Linux or WSL and about 4.8 GB of traces. The steps are in the [code guide](Source_Code/README.md).

## Credits

- **SIEVE:** Zhang et al., "SIEVE is Simpler than LRU: an Efficient Turn-Key Eviction Algorithm for Web Caches", NSDI 2024.
- **Simulator:** [libCacheSim](https://github.com/1a1a11a/libCacheSim).
- **Traces:** Twitter, Meta and Wikimedia, from the [cache dataset](https://github.com/cacheMon/cache_dataset) collection.
