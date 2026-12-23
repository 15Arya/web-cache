#!/usr/bin/env python3
"""
Tradeoff experiments for SIEVE-AD (answers "what does the ghost list cost?").

  ghost phase: SIEVE-AD with a smaller ghost list, ghost-ratio in GHOST_RATIOS
               (ghost-ratio 1.0 is the original SIEVE-AD run, reused from
               ../results/raw).
  eq phase:    plain SIEVE given the ghost's memory as extra cache space
               ("equal memory"). For each ghost ratio r, SIEVE runs at
               cache size C * (1 + r * G / (S + M)), where
                 S = the trace's mean object size (results/obj_sizes.csv),
                 M = per-object metadata of a cached object,
                 G = bytes per ghost entry.
               SIEVE-AD(r) at size C and SIEVE-eq(r) then use the same memory.

Run inside WSL after ../build.sh and obj_sizes.sh:

    python3 run_tradeoff.py --phase=ghost
    python3 run_tradeoff.py --phase=eq
    python3 run_tradeoff.py --phase=lrueq    # LRU with the ghost's memory added
    python3 run_tradeoff.py --phase=csv      # just rebuild the CSV
"""
import csv
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import run_eval as E  # noqa: E402  (reuse paths, sizes and the parser)

OUT_DIR = HERE / "results"
RAW_DIR = OUT_DIR / "raw"
GHOST_RATIOS = [0.05, 0.1, 0.25, 0.5, 1.0]

# memory model (bytes), see README.md
META_BYTES = 32       # cached object: 8 B key + 16 B list prev/next + 8 B hash slot
GHOST_BYTES = {"G16": 16,   # 8 B key in a ring buffer + 8 B hash slot (realistic)
               "G32": 32}   # pessimistic: ghost entry as large as cache metadata
BIG = ("meta_", "wiki_")


def obj_sizes():
    with (OUT_DIR / "obj_sizes.csv").open() as f:
        return {r["trace"]: float(r["mean_size_per_obj"]) for r in csv.DictReader(f)}


def overhead(r, size, g):
    """ghost memory as a fraction of cache memory"""
    return r * GHOST_BYTES[g] / (size + META_BYTES)


def jobs(phase, trace, sizes):
    if phase == "ghost":
        for r in GHOST_RATIOS[:-1]:
            yield f"SIEVE-AD-r{r}", "sieve-ad", f"mode=2,ghost-ratio={r}", E.CACHE_FRACS
    elif phase == "eq":
        for g in GHOST_BYTES:
            for r in GHOST_RATIOS:
                if g == "G32" and r != 1.0:
                    continue
                o = overhead(r, sizes[trace], g)
                yield f"SIEVE-eq-r{r}-{g}", "sieve", None, [f * (1 + o) for f in E.CACHE_FRACS]
    elif phase == "lrueq":
        # LRU given SIEVE-AD's ghost memory: the fair "replace LRU?" comparison
        for g, r in (("G16", 0.5), ("G32", 0.5), ("G32", 1.0)):
            o = overhead(r, sizes[trace], g)
            yield f"LRU-eq-r{r}-{g}", "lru", None, [f * (1 + o) for f in E.CACHE_FRACS]


def run(trace_file, trace, label, algo, params, fracs, force):
    raw = RAW_DIR / f"{trace}__{label}.txt"
    if raw.exists() and not force:
        return
    threads = 4 if trace.startswith(BIG) else E.NUM_THREADS
    cmd = [str(E.CACHESIM), str(trace_file), "oracleGeneral", algo,
           ",".join(f"{f:.10f}" for f in fracs),
           "--ignore-obj-size", "1", "--num-thread", str(threads)]
    if params:
        cmd += ["-e", params]
    t0 = time.time()
    proc = subprocess.run(cmd, capture_output=True, text=True)
    out = proc.stdout + proc.stderr
    if proc.returncode != 0:
        raise RuntimeError(f"cachesim failed on {trace} {label}:\n{out[-2000:]}")
    keep = [l for l in out.splitlines() if E.RESULT_RE.match(l) or E.WSS_RE.search(l)]
    tmp = raw.with_suffix(".tmp")
    tmp.write_text("\n".join(keep) + "\n")
    tmp.rename(raw)
    print(f"  {label:<20} {time.time() - t0:7.1f}s", flush=True)


def build_csv():
    sizes = obj_sizes() if (OUT_DIR / "obj_sizes.csv").exists() else {}
    rows = []
    srcs = list(RAW_DIR.glob("*__*.txt"))
    # baselines from the main evaluation
    srcs += [p for p in E.RAW_DIR.glob("*__*.txt")
             if p.stem.split("__")[1] in ("SIEVE", "SIEVE-AD", "LRU", "S3-FIFO", "ARC")]
    for raw in sorted(srcs):
        trace, label = raw.stem.split("__")
        for row in E.parse(raw, trace, label):
            row["algo"] = "SIEVE-AD-r1.0" if label == "SIEVE-AD" else label
            row["mean_obj_size"] = sizes.get(trace, "")
            rows.append(row)
    out = OUT_DIR / "tradeoff_miss_ratios.csv"
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} rows -> {out}")


def main():
    phase = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--phase=")), "csv")
    force = "--force" in sys.argv
    pats = [a for a in sys.argv[1:] if not a.startswith("--")]
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    if phase != "csv":
        sizes = obj_sizes() if phase in ("eq", "lrueq") else None
        traces = sorted(E.TRACE_DIR.glob("*.zst"), key=lambda p: p.stat().st_size)
        if pats:
            traces = [t for t in traces if any(p in t.name for p in pats)]
        for tf in traces:
            trace = tf.name.split(".")[0]
            print(f"[{E.dataset_of(trace)}] {trace}", flush=True)
            for label, algo, params, fracs in jobs(phase, trace, sizes):
                run(tf, trace, label, algo, params, fracs, force)
    build_csv()


if __name__ == "__main__":
    main()
