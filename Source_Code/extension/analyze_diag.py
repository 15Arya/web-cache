"""
Step 1 analysis: join SIEVE's diagnostic counters (results/diag/*.txt) with the
original sweep's SIEVE-vs-LRU outcome at each (trace, size), and compare the
points where SIEVE loses to LRU with the ones where it wins.

Output: results/diagnosis.csv, results/diagnosis_summary.txt,
        results/figures/diag_ghost_misses.png
"""
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
SWEEP = HERE.parent / "experiments/results/sieve_vs_lru.csv"

DIAG_RE = re.compile(
    r"^DIAG \S+ size (?P<size>\d+) req (?P<req>\d+) miss (?P<miss>\d+) mr (?P<mr>[\d.]+) "
    r"ghost_new (?P<gn>\d+) ghost_old (?P<go>\d+) ghost_new_frac_of_miss (?P<gnf>[\d.]+) "
    r"ghost_old_frac_of_miss (?P<gof>[\d.]+) evict_new_frac (?P<enf>[\d.]+) "
    r"new_age_hist (?P<nah>[\d. ]+?) ghost_new_age_hist (?P<gah>[\d. ]+?) protect_frac"
)
AGE_LABELS = ["<0.25C", "0.25-0.5C", "0.5-1C", "1-2C", ">2C"]


def load_diag():
    rows = []
    for f in sorted((RES / "diag").glob("*.txt")):
        for line in f.read_text().splitlines():
            m = DIAG_RE.match(line)
            if not m:
                continue
            d = m.groupdict()
            r = {"trace": f.stem, "cache_size": int(d["size"]), "sieve_mr": float(d["mr"]),
                 "ghost_new_of_miss": float(d["gnf"]), "ghost_old_of_miss": float(d["gof"]),
                 "evict_new_frac": float(d["enf"])}
            for lab, v in zip(AGE_LABELS, d["nah"].split()):
                r[f"new_evicted_age_{lab}"] = float(v)
            # share of never-hit objects evicted before half a cache-length of insertions
            r["new_evicted_before_half_C"] = sum(float(v) for v in d["nah"].split()[:2])
            rows.append(r)
    return pd.DataFrame(rows).sort_values(["trace", "cache_size"])


def main():
    diag = load_diag()
    # sizes with no evictions print no DIAG line, so join on the cache size
    # (from the sweep's miss_ratios.csv), not on position
    sizes = pd.read_csv(SWEEP.parent / "miss_ratios.csv")
    sizes = sizes[sizes.algo == "Sieve"][["trace", "cache_frac", "cache_size"]]
    sweep = pd.read_csv(SWEEP).merge(sizes, on=["trace", "cache_frac"])
    df = diag.merge(sweep[["trace", "cache_size", "cache_frac", "LRU", "Sieve", "improvement", "outcome"]],
                    on=["trace", "cache_size"])
    bad = (df["sieve_mr"] - df["Sieve"]).abs().max()
    df.to_csv(RES / "diagnosis.csv", index=False)

    cols = ["ghost_new_of_miss", "ghost_old_of_miss", "evict_new_frac", "new_evicted_before_half_C"]
    summary = df.groupby("outcome")[cols].mean()
    lines = [f"max |diag SIEVE mr - sweep SIEVE mr| = {bad:.4f} (should be ~0)", "",
             "Mean over (trace, size) points, grouped by the original SIEVE-vs-LRU outcome:",
             summary.round(4).to_string(), "",
             "Losing points:",
             df[df.outcome == "LRU better"][["trace", "cache_frac", "LRU", "Sieve"] + cols]
             .round(4).to_string(index=False)]
    (RES / "diagnosis_summary.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))

    (RES / "figures").mkdir(parents=True, exist_ok=True)
    # x: mode A (dropped before ever being hit), y: mode B (had been hit, still
    # dropped); each point is one (trace, size), coloured by SIEVE vs LRU
    fig, ax = plt.subplots(figsize=(7, 4.6))
    colors = {"SIEVE better": "#2a9d8f", "tie": "#b0b0b0", "LRU better": "#e76f51"}
    for oc in ["tie", "SIEVE better", "LRU better"]:
        g = df[df.outcome == oc]
        ax.scatter(g["ghost_new_of_miss"] * 100, g["ghost_old_of_miss"] * 100, s=24,
                   color=colors[oc], label=oc, alpha=0.85)
    ax.set_xlabel("misses on recently evicted objects never hit in cache (% of misses)")
    ax.set_ylabel("misses on recently evicted objects\nthat had been hit (% of misses)")
    ax.set_title("SIEVE misses that a ghost list of evicted keys would catch")
    ax.legend(frameon=False)
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(RES / "figures/diag_ghost_misses.png", dpi=160)


if __name__ == "__main__":
    main()
