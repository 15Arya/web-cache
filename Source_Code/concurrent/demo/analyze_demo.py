"""
End-to-end demo analysis: what each eviction policy means for a real caching
proxy (backend load, backend bandwidth, user latency, memory).

Input:  demo/results/demo.csv (run_demo.sh)
Output: demo/results/demo_summary.txt, demo/results/demo_*.png
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
ORDER = ["LRU", "SIEVE", "SIEVE-AD g0.5", "SIEVE-AD g1.0"]
COLORS = {"LRU": "#6c757d", "SIEVE": "#3a7dc1", "SIEVE-AD g0.5": "#d1495b",
          "SIEVE-AD g1.0": "#e9a23b"}
SCEN = {"cluster50-5pct": "Twitter c50\ncache 5%",
        "cluster53-1pct": "Twitter c53\ncache 1%",
        "cluster53-15pct": "Twitter c53\ncache 15%",
        "wiki-40k": "Wikimedia CDN\n40K objects"}
METRICS = ["origin_fetch_ratio", "origin_mb", "mean_us", "p50_us", "p99_us", "p999_us",
           "heap_mb", "rps"]


def load():
    d = pd.read_csv(RES / "demo.csv")
    d[["scenario", "rep"]] = d.scenario.str.split("#r", expand=True)
    base = d.algo.str.replace("-sh16", "", regex=False)
    d["cfg"] = np.where(base == "SIEVE-AD", base + " g" + d.ghost.map("{:.1f}".format), base)
    return d


def main():
    d = load()
    if (d.errors > 0).any():
        print("WARNING: some runs had HTTP errors:\n", d[d.errors > 0])
    med = d.groupby(["scenario", "cfg"])[METRICS].median()
    spread = d.groupby(["scenario", "cfg"])[["mean_us", "p99_us", "origin_fetch_ratio"]].agg(
        lambda x: (x.max() - x.min()) / x.median())
    nrep = d.groupby(["scenario", "cfg"]).size()

    L = ["End-to-end demo: loadgen -> caching proxy (16 shards) -> origin (2 ms per fetch)",
         "Fixed load, open loop; medians over repetitions "
         f"({nrep.min()}-{nrep.max()} per configuration).", ""]
    for s in [x for x in SCEN if x in med.index.get_level_values(0)]:
        m = med.loc[s].reindex([c for c in ORDER if c in med.loc[s].index])
        L.append(f"== {SCEN[s].replace(chr(10), ' ')}")
        L.append(f"  {'cache':<14} {'origin fetch %':>14} {'origin MB':>10} {'mean ms':>8} "
                 f"{'p50 ms':>7} {'p99 ms':>7} {'p99.9 ms':>8} {'heap MB':>8}")
        for c, r in m.iterrows():
            L.append(f"  {c:<14} {r.origin_fetch_ratio * 100:14.2f} {r.origin_mb:10.0f} "
                     f"{r.mean_us / 1e3:8.3f} {r.p50_us / 1e3:7.3f} {r.p99_us / 1e3:7.3f} "
                     f"{r.p999_us / 1e3:8.3f} {r.heap_mb:8.1f}")
        for ref in ("LRU", "SIEVE"):
            if ref not in m.index:
                continue
            sv = m.loc[ref]
            L.append(f"  change vs {ref}:")
            for c, r in m.drop(index=ref).iterrows():
                f = lambda k: (r[k] / sv[k] - 1) * 100
                L.append(f"  {c:<14} origin fetches {f('origin_fetch_ratio'):+6.1f}%  "
                         f"origin bytes {f('origin_mb'):+6.1f}%  p50 latency {f('p50_us'):+6.1f}%  "
                         f"mean {f('mean_us'):+6.1f}%  p99 {f('p99_us'):+6.1f}%  heap {f('heap_mb'):+6.1f}%")
        sp = spread.loc[s]
        L.append(f"  run-to-run spread (max-min)/median: mean latency up to {sp.mean_us.max():.0%}, "
                 f"p99 up to {sp.p99_us.max():.0%}, origin fetches up to {sp.origin_fetch_ratio.max():.1%}")
        L.append("")
    out = "\n".join(L) + "\n"
    (RES / "demo_summary.txt").write_text(out, encoding="utf-8")
    print(out)

    # figure: origin requests, origin bytes relative to LRU, median latency
    scen = [x for x in SCEN if x in med.index.get_level_values(0)]
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.3))
    panels = [("origin_fetch_ratio", "requests sent to origin (%)", lambda s, v: v * 100, ORDER),
              ("origin_mb", "origin bytes vs LRU (%)",
               lambda s, v: (v / med.loc[(s, "LRU"), "origin_mb"] - 1) * 100,
               [c for c in ORDER if c != "LRU"]),
              ("p50_us", "median latency (ms)", lambda s, v: v / 1e3, ORDER)]
    for ax, (k, lab, tf, cfgs) in zip(axes, panels):
        w = 0.8 / len(cfgs)
        for i, c in enumerate(cfgs):
            vals = [tf(s, med.loc[(s, c), k]) if (s, c) in med.index else np.nan for s in scen]
            ax.bar(np.arange(len(scen)) + i * w - 0.4 + w / 2, vals, w, color=COLORS[c], label=c)
        ax.set_xticks(range(len(scen)), [SCEN[s] for s in scen], fontsize=8)
        ax.set_ylabel(lab)
        ax.axhline(0, color="black", lw=0.6)
        ax.grid(axis="y", alpha=0.25)
    axes[0].legend(frameon=False, fontsize=8)
    fig.suptitle("Caching proxy on real Twitter and Wikimedia traces: backend load and user latency")
    fig.tight_layout()
    fig.savefig(RES / "demo_results.png", dpi=150)


if __name__ == "__main__":
    main()
