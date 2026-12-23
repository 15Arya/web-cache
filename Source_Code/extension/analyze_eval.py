"""
Step 2 analysis: compare SIEVE-G / SIEVE-AD against SIEVE, LRU, ARC and S3-FIFO.

LRU and SIEVE come from the original sweep (same libCacheSim commit and flags;
analyze_diag.py checks our SIEVE reproduces it exactly); the rest from
results/eval_miss_ratios.csv (run_eval.py).

Outputs in results/: eval_table.csv, eval_summary.txt, figures/eval_*.png
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
SWEEP = HERE.parent / "experiments/results"
TIE = 0.01  # same 1% relative tie band as the original analysis

ORDER = ["LRU", "ARC", "S3-FIFO", "SIEVE", "SIEVE-G", "SIEVE-AD"]
COLORS = {"LRU": "#6c757d", "ARC": "#8d6cab", "S3-FIFO": "#e9a23b",
          "SIEVE": "#3a7dc1", "SIEVE-G": "#7fb8a4", "SIEVE-AD": "#d1495b"}


def load():
    old = pd.read_csv(SWEEP / "miss_ratios.csv")
    old = old[old.algo.isin(["LRU", "Sieve"])].replace({"algo": {"Sieve": "SIEVE"}})
    new = pd.read_csv(RES / "eval_miss_ratios.csv")
    df = pd.concat([old, new[~new.algo.isin(["LRU", "SIEVE"])]])
    t = df.pivot_table(index=["dataset", "trace", "cache_frac"], columns="algo",
                       values="miss_ratio").reset_index()
    return t[["dataset", "trace", "cache_frac"] + [a for a in ORDER if a in t]]


def outcome(a, b):
    """a vs b: relative improvement of a over b, and win/tie/lose."""
    imp = (b - a) / b.where(b > 0)
    return imp, np.where(imp > TIE, "win", np.where(imp < -TIE, "lose", "tie"))


def main():
    t = load()
    algos = [a for a in ORDER if a in t]
    t["sieve_vs_lru"] = outcome(t["SIEVE"], t["LRU"])[1]
    for a in ["SIEVE-G", "SIEVE-AD"]:
        if a in t:
            t[f"{a}_vs_SIEVE"] = outcome(t[a], t["SIEVE"])[0]
            t[f"{a}_vs_LRU"] = outcome(t[a], t["LRU"])[1]
    t.to_csv(RES / "eval_table.csv", index=False)
    n_traces = t.trace.nunique()

    L = [f"{n_traces} traces x 20 sizes = {len(t)} points; tie band +-{TIE:.0%}", ""]

    # 1. win/tie/lose against LRU, as in the original study
    L.append("Against LRU (win / tie / lose):")
    for a in [x for x in algos if x != "LRU"]:
        oc = pd.Series(outcome(t[a], t["LRU"])[1]).value_counts()
        L.append(f"  {a:<9} {oc.get('win', 0):3d} / {oc.get('tie', 0):3d} / {oc.get('lose', 0):3d}")
    L.append("")

    # 2. the points where SIEVE loses to LRU: how much of the gap is closed
    lose = t[t.sieve_vs_lru == "lose"]
    L.append(f"The {len(lose)} points where SIEVE loses to LRU:")
    for a in ["SIEVE-G", "SIEVE-AD", "ARC", "S3-FIFO"]:
        if a not in t:
            continue
        gap = (lose["SIEVE"] - lose["LRU"]).sum()
        closed = (lose["SIEVE"] - lose[a]).sum() / gap
        fewer = ((lose["SIEVE"] - lose[a]) / lose["SIEVE"]).mean()
        still = (outcome(lose[a], lose["LRU"])[1] == "lose").sum()
        L.append(f"  {a:<9} closes {closed:6.1%} of the miss-ratio gap to LRU, "
                 f"{fewer:6.2%} fewer misses than SIEVE on average, still loses at {still}")
    L.append("")

    # 3. everywhere: does the fix cost anything where SIEVE was already good?
    L.append("Relative miss reduction vs SIEVE over all points (mean / best / worst):")
    for a in ["SIEVE-G", "SIEVE-AD", "ARC", "S3-FIFO", "LRU"]:
        if a in t:
            r = (t["SIEVE"] - t[a]) / t["SIEVE"]
            L.append(f"  {a:<9} {r.mean():+7.2%} / {r.max():+7.2%} / {r.min():+7.2%}")
    L.append("")

    # 4. per trace, mean over sizes
    L.append("Mean relative miss reduction vs SIEVE, per trace:")
    per = t.groupby("trace").apply(
        lambda g: pd.Series({a: ((g["SIEVE"] - g[a]) / g["SIEVE"]).mean()
                             for a in algos if a != "SIEVE"}), include_groups=False)
    L.append((per * 100).round(2).to_string())
    L.append("")

    # 5. best algorithm per point
    best = t[algos].idxmin(axis=1).value_counts()
    L.append("Lowest miss ratio at a point (ties go to the first in column order):")
    L.append(best.to_string())

    (RES / "eval_summary.txt").write_text("\n".join(L) + "\n")
    print("\n".join(L))

    # figures: miss ratio relative to LRU on every trace
    fig, axes = plt.subplots(3, 3, figsize=(13, 10), sharex=True)
    for ax, (trace, g) in zip(axes.flat, t.groupby("trace")):
        for a in algos:
            if a == "LRU":
                continue
            lw = 2.2 if a == "SIEVE-AD" else 1.2
            ax.plot(g.cache_frac * 100, (g[a] / g["LRU"] - 1) * 100, marker="o", ms=2.5,
                    lw=lw, color=COLORS[a], label=a)
        ax.axhline(0, color=COLORS["LRU"], lw=1, ls="--")
        ax.set_xscale("log")
        ax.set_title(trace)
        ax.grid(alpha=0.25)
    for ax in axes[-1]:
        ax.set_xlabel("cache size (% of working set)")
    for ax in axes[:, 0]:
        ax.set_ylabel("miss ratio vs LRU (%)\n(below 0 = better than LRU)")
    axes.flat[0].legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(RES / "figures/eval_vs_lru_all.png", dpi=150)

    fig, axes = plt.subplots(1, 3, figsize=(14, 4.2))
    for ax, trace in zip(axes, ["cluster50", "cluster26", "cluster53"]):
        g = t[t.trace == trace]
        for a in ["LRU", "SIEVE", "SIEVE-AD"]:
            ax.plot(g.cache_frac * 100, g[a], marker="o", ms=3, color=COLORS[a], label=a,
                    lw=2.2 if a == "SIEVE-AD" else 1.4)
        ax.set_xscale("log")
        ax.set_title(f"{trace} (SIEVE loses to LRU here)")
        ax.set_xlabel("cache size (% of working set)")
        ax.grid(alpha=0.25)
    axes[0].set_ylabel("miss ratio")
    axes[0].legend(frameon=False)
    fig.tight_layout()
    fig.savefig(RES / "figures/eval_losing_traces.png", dpi=150)


if __name__ == "__main__":
    main()
