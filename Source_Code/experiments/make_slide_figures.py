#!/usr/bin/env python3
"""
Presentation-sized versions of the analysis figures (white background, larger
type) for the presentation and report.  Reads the CSVs written by analyze.py.

Run inside the project venv (see ../README.md):  python make_slide_figures.py
Outputs: results/figures/slides/*.png
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, PercentFormatter
import pandas as pd

from analyze import ALGO_STYLE, DATASET_COLOR, GRID, LOSE, TIE, TIE_BAND, WIN

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
OUT = RESULTS / "figures" / "slides"

WHITE = "#ffffff"
INK = "#1f2937"          # deck body text
MUTED = "#5b6b7c"        # deck muted text

plt.rcParams.update({
    "figure.facecolor": WHITE, "axes.facecolor": WHITE, "savefig.facecolor": WHITE,
    "axes.edgecolor": GRID, "axes.labelcolor": MUTED, "text.color": INK,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.8, "axes.spines.top": False,
    "axes.spines.right": False, "font.family": "sans-serif", "font.size": 13,
    "axes.labelsize": 13, "legend.frameon": False, "lines.linewidth": 2,
})
pct_x = FuncFormatter(lambda v, _: f"{v * 100:g}%")


def improvement(wide):
    fig, ax = plt.subplots(figsize=(8.3, 4.9))
    ax.axhspan(-TIE_BAND, TIE_BAND, color=GRID, alpha=0.7, lw=0, zorder=0)
    ax.axhline(0, color=MUTED, lw=1, zorder=1)
    seen = set()
    for (ds, tr), g in wide.groupby(["dataset", "trace"]):
        g = g.sort_values("cache_frac")
        ax.plot(g["cache_frac"], g["improvement"], color=DATASET_COLOR[ds], lw=1.6,
                alpha=0.8, marker="o", markersize=3.5, label=ds if ds not in seen else None)
        seen.add(ds)
    med = wide.groupby("cache_frac")["improvement"].median()
    ax.plot(med.index, med.values, color=INK, lw=3, label="Median of 9 traces", zorder=6)

    # Direct labels for the two traces the talk discusses
    def tag(trace, frac, text, dx, dy, ha):
        row = wide[(wide["trace"] == trace) & (wide["cache_frac"] == frac)].iloc[0]
        ax.annotate(text, (frac, row["improvement"]), xytext=(dx, dy), textcoords="offset points",
                    ha=ha, va="center", fontsize=11, color=INK,
                    arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.8))
    tag("wiki_2019t", 0.05, "Wikimedia: up to 18% fewer misses", 0, 22, "center")
    tag("cluster50", 0.0001, "Twitter cluster50: 24% more misses", 14, -4, "left")

    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(pct_x)
    ax.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    ax.set_xlabel("Cache size (% of working set)")
    ax.set_ylabel("Miss-ratio reduction vs LRU")
    ax.text(0.995, 0.03, "gray band = ±1% (tie)", transform=ax.transAxes,
            ha="right", va="bottom", color=MUTED, fontsize=10.5)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=4, fontsize=11.5,
              handlelength=1.6, columnspacing=1.2)
    fig.tight_layout()
    fig.savefig(OUT / "improvement.png", dpi=220)
    plt.close(fig)


def win_share(wide):
    share = (wide.groupby("cache_frac")["outcome"].value_counts(normalize=True)
             .unstack(fill_value=0)[["SIEVE better", "tie", "LRU better"]])
    fig, ax = plt.subplots(figsize=(12.0, 3.3))
    x = range(len(share))
    bottom = [0.0] * len(share)
    for col, color, label in [("SIEVE better", WIN, "SIEVE misses less"),
                              ("tie", TIE, "Tie (within ±1%)"),
                              ("LRU better", LOSE, "LRU misses less")]:
        ax.bar(x, share[col], bottom=bottom, color=color, width=0.8, label=label,
               edgecolor=WHITE, linewidth=1.2)
        bottom = [b + v for b, v in zip(bottom, share[col])]
    ax.set_xticks(list(x))
    ax.set_xticklabels([f"{f * 100:g}%" for f in share.index], fontsize=11.5)
    ax.set_xlim(-0.6, len(share) - 0.4)
    ax.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    ax.set_xlabel("Cache size (% of working set)")
    ax.set_ylabel("Share of 9 traces")
    ax.grid(axis="x", visible=False)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3, fontsize=11.5)
    fig.tight_layout()
    fig.savefig(OUT / "win_share.png", dpi=220)
    plt.close(fig)


def mrc_grid(df):
    traces = df[["dataset", "trace"]].drop_duplicates().sort_values(["dataset", "trace"])
    fig, axes = plt.subplots(3, 3, figsize=(12.0, 5.6), sharex=True)
    for ax, (_, t) in zip(axes.flat, traces.iterrows()):
        sub = df[df["trace"] == t["trace"]]
        for algo, st in ALGO_STYLE.items():
            s = sub[sub["algo"] == algo].sort_values("cache_frac")
            ax.plot(s["cache_frac"], s["miss_ratio"], color=st["color"], marker=st["marker"],
                    markersize=3, lw=1.6, zorder=st["zorder"], label=st["label"])
        ax.set_xscale("log")
        ax.xaxis.set_major_formatter(pct_x)
        ax.tick_params(labelsize=9.5)
        ax.set_title(f"{t['trace']} ({t['dataset']})", loc="left", fontsize=11, fontweight="bold")
    for ax in axes[:, 0]:
        ax.set_ylabel("Miss ratio", fontsize=10.5)
    for ax in axes[-1, :]:
        ax.set_xlabel("Cache size (% of working set)", fontsize=10.5)
    h, l = axes.flat[0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", ncol=4, fontsize=11, bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(OUT / "mrc_grid.png", dpi=220)
    plt.close(fig)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    wide = pd.read_csv(RESULTS / "sieve_vs_lru.csv")
    df = pd.read_csv(RESULTS / "miss_ratios.csv")
    improvement(wide)
    win_share(wide)
    mrc_grid(df)
    print(f"figures -> {OUT}")


if __name__ == "__main__":
    main()
