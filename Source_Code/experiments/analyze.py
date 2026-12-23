#!/usr/bin/env python3
"""
Analyse the cache-size sweep produced by run_sweep.py.

Inputs : results/miss_ratios.csv
Outputs: results/figures/*.png     (figures for the report / slides)
         results/sieve_vs_lru.csv  (per trace & cache size: relative improvement)
         results/crossovers.csv    (per trace: where SIEVE starts / stops beating LRU)
         printed summary tables

Metric: relative miss-ratio reduction of SIEVE over LRU,
    improvement = (MR_LRU - MR_SIEVE) / MR_LRU
> 0 means SIEVE misses less than LRU.  |improvement| < TIE_BAND counts as a tie.

Run inside the project venv (see ../README.md):  python analyze.py
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, PercentFormatter
import pandas as pd

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
FIGS = RESULTS / "figures"

TIE_BAND = 0.01          # within ±1% relative difference = "same as LRU"

# Palette (validated reference categorical palette, light mode)
SURFACE = "#fcfcfb"
TEXT = "#0b0b0b"
TEXT_2 = "#52514e"
GRID = "#e4e3df"
ALGO_STYLE = {           # SIEVE gets slot 1 (the protagonist); markers = secondary encoding
    "Sieve": dict(color="#2a78d6", marker="o", label="SIEVE", zorder=5),
    "LRU":   dict(color="#eb6834", marker="s", label="LRU", zorder=4),
    "FIFO":  dict(color="#1baf7a", marker="^", label="FIFO", zorder=3),
    "Clock": dict(color="#eda100", marker="D", label="CLOCK", zorder=3),
}
DATASET_COLOR = {"Twitter": "#2a78d6", "MetaCDN": "#eb6834", "Wikimedia": "#1baf7a"}
WIN, LOSE, TIE = "#2a78d6", "#e34948", "#c3c2b7"     # diverging blue<->red, gray midpoint

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "axes.edgecolor": GRID, "axes.labelcolor": TEXT_2, "text.color": TEXT,
    "xtick.color": TEXT_2, "ytick.color": TEXT_2, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.8, "axes.spines.top": False,
    "axes.spines.right": False, "font.size": 10, "axes.titlesize": 11,
    "axes.titleweight": "bold", "legend.frameon": False, "lines.linewidth": 2,
})

pct_x = FuncFormatter(lambda v, _: f"{v * 100:g}%")


def load():
    df = pd.read_csv(RESULTS / "miss_ratios.csv")
    wide = df.pivot_table(index=["dataset", "trace", "cache_frac"],
                          columns="algo", values="miss_ratio").reset_index()
    complete = wide.dropna(subset=list(ALGO_STYLE))["trace"].unique()   # skip traces mid-sweep
    df = df[df["trace"].isin(complete)]
    wide = wide[wide["trace"].isin(complete)].copy()
    wide["improvement"] = (wide["LRU"] - wide["Sieve"]) / wide["LRU"]
    wide["outcome"] = pd.cut(wide["improvement"], [-1e9, -TIE_BAND, TIE_BAND, 1e9],
                             labels=["LRU better", "tie", "SIEVE better"])
    return df, wide


def crossovers(wide):
    """Per trace: smallest cache size where SIEVE wins, and the largest size it still wins."""
    rows = []
    for (ds, tr), g in wide.groupby(["dataset", "trace"]):
        g = g.sort_values("cache_frac")
        wins = g[g["outcome"] == "SIEVE better"]["cache_frac"]
        losses = g[g["outcome"] == "LRU better"]["cache_frac"]
        best = g.loc[g["improvement"].idxmax()]
        rows.append({
            "dataset": ds, "trace": tr,
            "first_win_frac": wins.min() if len(wins) else None,
            "last_win_frac": wins.max() if len(wins) else None,
            "n_win": len(wins), "n_tie": int((g["outcome"] == "tie").sum()), "n_lose": len(losses),
            "loses_at": ",".join(f"{f * 100:g}%" for f in losses),
            "best_improvement": best["improvement"], "best_at_frac": best["cache_frac"],
        })
    return pd.DataFrame(rows)


def fig_miss_ratio_curves(df):
    traces = df[["dataset", "trace"]].drop_duplicates().sort_values(["dataset", "trace"])
    n = len(traces)
    cols = min(4, n)
    rows = -(-n // cols)
    fig, axes = plt.subplots(rows, cols, figsize=(3.6 * cols, 2.9 * rows), squeeze=False)
    for ax, (_, t) in zip(axes.flat, traces.iterrows()):
        sub = df[df["trace"] == t["trace"]]
        for algo, st in ALGO_STYLE.items():
            s = sub[sub["algo"] == algo].sort_values("cache_frac")
            ax.plot(s["cache_frac"], s["miss_ratio"], color=st["color"], marker=st["marker"],
                    markersize=4, zorder=st["zorder"], label=st["label"])
        ax.set_xscale("log")
        ax.xaxis.set_major_formatter(pct_x)
        ax.set_title(f"{t['trace']}  ({t['dataset']})", loc="left")
    for ax in axes.flat[n:]:
        ax.set_visible(False)
    for ax in axes[:, 0]:
        ax.set_ylabel("Miss ratio")
    for ax in axes[-1, :]:
        ax.set_xlabel("Cache size (% of working set)")
    handles, labels = axes.flat[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=4, bbox_to_anchor=(0.5, 1.0))
    fig.suptitle("Miss ratio vs cache size, per trace", x=0.01, ha="left", y=1.04,
                 fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(FIGS / "mrc_per_trace.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def fig_improvement(wide):
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.axhspan(-TIE_BAND, TIE_BAND, color=GRID, alpha=0.6, lw=0, zorder=0)
    ax.axhline(0, color=TEXT_2, lw=1, zorder=1)
    seen = set()
    for (ds, tr), g in wide.groupby(["dataset", "trace"]):
        g = g.sort_values("cache_frac")
        ax.plot(g["cache_frac"], g["improvement"], color=DATASET_COLOR.get(ds, TEXT_2),
                lw=1.5, alpha=0.75, marker="o", markersize=3,
                label=ds if ds not in seen else None)
        seen.add(ds)
    med = wide.groupby("cache_frac")["improvement"].median()
    ax.plot(med.index, med.values, color=TEXT, lw=2.5, label="Median across traces", zorder=6)
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(pct_x)
    ax.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    ax.set_xlabel("Cache size (% of working set)")
    ax.set_ylabel("Miss-ratio reduction vs LRU")
    ax.set_title("SIEVE's advantage over LRU across cache sizes", loc="left")
    ax.text(0.995, 0.97, "above 0 → SIEVE misses less", transform=ax.transAxes,
            ha="right", va="top", color=TEXT_2, fontsize=9)
    ax.text(0.995, 0.03, "below 0 → LRU misses less  (gray band = ±1%, tie)",
            transform=ax.transAxes, ha="right", va="bottom", color=TEXT_2, fontsize=9)
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(FIGS / "sieve_vs_lru_improvement.png", dpi=200)
    plt.close(fig)


def fig_win_share(wide):
    share = (wide.groupby("cache_frac")["outcome"].value_counts(normalize=True)
             .unstack(fill_value=0)[["SIEVE better", "tie", "LRU better"]])
    fig, ax = plt.subplots(figsize=(8, 3.6))
    x = range(len(share))
    bottom = [0.0] * len(share)
    for col, color in [("SIEVE better", WIN), ("tie", TIE), ("LRU better", LOSE)]:
        ax.bar(x, share[col], bottom=bottom, color=color, width=0.8, label=col,
               edgecolor=SURFACE, linewidth=1)
        bottom = [b + v for b, v in zip(bottom, share[col])]
    ax.set_xticks(list(x))
    ax.set_xticklabels([f"{f * 100:g}%" for f in share.index], rotation=45, ha="right")
    ax.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    ax.set_xlabel("Cache size (% of working set)")
    ax.set_ylabel("Share of traces")
    ax.set_title("Which algorithm wins at each cache size", loc="left")
    ax.grid(axis="x", visible=False)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.32), ncol=3)
    fig.tight_layout()
    fig.savefig(FIGS / "win_share_by_size.png", dpi=200)
    plt.close(fig)


def main():
    FIGS.mkdir(parents=True, exist_ok=True)
    df, wide = load()
    wide.to_csv(RESULTS / "sieve_vs_lru.csv", index=False)
    xo = crossovers(wide)
    xo.to_csv(RESULTS / "crossovers.csv", index=False)

    fig_miss_ratio_curves(df)
    fig_improvement(wide)
    fig_win_share(wide)

    pd.set_option("display.width", 160)
    print(f"{wide['trace'].nunique()} traces, {len(wide)} (trace, size) points\n")
    print("SIEVE vs LRU by cache size (median improvement, win/tie/lose counts):")
    summary = wide.groupby("cache_frac").agg(
        median_improvement=("improvement", "median"),
        win=("outcome", lambda s: (s == "SIEVE better").sum()),
        tie=("outcome", lambda s: (s == "tie").sum()),
        lose=("outcome", lambda s: (s == "LRU better").sum()))
    summary.index = [f"{f * 100:g}%" for f in summary.index]
    summary["median_improvement"] = summary["median_improvement"].map(lambda v: f"{v:+.1%}")
    print(summary.to_string(), "\n")
    print("Per-trace crossovers:")
    show = xo.copy()
    for c in ["first_win_frac", "last_win_frac", "best_at_frac"]:
        show[c] = show[c].map(lambda v: "-" if pd.isna(v) else f"{v * 100:g}%")
    show["best_improvement"] = show["best_improvement"].map(lambda v: f"{v:+.1%}")
    print(show.to_string(index=False))
    print(f"\nfigures -> {FIGS}")


if __name__ == "__main__":
    main()
