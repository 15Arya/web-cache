"""
Cost-benefit of replacing LRU with SIEVE-AD, in a service provider's units.

For each trace and a "small" (1%) and "large" (10%) cache, as a fraction of
the trace's unique objects:
  RAM       cache bytes = C x (mean object size + 32 B metadata);
            ghost bytes = 0.5 x C x 16 B (SIEVE-AD's only extra memory)
  backend   misses per 1 billion requests, LRU vs SIEVE-AD, at EQUAL MEMORY:
            LRU gets the ghost's bytes as extra cache space (LRU-eq-r0.5-G16)
  bandwidth backend GB saved per 1 billion requests, approximated as saved
            requests x the trace's mean size per request (the simulator counts
            objects, not bytes, so this is an estimate)
  CPU       cache work per million requests, from the 16-thread benchmark
            (concurrent/results/bench_summary.txt, cluster53, cache 10%)

Input:  ../extension/tradeoff/results/{tradeoff_miss_ratios,obj_sizes}.csv
Output: cost_model.txt
"""
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
TR = HERE.parent / "extension" / "tradeoff" / "results"
META, GHOST_B, GHOST_R = 32, 16, 0.5
FRACS = {"1%": 0.01, "10%": 0.1}
REQ = 1e9  # per 1 billion requests
# measured, 16 threads (concurrent/README.md section 4): M cache ops/s
THROUGHPUT = {"LRU (sharded x16)": 10.8, "SIEVE-AD (sharded x16)": 28.4}
P99_US = {"LRU (sharded x16)": 19.8, "SIEVE-AD (sharded x16)": 3.1}


def human(b):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(b) < 1000 or unit == "TB":
            return f"{b:6.1f} {unit}"
        b /= 1000


def main():
    df = pd.read_csv(TR / "tradeoff_miss_ratios.csv")
    sizes = pd.read_csv(TR / "obj_sizes.csv").set_index("trace")
    wss = df.dropna(subset=["wss_objects"]).groupby("trace").wss_objects.max()
    t = df.pivot_table(index=["trace", "cache_frac"], columns="algo", values="miss_ratio")

    L = ["Replacing LRU with SIEVE-AD (ghost 0.5x): what a service provider gains and pays.",
         "Backend numbers are at EQUAL MEMORY: LRU is given the ghost's RAM as extra cache.",
         ""]
    hdr = (f"  {'trace':<11} {'cache':>5} {'cache size':>10} {'ghost':>9} {'ghost %':>8} "
           f"{'LRU misses':>11} {'AD misses':>10} {'saved':>7} {'backend req saved':>18} "
           f"{'backend bytes saved':>20}")
    L += ["Per 1 billion requests:", hdr]
    rows = []
    for tr in sorted(wss.index, key=lambda s: (s[:3] != "wik", s[:3] != "met", s)):
        s_obj = sizes.loc[tr, "mean_size_per_obj"]
        s_req = sizes.loc[tr, "mean_size_per_req"]
        for name, f in FRACS.items():
            if (tr, f) not in t.index:
                continue
            r = t.loc[(tr, f)]
            lru, ad = r["LRU-eq-r0.5-G16"], r["SIEVE-AD-r0.5"]
            c = wss[tr] * f
            ram = c * (s_obj + META)
            ghost = GHOST_R * c * GHOST_B
            saved = (lru - ad) * REQ
            rows.append((tr, name, lru, ad))
            L.append(f"  {tr:<11} {name:>5} {human(ram):>10} {human(ghost):>9} {ghost / ram:8.3%} "
                     f"{lru * REQ / 1e6:9.1f} M {ad * REQ / 1e6:8.1f} M {(lru - ad) / lru:+7.2%} "
                     f"{saved / 1e6:16.1f} M {human(saved * s_req):>20}")
    L.append("")
    L.append("  negative 'saved' = SIEVE-AD sends MORE requests to the backend than LRU.")
    L.append("  cache size: RAM for Twitter (in-memory key-value caches); for the Meta and")
    L.append("  Wikimedia CDN traces it is mostly flash/disk, where objects average 14-25 MB")
    L.append("  (Meta) and 23 KB (Wikimedia). The ghost holds only keys, so it stays in RAM.")
    L.append("")

    L.append("Cache CPU (measured, Twitter cluster53, cache 10%, 16 threads on 8 cores):")
    for k, v in THROUGHPUT.items():
        L.append(f"  {k:<24} {v:5.1f} M ops/s   {16 / v:5.2f} thread-seconds per 1M requests   "
                 f"p99 {P99_US[k]:4.1f} us")
    a, b = THROUGHPUT.values()
    L.append(f"  -> SIEVE-AD does the same cache work with {1 - a / b:.0%} less CPU than sharded LRU.")
    L.append("")

    out = HERE / "cost_model.txt"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
