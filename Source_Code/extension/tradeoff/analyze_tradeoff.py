"""
Tradeoff analysis for SIEVE-AD: how much of its gain depends on the ghost size,
and does it still win when plain SIEVE gets the ghost's memory as cache space?

Input:  results/tradeoff_miss_ratios.csv (run_tradeoff.py), results/obj_sizes.csv
Output: results/tradeoff_summary.txt, results/figures/tradeoff_*.png
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
TIE = 0.01
RATIOS = [0.05, 0.1, 0.25, 0.5, 1.0]
META, G16, G32 = 32, 16, 32   # must match run_tradeoff.py


def imp(a, b):
    """relative miss reduction of a over b (positive = a has fewer misses)"""
    return (b - a) / b.where(b > 0)


def wtl(x):
    return (x > TIE).sum(), ((x >= -TIE) & (x <= TIE)).sum(), (x < -TIE).sum()


def main():
    df = pd.read_csv(RES / "tradeoff_miss_ratios.csv")
    # SIEVE and LRU baselines come from the original sweep, as in analyze_eval.py
    old = pd.read_csv(HERE.parents[1] / "experiments/results/miss_ratios.csv")
    old = old[old.algo.isin(["LRU", "Sieve"])].replace({"algo": {"Sieve": "SIEVE"}})
    df = pd.concat([old[["trace", "algo", "cache_frac", "miss_ratio"]],
                    df[~df.algo.isin(["LRU", "SIEVE"])]])
    sizes = pd.read_csv(RES / "obj_sizes.csv").set_index("trace")
    pats = sys.argv[1:]  # optional: only traces whose name contains one of these
    if pats:
        df = df[df.trace.apply(lambda s: any(p in s for p in pats))]
        sizes = sizes[[any(p in s for p in pats) for s in sizes.index]]
    t = df.pivot_table(index=["trace", "cache_frac"], columns="algo",
                       values="miss_ratio").reset_index()
    have = [r for r in RATIOS if f"SIEVE-AD-r{r}" in t]
    have_eq = [r for r in RATIOS if f"SIEVE-eq-r{r}-G16" in t]
    lose = imp(t["SIEVE"], t["LRU"]) < -TIE
    L = [f"{t.trace.nunique()} traces x 20 sizes = {len(t)} points; "
         f"{lose.sum()} points where SIEVE loses to LRU; tie band +-{TIE:.0%}", ""]

    # --- 0. what the ghost costs in memory, per trace --------------------
    L.append("Memory model: cached object = mean object size + 32 B metadata;")
    L.append("ghost entry = 16 B (8 B key + 8 B hash slot), pessimistic 32 B.")
    L.append("Ghost memory as % of cache memory, ghost-ratio 1.0:")
    L.append(f"  {'trace':<11} {'mean obj (B)':>12} {'16 B/entry':>11} {'32 B/entry':>11}")
    for tr, s in sizes.mean_size_per_obj.items():
        L.append(f"  {tr:<11} {s:12.0f} {G16 / (s + META):11.2%} {G32 / (s + META):11.2%}")
    L.append("")

    # --- 1. ghost-size sweep -----------------------------------------------
    L.append("1. Ghost-size sweep (SIEVE-AD, cache size fixed):")
    L.append(f"  {'ghost':>6} {'mean vs SIEVE':>14} {'losing pts vs SIEVE':>20} "
             f"{'gap to LRU closed':>18} {'vs LRU W/T/L':>14}")
    gap = (t.loc[lose, "SIEVE"] - t.loc[lose, "LRU"]).sum()
    sweep = []
    for r in have:
        a = t[f"SIEVE-AD-r{r}"]
        m_all = imp(a, t["SIEVE"]).mean()
        m_lose = imp(a[lose], t.loc[lose, "SIEVE"]).mean()
        closed = (t.loc[lose, "SIEVE"] - a[lose]).sum() / gap
        w, ti, l = wtl(imp(a, t["LRU"]))
        sweep.append((r, m_all, m_lose, closed))
        L.append(f"  {r:6.2f} {m_all:+14.2%} {m_lose:+20.2%} {closed:18.1%} {w:5d}/{ti:3d}/{l:3d}")
    L.append("")

    # --- 2. equal memory -----------------------------------------------------
    L.append("2. Equal memory: SIEVE-AD(ghost r) at size C vs plain SIEVE at C*(1+overhead).")
    L.append("   positive = SIEVE-AD has fewer misses than SIEVE given the same bytes.")
    L.append(f"  {'ghost':>6} {'G':>4} {'mean, all pts':>14} {'mean, losing pts':>17} "
             f"{'AD better/tie/worse':>20}")
    eq_rows = []
    for r in have_eq:
        for g in ["G16", "G32"]:
            col = f"SIEVE-eq-r{r}-{g}"
            if col not in t or f"SIEVE-AD-r{r}" not in t:
                continue
            x = imp(t[f"SIEVE-AD-r{r}"], t[col])
            w, ti, l = wtl(x)
            eq_rows.append((r, g, x.mean(), x[lose].mean()))
            L.append(f"  {r:6.2f} {g:>4} {x.mean():+14.2%} {x[lose].mean():+17.2%} "
                     f"{w:8d}/{ti:3d}/{l:3d}")
    L.append("")
    L.append("   For comparison, how much the extra memory alone buys plain SIEVE:")
    for r in have_eq:
        col = f"SIEVE-eq-r{r}-G16"
        x = imp(t[col], t["SIEVE"])
        L.append(f"  {r:6.2f}  G16 {x.mean():+14.2%} {x[lose].mean():+17.2%}")
    L.append("")

    # --- 3. per trace at equal memory --------------------------------------
    pick = [r for r in [0.1, 0.25, 1.0] if r in have_eq and r in have]
    if pick:
        L.append("3. Per trace, mean over sizes: SIEVE-AD(r) vs equal-memory SIEVE (G16), %:")
        per = t.groupby("trace").apply(lambda g: pd.Series(
            {f"r={r}": imp(g[f"SIEVE-AD-r{r}"], g[f"SIEVE-eq-r{r}-G16"]).mean() * 100
             for r in pick}), include_groups=False)
        L.append(per.round(2).to_string())
        L.append("")

    out = "\n".join(L) + "\n"
    (RES / "tradeoff_summary.txt").write_text(out, encoding="utf-8")
    sys.stdout.write(out)

    # --- figures -----------------------------------------------------------
    (RES / "figures").mkdir(exist_ok=True)
    if sweep:
        s = np.array(sweep)
        fig, ax = plt.subplots(1, 2, figsize=(11, 4))
        ax[0].plot(s[:, 0], s[:, 1] * 100, "o-", color="#3a7dc1", label="all 180 points")
        ax[0].plot(s[:, 0], s[:, 2] * 100, "o-", color="#d1495b", label="points where SIEVE loses to LRU")
        ax[0].set_ylabel("misses saved vs SIEVE (%)")
        ax[1].plot(s[:, 0], s[:, 3] * 100, "o-", color="#d1495b")
        ax[1].set_ylabel("gap to LRU closed (%)")
        for a in ax:
            a.set_xscale("log")
            a.set_xticks(RATIOS, [str(r) for r in RATIOS])
            a.set_xlabel("ghost list size (x cache size)")
            a.grid(alpha=0.25)
        ax[0].legend(frameon=False)
        fig.suptitle("SIEVE-AD: benefit vs ghost list size")
        fig.tight_layout()
        fig.savefig(RES / "figures/tradeoff_ghost_size.png", dpi=150)

    if pick:
        fig, ax = plt.subplots(figsize=(11, 4.2))
        traces = list(per.index)
        w = 0.8 / len(pick)
        for i, r in enumerate(pick):
            ax.bar(np.arange(len(traces)) + i * w - 0.4 + w / 2, per[f"r={r}"], w,
                   label=f"ghost {r}x")
        ax.axhline(0, color="k", lw=0.8)
        ax.set_xticks(range(len(traces)), traces, rotation=20)
        ax.set_ylabel("misses saved vs SIEVE with\nthe same memory (%)")
        ax.set_title("Equal memory: SIEVE-AD vs SIEVE given the ghost's bytes as cache "
                     "(above 0 = SIEVE-AD worth its memory)")
        ax.legend(frameon=False)
        ax.grid(axis="y", alpha=0.25)
        fig.tight_layout()
        fig.savefig(RES / "figures/tradeoff_equal_memory.png", dpi=150)


if __name__ == "__main__":
    main()
