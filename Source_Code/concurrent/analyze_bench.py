"""
Step 3 analysis: throughput and latency of the Go caches vs thread count.
Median over repetitions. Outputs results/bench_summary.txt and
results/figures/bench_throughput.png, bench_p99.png.
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
ORDER = ["LRU", "SIEVE", "SIEVE-AD", "LRU-sh16", "SIEVE-sh16", "SIEVE-AD-sh16"]
COLORS = {"LRU": "#6c757d", "SIEVE": "#3a7dc1", "SIEVE-AD": "#d1495b"}
TITLES = {"zipf-0.99": "Zipf 0.99, 1M keys, cache 10%",
          "cluster53-10pct": "Twitter cluster53, cache 10% (~6% misses)",
          "cluster50-1pct": "Twitter cluster50, cache 1% (~55% misses)"}


def base(a):
    return a.replace("-sh16", "")


def main():
    df = pd.read_csv(RES / "bench.csv")
    med = df.groupby(["workload", "algo", "threads"]).median(numeric_only=True).reset_index()
    spread = df.groupby(["workload", "algo", "threads"])["mops"].agg(lambda s: (s.max() - s.min()) / s.median())
    workloads = [w for w in TITLES if w in set(med.workload)]

    L = [f"median of {df.rep.nunique()} runs; {df.ops.iloc[0] // df.threads.iloc[0]:,} ops per thread",
         f"largest (max-min)/median spread over reps: {spread.max():.0%}", ""]
    for w in workloads:
        m = med[med.workload == w]
        L.append(f"== {TITLES[w]} ==")
        L.append("throughput (Mops/s):")
        L.append(m.pivot(index="algo", columns="threads", values="mops").reindex(ORDER).round(1).to_string())
        L.append("p99 latency (us):")
        L.append((m.pivot(index="algo", columns="threads", values="p99_ns").reindex(ORDER) / 1000).round(1).to_string())
        L.append("miss ratio at 16 threads:")
        L.append(m[m.threads == 16].set_index("algo")["miss_ratio"].reindex(ORDER).round(4).to_string())
        t16 = m[m.threads == 16].set_index("algo")
        t1 = m[m.threads == 1].set_index("algo")
        L.append("at 16 threads: "
                 f"SIEVE/LRU = {t16.mops['SIEVE'] / t16.mops['LRU']:.2f}x, "
                 f"SIEVE-sh16/LRU-sh16 = {t16.mops['SIEVE-sh16'] / t16.mops['LRU-sh16']:.2f}x, "
                 f"SIEVE-AD-sh16/LRU-sh16 = {t16.mops['SIEVE-AD-sh16'] / t16.mops['LRU-sh16']:.2f}x, "
                 f"SIEVE-AD-sh16/SIEVE-sh16 = {t16.mops['SIEVE-AD-sh16'] / t16.mops['SIEVE-sh16']:.2f}x")
        L.append("scaling 1 -> 16 threads: " + ", ".join(
            f"{a} {t16.mops[a] / t1.mops[a]:.1f}x" for a in ORDER))
        L.append("")
    (RES / "bench_summary.txt").write_text("\n".join(L) + "\n")
    print("\n".join(L))

    (RES / "figures").mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, len(workloads), figsize=(5 * len(workloads), 4.2))
    for ax, w in zip(axes, workloads):
        m = med[med.workload == w]
        for a in ORDER:
            g = m[m.algo == a].sort_values("threads")
            ax.plot(g.threads, g.mops, marker="o", ms=4, color=COLORS[base(a)],
                    ls="-" if a.endswith("sh16") else "--", lw=2 if a.endswith("sh16") else 1.3,
                    label=a)
        ax.set_xscale("log", base=2)
        ax.set_xticks([1, 2, 4, 8, 16], ["1", "2", "4", "8", "16"])
        ax.set_xlabel("threads")
        ax.set_title(TITLES[w], fontsize=10)
        ax.grid(alpha=0.25)
    axes[0].set_ylabel("throughput (million ops/s)")
    axes[0].legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(RES / "figures/bench_throughput.png", dpi=150)

    fig, axes = plt.subplots(1, len(workloads), figsize=(5 * len(workloads), 3.8))
    for ax, w in zip(axes, workloads):
        m = med[(med.workload == w) & (med.threads == 16)].set_index("algo").reindex(ORDER)
        ax.bar(range(len(ORDER)), m.p99_ns / 1000, color=[COLORS[base(a)] for a in ORDER],
               hatch=["//" if not a.endswith("sh16") else "" for a in ORDER])
        ax.set_xticks(range(len(ORDER)), ORDER, rotation=35, ha="right", fontsize=8)
        ax.set_yscale("log")
        ax.set_title(TITLES[w], fontsize=10)
        ax.grid(alpha=0.25, axis="y")
    axes[0].set_ylabel("p99 latency at 16 threads (us, log)")
    fig.tight_layout()
    fig.savefig(RES / "figures/bench_p99.png", dpi=150)


if __name__ == "__main__":
    main()
