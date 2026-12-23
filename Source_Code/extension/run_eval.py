#!/usr/bin/env python3
"""
Step 2 (evaluation): replay every trace through LRU, ARC, S3-FIFO, SIEVE and
our two variants (SIEVE-G = sieve-ad mode=1, SIEVE-AD = sieve-ad mode=2) at the
same 20 cache sizes as the original sweep, and collect object miss ratios into
results/eval_miss_ratios.csv.

Run inside WSL/Linux after build.sh. Raw cachesim output goes to results/raw/;
a (trace, algorithm) pair whose raw file exists is skipped unless --force.

    python3 run_eval.py                  # all traces
    python3 run_eval.py cluster26 --force
    python3 run_eval.py --algos=SIEVE-G,SIEVE-AD
"""
import csv
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHESIM = Path(os.environ.get("CACHESIM", Path.home() / "sieve/libCacheSim/_build/bin/cachesim"))
TRACE_DIR = Path(os.environ.get("TRACES", Path.home() / "sieve/traces"))
OUT_DIR = HERE / "results"
RAW_DIR = OUT_DIR / "raw"
# each thread holds one cache at a time; on the big Meta/Wiki traces 16 threads
# ran out of memory with 11 GB, so lower this (NUM_THREADS=4) for those
NUM_THREADS = int(os.environ.get("NUM_THREADS", os.cpu_count() or 4))

# label -> (cachesim algorithm name, -e parameters)
ALGOS = {
    "LRU": ("lru", None),
    "ARC": ("arc", None),
    "S3-FIFO": ("s3fifo", None),
    "SIEVE": ("sieve", None),
    "SIEVE-G": ("sieve-ad", "mode=1"),
    "SIEVE-AD": ("sieve-ad", "mode=2"),
}

CACHE_FRACS = [
    0.0001, 0.0002, 0.0005,
    0.001, 0.002, 0.003, 0.005, 0.0075,
    0.01, 0.02, 0.03, 0.05, 0.075,
    0.1, 0.15, 0.2, 0.3, 0.4, 0.6, 0.8,
]

RESULT_RE = re.compile(
    r"^(?P<path>.+?) (?P<algo>\S+) cache size\s+(?P<size>\d+),\s+"
    r"(?P<nreq>\d+) req, miss ratio (?P<mr>[\d.]+)"
)
WSS_RE = re.compile(r"working set size(?: \([^)]*\))?: (\d+) object")


def dataset_of(trace):
    if trace.startswith("cluster"):
        return "Twitter"
    if trace.startswith("meta_"):
        return "MetaCDN"
    return "Wikimedia" if trace.startswith("wiki") else "Other"


def raw_path(trace, label):
    return RAW_DIR / f"{trace}__{label}.txt"


def run_one(trace_file, trace, label, force):
    raw = raw_path(trace, label)
    if raw.exists() and not force:
        return
    algo, params = ALGOS[label]
    cmd = [str(CACHESIM), str(trace_file), "oracleGeneral", algo,
           ",".join(str(f) for f in CACHE_FRACS),
           "--ignore-obj-size", "1", "--num-thread", str(NUM_THREADS)]
    if params:
        cmd += ["-e", params]
    t0 = time.time()
    proc = subprocess.run(cmd, capture_output=True, text=True)
    out = proc.stdout + proc.stderr
    if proc.returncode != 0:
        raise RuntimeError(f"cachesim failed on {trace} {label}:\n{out[-2000:]}")
    keep = [l for l in out.splitlines() if RESULT_RE.match(l) or WSS_RE.search(l)]
    tmp = raw.with_suffix(".tmp")
    tmp.write_text("\n".join(keep) + "\n")
    tmp.rename(raw)
    print(f"  {label:<9} {time.time() - t0:6.1f}s", flush=True)


def parse(raw, trace, label):
    text = raw.read_text()
    wss = int(WSS_RE.search(text).group(1))
    rows = [m.groupdict() for l in text.splitlines() if (m := RESULT_RE.match(l))]
    if len(rows) != len(CACHE_FRACS):
        raise RuntimeError(f"{raw.name}: expected {len(CACHE_FRACS)} results, got {len(rows)}")
    # cachesim may print sizes out of order when using threads; sort by size
    rows.sort(key=lambda r: int(r["size"]))
    for frac, r in zip(CACHE_FRACS, rows):
        yield {"dataset": dataset_of(trace), "trace": trace, "algo": label,
               "cache_frac": frac, "cache_size": int(r["size"]), "wss_objects": wss,
               "n_req": int(r["nreq"]), "miss_ratio": float(r["mr"])}


def main():
    pats = [a for a in sys.argv[1:] if not a.startswith("--")]
    force = "--force" in sys.argv
    only = [a.split("=", 1)[1].split(",") for a in sys.argv[1:] if a.startswith("--algos=")]
    labels = only[0] if only else list(ALGOS)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    traces = sorted(TRACE_DIR.glob("*.zst"), key=lambda p: p.stat().st_size)
    if pats:
        traces = [t for t in traces if any(p in t.name for p in pats)]
    for tf in traces:
        trace = tf.name.split(".")[0]
        print(f"[{dataset_of(trace)}] {trace}", flush=True)
        for label in labels:
            run_one(tf, trace, label, force)

    rows = []
    for raw in sorted(RAW_DIR.glob("*__*.txt")):
        trace, label = raw.stem.split("__")
        if label in ALGOS:
            rows.extend(parse(raw, trace, label))
    out = OUT_DIR / "eval_miss_ratios.csv"
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} rows -> {out}")


if __name__ == "__main__":
    main()
