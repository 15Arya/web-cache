"""
Byte-limited caches (run_bytes.py): SIEVE-AD vs LRU at equal memory, on
request miss ratio (backend load) and byte miss ratio (backend bandwidth).

Output: results/bytes_summary.txt, results/figures/bytes_vs_lru.png
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
TIE = 0.01
DATASET = {"cluster": "Twitter", "meta_": "Meta CDN", "wiki_": "Wikimedia CDN"}


def main():
    d = pd.read_csv(RES / "bytes_miss_ratios.csv")
    d["dataset"] = d.trace.map(lambda s: next(v for k, v in DATASET.items() if s.startswith(k)))
    L = [f"Byte-limited caches: {d.trace.nunique()} traces x {d.cache_frac.nunique()} sizes "
         f"(fraction of the working set in bytes); tie band +-{TIE:.0%}.",
         "Reduction = (LRU - SIEVE-AD) / LRU; positive = SIEVE-AD better.",
         "LRU-eq = LRU given SIEVE-AD's ghost memory (0.5 x 16 B per cached object).", ""]
    res = {}
    for metric, name in (("miss_ratio", "requests (backend load)"),
                         ("byte_miss_ratio", "bytes (backend bandwidth)")):
        t = d.pivot_table(index=["dataset", "trace", "cache_frac"], columns="algo",
                          values=metric).reset_index()
        L.append(f"== {name}")
        L.append(f"  {'comparison':<26} {'set':<14} {'W/T/L':>12} {'mean':>7} {'median':>7} "
                 f"{'worst':>7} {'best':>7}")
        for a, b in (("SIEVE-AD", "LRU-eq"), ("SIEVE-AD", "SIEVE"), ("SIEVE", "LRU")):
            x = (t[b] - t[a]) / t[b].where(t[b] > 0)
            for ds, g in [("all", x)] + [(k, x[t.dataset == k]) for k in DATASET.values()]:
                w, ti, lo = (g > TIE).sum(), ((g >= -TIE) & (g <= TIE)).sum(), (g < -TIE).sum()
                L.append(f"  {a + ' vs ' + b:<26} {ds:<14} {w:4d}/{ti:3d}/{lo:3d} {g.mean():+7.2%} "
                         f"{g.median():+7.2%} {g.min():+7.2%} {g.max():+7.2%}")
            if (a, b) == ("SIEVE-AD", "LRU-eq"):
                res[metric] = t.assign(imp=x)
        L.append("")
        if metric == "byte_miss_ratio":
            L.append("  per trace, SIEVE-AD vs LRU-eq, byte miss reduction (mean / worst / best):")
            for tr, g in res[metric].groupby("trace"):
                L.append(f"    {tr:<11} {g.imp.mean():+7.2%} {g.imp.min():+7.2%} {g.imp.max():+7.2%}")
            L.append("")

    fig, axes = plt.subplots(1, 2, figsize=(12, 4), sharey=True)
    colors = {"Twitter": "#3a7cc4", "Meta CDN": "#d1495b", "Wikimedia CDN": "#e8a33d"}
    for ax, (metric, title) in zip(axes, (("miss_ratio", "backend requests"),
                                         ("byte_miss_ratio", "backend bytes"))):
        s = res[metric].sort_values("imp").reset_index(drop=True)
        ax.bar(s.index, s.imp * 100, color=s.dataset.map(colors), width=1.0)
        ax.axhline(0, color="black", lw=0.8)
        ax.set_title(f"{title}: SIEVE-AD vs LRU, byte-limited, equal memory", fontsize=10)
        ax.set_xlabel(f"all {len(s)} (trace, cache size) points, sorted")
        ax.grid(axis="y", alpha=0.3)
    axes[0].set_ylabel("reduction vs LRU (%)")
    for k, c in colors.items():
        axes[0].bar([0], [0], color=c, label=k)
    axes[0].legend(frameon=False)
    fig.tight_layout()
    (RES / "figures").mkdir(exist_ok=True)
    fig.savefig(RES / "figures/bytes_vs_lru.png", dpi=150)

    out = "\n".join(L) + "\n"
    (RES / "bytes_summary.txt").write_text(out, encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
