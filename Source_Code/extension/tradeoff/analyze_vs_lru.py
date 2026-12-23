"""
"Should a service that uses LRU switch to SIEVE-AD?"

Compares SIEVE-AD with LRU on all 9 traces x 20 cache sizes, in two ways:
  same size:    both caches hold C objects (SIEVE-AD also keeps its ghost keys)
  equal memory: LRU gets the ghost's memory as extra cache space, i.e. it
                runs at C * (1 + r * G / (S + M)) (run_tradeoff.py --phase=lrueq)
Equal memory is the fair test: it charges SIEVE-AD for every byte it uses.

Input:  results/tradeoff_miss_ratios.csv, ../../experiments/results/miss_ratios.csv
Output: results/vs_lru_summary.txt, results/figures/vs_lru_equal_memory.png
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
TIE = 0.01
DATASET = {"cluster": "Twitter", "meta_": "Meta CDN", "wiki_": "Wikimedia CDN"}
COLORS = {"Twitter": "#3a7cc4", "Meta CDN": "#d1495b", "Wikimedia CDN": "#e8a33d"}

# (label, SIEVE-AD column, LRU column)
CASES = [
    ("ghost 0.5x, same object count", "SIEVE-AD-r0.5", "LRU"),
    ("ghost 0.5x, equal memory (16 B ghost entry)", "SIEVE-AD-r0.5", "LRU-eq-r0.5-G16"),
    ("ghost 0.5x, equal memory (32 B ghost entry)", "SIEVE-AD-r0.5", "LRU-eq-r0.5-G32"),
    ("ghost 1.0x, same object count", "SIEVE-AD-r1.0", "LRU"),
    ("ghost 1.0x, equal memory (32 B ghost entry)", "SIEVE-AD-r1.0", "LRU-eq-r1.0-G32"),
]


def dataset(trace):
    return next(v for k, v in DATASET.items() if trace.startswith(k))


def main():
    df = pd.read_csv(RES / "tradeoff_miss_ratios.csv")
    old = pd.read_csv(HERE.parents[1] / "experiments/results/miss_ratios.csv")
    old = old[old.algo.isin(["LRU", "Sieve"])].replace({"algo": {"Sieve": "SIEVE"}})
    df = pd.concat([old[["trace", "algo", "cache_frac", "miss_ratio"]],
                    df[~df.algo.isin(["LRU", "SIEVE"])]])
    t = df.pivot_table(index=["trace", "cache_frac"], columns="algo",
                       values="miss_ratio").reset_index()
    t["dataset"] = t.trace.map(dataset)

    L = [f"SIEVE-AD vs LRU: {t.trace.nunique()} traces x {t.cache_frac.nunique()} sizes = "
         f"{len(t)} points; tie band +-{TIE:.0%}.",
         "Relative miss reduction = (LRU misses - SIEVE-AD misses) / LRU misses;",
         "positive means SIEVE-AD sends fewer requests to the backend.", ""]
    L.append(f"  {'case':<45} {'W/T/L':>12} {'mean':>7} {'median':>7} {'worst':>7} {'best':>7}")
    for label, a, b in CASES:
        if a not in t or b not in t:
            L.append(f"  {label:<45} (missing {b if b not in t else a})")
            continue
        x = (t[b] - t[a]) / t[b].where(t[b] > 0)
        w, ti, lo = (x > TIE).sum(), ((x >= -TIE) & (x <= TIE)).sum(), (x < -TIE).sum()
        L.append(f"  {label:<45} {w:4d}/{ti:3d}/{lo:3d} {x.mean():+7.2%} {x.median():+7.2%} "
                 f"{x.min():+7.2%} {x.max():+7.2%}")
    L.append("")

    a, b = "SIEVE-AD-r0.5", "LRU-eq-r0.5-G16"
    if b in t:
        t["imp"] = (t[b] - t[a]) / t[b].where(t[b] > 0)
        t["saved_per_M"] = (t[b] - t[a]) * 1e6
        L.append("Per trace, ghost 0.5x at equal memory (16 B entries):")
        L.append(f"  {'trace':<11} {'dataset':<14} {'mean':>7} {'worst':>7} {'best':>7} "
                 f"{'backend req saved / 1M req (mean)':>34}")
        for tr, g in t.groupby("trace"):
            L.append(f"  {tr:<11} {g.dataset.iloc[0]:<14} {g.imp.mean():+7.2%} {g.imp.min():+7.2%} "
                     f"{g.imp.max():+7.2%} {g.saved_per_M.mean():34.0f}")
        L.append("")
        L.append("Points where SIEVE-AD loses by more than 1% (ghost 0.5x, equal memory):")
        bad = t[t.imp < -TIE].sort_values("imp")
        for _, r in bad.iterrows():
            L.append(f"  {r.trace:<11} cache {r.cache_frac:<7g} LRU {r[b]:.4f}  SIEVE-AD {r[a]:.4f}  "
                     f"({r.imp:+.2%})")
        if bad.empty:
            L.append("  none")

        fig, ax = plt.subplots(figsize=(10, 4.2))
        s = t.sort_values("imp").reset_index(drop=True)
        ax.bar(s.index, s.imp * 100, color=s.dataset.map(COLORS), width=1.0)
        ax.axhline(0, color="black", lw=0.8)
        for d, c in COLORS.items():
            ax.bar([0], [0], color=c, label=d)
        ax.set_xlabel(f"all {len(s)} (trace, cache size) points, sorted")
        ax.set_ylabel("fewer backend requests than LRU (%)")
        ax.set_title("Replacing LRU with SIEVE-AD (ghost 0.5x) at equal memory")
        ax.legend(frameon=False)
        ax.grid(axis="y", alpha=0.3)
        (RES / "figures").mkdir(exist_ok=True)
        fig.tight_layout()
        fig.savefig(RES / "figures/vs_lru_equal_memory.png", dpi=150)

    out = RES / "vs_lru_summary.txt"
    out.write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
