"""
Which traffic properties predict whether SIEVE-AD beats LRU?

A provider cannot run our 9 traces; it has its own logs. This script turns each
trace into a few statistics a provider can compute from a request log
(trace_stats.sh -> results/trace_stats/*.json), and checks which of them line
up with SIEVE-AD's gain over LRU at equal memory (object-count caches,
ghost 0.5x, 16 B ghost entries; byte-limited caches as a second check).

Per (trace, cache size C objects):
  T_C   the LRU "characteristic time": the number of requests in which C
        distinct objects are requested (Che's approximation). An object
        stays in an LRU cache of C objects for about T_C requests.
  h2    share of requests that are an object's 2nd request, arriving within
        T_C of its 1st one: hits that LRU gets because it keeps a new object
        a full T_C, while SIEVE may evict an unvisited new object sooner.
  hk    share of requests that are a 3rd-or-later request within T_C:
        hits on objects that already proved popular (SIEVE protects these).
  s2    = h2 / (h2 + hk): how much of the cache's value comes from
        "second chances" for new objects.
  OHW   share of objects requested only once in the whole trace.

Output: results/predictors_summary.txt, results/figures/predictors.png
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.tree import DecisionTreeClassifier, export_text

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
TIE = 0.01
DATASET = {"cluster": "Twitter", "meta_": "Meta CDN", "wiki_": "Wikimedia CDN"}
COLORS = {"Twitter": "#3a7cc4", "Meta CDN": "#d1495b", "Wikimedia CDN": "#e8a33d"}


def dataset(t):
    return next(v for k, v in DATASET.items() if t.startswith(k))


class Trace:
    def __init__(self, js):
        self.n, self.n_obj = js["n_req"], js["n_obj"]
        self.ohw = js["one_hit_objects"] / js["n_obj"]
        self.size = js["mean_size_per_req"]
        self.one_size = js["one_hit_mean_size"]
        self.reused_size = js["reused_mean_size"]
        self.pop_size = js["popular_req_mean_size"]
        self.pop_share = js["popular_req_share"]
        k = js["bins_per_octave"]
        f, l = np.array(js["first_hist"], float), np.array(js["later_hist"], float)
        self.edge = 2.0 ** ((np.arange(len(f)) + 1) / k)       # upper edge of each bin
        self.c2 = np.cumsum(f) / self.n                         # 2nd requests within d
        self.ck = np.cumsum(l) / self.n                         # later requests within d
        F = self.c2 + self.ck                                   # P(fwd distance <= d)
        width = np.diff(np.concatenate([[1.0], self.edge]))
        self.D = np.cumsum((1 - F) * width)                     # distinct objects in d requests

    def at(self, C):
        """T_C and the shares of requests reused within it."""
        i = min(np.searchsorted(self.D, C), len(self.D) - 1)
        return self.edge[i], self.c2[i], self.ck[i]


def features(stats, df):
    rows = []
    for _, r in df.iterrows():
        t = stats[r.trace]
        C = r.cache_frac * t.n_obj
        T, h2, hk = t.at(C)
        _, h2g, _ = t.at(C * 1.5)
        rows.append({"T_C": T, "h2": h2, "hk": hk, "s2": h2 / max(h2 + hk, 1e-12),
                     "ghost_reach": h2g - h2, "lru_miss_est": 1 - h2 - hk,
                     "ohw": t.ohw, "log_size": np.log10(t.size)})
    return pd.concat([df.reset_index(drop=True), pd.DataFrame(rows)], axis=1)


def object_points():
    df = pd.read_csv(RES / "tradeoff_miss_ratios.csv")
    old = pd.read_csv(HERE.parents[1] / "experiments/results/miss_ratios.csv")
    old = old[old.algo.isin(["LRU", "Sieve"])].replace({"algo": {"Sieve": "SIEVE"}})
    df = pd.concat([old[["trace", "algo", "cache_frac", "miss_ratio"]],
                    df[~df.algo.isin(["LRU", "SIEVE"])]])
    t = df.pivot_table(index=["trace", "cache_frac"], columns="algo",
                       values="miss_ratio").reset_index()
    t["gain"] = (t["LRU-eq-r0.5-G16"] - t["SIEVE-AD-r0.5"]) / t["LRU-eq-r0.5-G16"]
    t["sieve_vs_lru"] = (t["LRU"] - t["SIEVE"]) / t["LRU"]
    t["ad_vs_sieve"] = (t["SIEVE"] - t["SIEVE-AD-r0.5"]) / t["SIEVE"]
    return t[["trace", "cache_frac", "LRU", "gain", "sieve_vs_lru", "ad_vs_sieve"]].dropna()


def byte_points():
    d = pd.read_csv(RES / "bytes_miss_ratios.csv")
    t = d.pivot_table(index=["trace", "cache_frac"], columns="algo",
                      values="miss_ratio").reset_index()
    t["gain"] = (t["LRU-eq"] - t["SIEVE-AD"]) / t["LRU-eq"]
    t["sieve_vs_lru"] = (t["LRU"] - t["SIEVE"]) / t["LRU"]
    t["ad_vs_sieve"] = (t["SIEVE"] - t["SIEVE-AD"]) / t["SIEVE"]
    return t[["trace", "cache_frac", "LRU", "gain", "sieve_vs_lru", "ad_vs_sieve"]].dropna()


def label(g):
    return np.where(g > TIE, "win", np.where(g < -TIE, "loss", "tie"))


def main():
    stats = {p.stem: Trace(json.loads(p.read_text()))
             for p in sorted((RES / "trace_stats").glob("*.json"))}
    L = ["Which traffic properties predict SIEVE-AD's gain over LRU (equal memory)?", ""]

    L.append("Per-trace statistics (whole trace):")
    L.append(f"  {'trace':<11} {'requests':>11} {'objects':>11} {'one-hit objs':>12} {'mean size':>11} "
             f"{'one-hit obj size':>16} {'reused obj size':>15} {'popular req size':>16} {'popular req share':>17}")
    for k, t in stats.items():
        L.append(f"  {k:<11} {t.n:11d} {t.n_obj:11d} {t.ohw:12.1%} {t.size:11.0f} "
                 f"{t.one_size:16.0f} {t.reused_size:15.0f} {t.pop_size:16.0f} {t.pop_share:17.1%}")
    L.append("  (popular = objects requested at least 10 times; their request-weighted mean size)")
    L.append("")

    o = features(stats, object_points())
    o["dataset"] = o.trace.map(dataset)
    b = features(stats, byte_points())
    b["dataset"] = b.trace.map(dataset)

    # Che check: does T_C model the cache? (estimated vs simulated LRU miss ratio)
    rho = spearmanr(o.lru_miss_est, o.LRU).statistic
    err = (o.lru_miss_est - o.LRU).abs()
    L.append(f"Model check: estimated vs simulated LRU miss ratio, Spearman {rho:.3f}, "
             f"median abs error {err.median():.3f}, 90th pct {err.quantile(.9):.3f}")
    L.append("")

    feats = ["s2", "h2", "hk", "ghost_reach", "ohw", "log_size", "LRU"]
    L.append("Spearman correlation with the gain (object-count caches, 180 points):")
    L.append(f"  {'feature':<12} {'SIEVE-AD vs LRU-eq':>19} {'SIEVE vs LRU':>13} {'AD vs SIEVE':>12}")
    for f in feats:
        L.append(f"  {f:<12} {spearmanr(o[f], o.gain).statistic:19.2f} "
                 f"{spearmanr(o[f], o.sieve_vs_lru).statistic:13.2f} "
                 f"{spearmanr(o[f], o.ad_vs_sieve).statistic:12.2f}")
    L.append("")

    # A small decision tree, scored by leaving one whole trace out at a time
    # (the honest test: could a provider with an unseen trace use the rule?).
    X = ["s2", "LRU", "ohw", "log_size"]
    y = label(o.gain)
    pred = np.empty(len(o), dtype=object)
    for tr in o.trace.unique():
        m = o.trace == tr
        clf = DecisionTreeClassifier(max_depth=2, min_samples_leaf=10, random_state=0)
        clf.fit(o.loc[~m, X], y[~m])
        pred[m] = clf.predict(o.loc[m, X])
    acc = (pred == y).mean()
    costly = ((pred == "win") & (y == "loss")).sum()
    missed = ((pred != "win") & (y == "win")).sum()
    base = (y == pd.Series(y).mode()[0]).mean()
    L.append(f"Depth-2 tree on {X}, leave-one-trace-out:")
    L.append(f"  accuracy {acc:.1%} (always guessing the commonest class: {base:.1%}); "
             f"predicted win but lost: {costly}; missed wins: {missed}")
    clf = DecisionTreeClassifier(max_depth=2, min_samples_leaf=10, random_state=0).fit(o[X], y)
    L.append("  tree fitted on all points:")
    L += ["    " + s for s in export_text(clf, feature_names=X).splitlines()]
    L.append("")

    # Simple threshold rules a provider can apply by hand
    L.append("Gain by s2 band (share of LRU hits that are an object's 2nd request):")
    for name, d in (("object-count", o), ("byte-limited", b)):
        L.append(f"  {name} caches:")
        bands = pd.cut(d.s2, [0, .1, .2, .3, .5, 1.0])
        for band, g in d.groupby(bands, observed=True):
            lab = label(g.gain)
            L.append(f"    s2 {str(band):<12} n={len(g):3d}  mean gain {g.gain.mean():+6.2%}  "
                     f"W/T/L {(lab == 'win').sum():3d}/{(lab == 'tie').sum():3d}/{(lab == 'loss').sum():3d}  "
                     f"worst {g.gain.min():+6.2%}  traces {','.join(sorted(g.trace.unique()))}")
    L.append("")
    L.append("Gain by one-hit-wonder share (objects requested only once):")
    for name, d in (("object-count", o), ("byte-limited", b)):
        L.append(f"  {name} caches:")
        for band, g in d.groupby(pd.cut(d.ohw, [0, .3, 1.0]), observed=True):
            lab = label(g.gain)
            L.append(f"    OHW {str(band):<11} n={len(g):3d}  mean gain {g.gain.mean():+6.2%}  "
                     f"W/T/L {(lab == 'win').sum():3d}/{(lab == 'tie').sum():3d}/{(lab == 'loss').sum():3d}  "
                     f"worst {g.gain.min():+6.2%}  traces {','.join(sorted(g.trace.unique()))}")
    L.append("")
    for name, d in (("object-count", o), ("byte-limited", b)):
        L.append(f"  {name}: SIEVE-AD's gain over LRU vs SIEVE's gain over LRU, Spearman "
                 f"{spearmanr(d.gain, d.sieve_vs_lru).statistic:.2f}; points where SIEVE loses >1% to LRU: "
                 f"{(d.sieve_vs_lru < -TIE).sum()}, SIEVE-AD still loses >1% at "
                 f"{((d.sieve_vs_lru < -TIE) & (d.gain < -TIE)).sum()} of them")
    L.append("")
    L.append("Size check, traces with many one-hit objects (OHW > 30%): size ratio = popular-request")
    L.append("mean size / one-hit object mean size. SIEVE's win is evicting one-hit objects fast; in a")
    L.append("byte-limited cache that frees little space when one-hit objects are small.")
    L.append(f"  {'trace':<11} {'OHW':>6} {'size ratio':>10} {'gain, object caches':>20} {'gain, byte caches':>18}")
    hi = sorted((t.pop_size / t.one_size, k) for k, t in stats.items() if t.ohw > .3)
    for ratio, k in hi:
        L.append(f"  {k:<11} {stats[k].ohw:6.1%} {ratio:10.1f} {o[o.trace == k].gain.mean():+20.2%} "
                 f"{b[b.trace == k].gain.mean():+18.2%}")
    L.append("")
    L.append("Gain by LRU miss ratio (how small the cache is for the workload):")
    for name, d in (("object-count", o), ("byte-limited", b)):
        L.append(f"  {name} caches:")
        for band, g in d.groupby(pd.cut(d.LRU, [0, .1, .3, .5, .7, 1.0]), observed=True):
            lab = label(g.gain)
            L.append(f"    LRU miss {str(band):<12} n={len(g):3d}  mean gain {g.gain.mean():+6.2%}  "
                     f"W/T/L {(lab == 'win').sum():3d}/{(lab == 'tie').sum():3d}/{(lab == 'loss').sum():3d}  "
                     f"worst {g.gain.min():+6.2%}")
    L.append("")

    L.append("Per trace (object-count caches): mean s2 over sizes, gain mean / worst / best:")
    for tr, g in o.groupby("trace"):
        L.append(f"  {tr:<11} s2 {g.s2.mean():.2f}  OHW {g.ohw.iloc[0]:5.1%}  gain {g.gain.mean():+6.2%} "
                 f"{g.gain.min():+6.2%} {g.gain.max():+6.2%}   SIEVE vs LRU {g.sieve_vs_lru.mean():+6.2%}")
    L.append("Per trace (byte-limited caches):")
    for tr, g in b.groupby("trace"):
        L.append(f"  {tr:<11} s2 {g.s2.mean():.2f}  gain {g.gain.mean():+6.2%} "
                 f"{g.gain.min():+6.2%} {g.gain.max():+6.2%}   SIEVE vs LRU {g.sieve_vs_lru.mean():+6.2%}")

    fig, axes = plt.subplots(1, 3, figsize=(15, 4.3))
    for ax, (x, xl) in zip(axes, (("s2", "s2: share of LRU hits that are 2nd requests"),
                                  ("LRU", "LRU miss ratio (small cache -> high)"),
                                  ("ohw", "one-hit-wonder share of objects"))):
        for ds, g in o.groupby("dataset"):
            ax.scatter(g[x], g.gain * 100, s=14, color=COLORS[ds], label=ds, alpha=.8)
        ax.axhline(0, color="black", lw=.7)
        ax.set_xlabel(xl)
        ax.grid(alpha=.3)
    axes[0].set_ylabel("SIEVE-AD gain vs LRU, equal memory (%)")
    axes[0].legend(frameon=False)
    fig.suptitle("What predicts SIEVE-AD's gain over LRU (9 traces x 20 cache sizes, object-count caches)")
    fig.tight_layout()
    fig.savefig(RES / "figures/predictors.png", dpi=150)

    out = "\n".join(L) + "\n"
    (RES / "predictors_summary.txt").write_text(out, encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
