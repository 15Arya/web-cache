#!/usr/bin/env python3
"""
Cache-size sensitivity sweep for SIEVE vs LRU/FIFO/CLOCK using libCacheSim.

For every trace in ../traces, runs `cachesim` once per algorithm across a
log-spaced grid of cache sizes (expressed as a fraction of the trace's working
set, i.e. number of unique objects) and collects object miss ratios into
results/miss_ratios.csv.

Raw cachesim output is kept under results/raw/ so the sweep can be resumed:
any (trace, algorithm) pair whose raw file already exists is skipped.

Needs the cachesim binary, built by ../setup.sh (Linux, macOS, or WSL on
Windows). Set the CACHESIM environment variable to use a binary elsewhere.

Usage:
    python3 run_sweep.py                 # all traces in ../traces
    python3 run_sweep.py cluster26 meta  # only traces whose name contains a pattern
    python3 run_sweep.py --force         # re-run even if raw output exists
"""
import csv
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # ACN project/
CACHESIM = Path(os.environ.get("CACHESIM", ROOT / "libCacheSim/_build/bin/cachesim"))
TRACE_DIR = ROOT / "traces"
OUT_DIR = Path(__file__).resolve().parent / "results"
RAW_DIR = OUT_DIR / "raw"

ALGOS = ["lru", "fifo", "clock", "sieve"]

# Cache size as a fraction of the working set (unique objects), log-spaced
# from 0.01% to 80%.  The paper mostly reports 0.1% and 10%; we sweep densely
# around and between those points to locate crossovers.
CACHE_FRACS = [
    0.0001, 0.0002, 0.0005,
    0.001, 0.002, 0.003, 0.005, 0.0075,
    0.01, 0.02, 0.03, 0.05, 0.075,
    0.1, 0.15, 0.2, 0.3, 0.4, 0.6, 0.8,
]

# Match the paper's main evaluation: every object counts as size 1, so
# "miss ratio" is the object (request) miss ratio.
IGNORE_OBJ_SIZE = True
NUM_THREADS = os.cpu_count() or 4   # threads only parallelise cache sizes; results are identical

RESULT_RE = re.compile(
    r"^(?P<path>.+?) (?P<algo>\S+) cache size\s+(?P<size>\d+), "   # path may contain spaces
    r"(?P<nreq>\d+) req, miss ratio (?P<mr>[\d.]+)"
)
# Large traces print "estimated working set size (0.09 sample ratio): N object"
WSS_RE = re.compile(r"working set size(?: \([^)]*\))?: (\d+) object")


def dataset_of(trace_name: str) -> str:
    if trace_name.startswith("cluster"):
        return "Twitter"
    if trace_name.startswith("meta_"):
        return "MetaCDN"
    if trace_name.startswith("wiki"):
        return "Wikimedia"
    return "Other"


def trace_name_of(path: Path) -> str:
    return path.name.split(".")[0]


def run_one(trace: Path, algo: str, force: bool) -> Path:
    raw = RAW_DIR / f"{trace_name_of(trace)}__{algo}.txt"
    if raw.exists() and not force:
        return raw
    if not CACHESIM.is_file():
        sys.exit(f"cachesim not found at {CACHESIM}; run ../setup.sh first (on Windows, inside WSL)")
    cmd = [
        str(CACHESIM), str(trace), "oracleGeneral", algo,
        ",".join(str(f) for f in CACHE_FRACS),
        "--num-thread", str(NUM_THREADS),
        "-o", str(RAW_DIR / f"{trace_name_of(trace)}__{algo}.cachesim"),
    ]
    if IGNORE_OBJ_SIZE:
        cmd += ["--ignore-obj-size", "1"]
    t0 = time.time()
    proc = subprocess.run(cmd, capture_output=True, text=True)
    out = proc.stdout + proc.stderr
    if proc.returncode != 0:
        raise RuntimeError(f"cachesim failed on {trace.name} {algo}:\n{out[-2000:]}")
    tmp = raw.with_suffix(".tmp")
    tmp.write_text(out)
    tmp.rename(raw)                      # only mark done once fully written
    print(f"  {algo:<6} {time.time() - t0:6.1f}s", flush=True)
    return raw


def parse_raw(raw: Path, trace: str):
    text = raw.read_text()
    wss = int(WSS_RE.search(text).group(1))
    rows = [m.groupdict() for line in text.splitlines() if (m := RESULT_RE.match(line))]
    if len(rows) != len(CACHE_FRACS):
        raise RuntimeError(f"{raw.name}: expected {len(CACHE_FRACS)} results, got {len(rows)}")
    # cachesim prints sizes in the order given, which is CACHE_FRACS order
    for frac, r in zip(CACHE_FRACS, rows):
        yield {
            "dataset": dataset_of(trace),
            "trace": trace,
            "algo": r["algo"],
            "cache_frac": frac,
            "cache_size": int(r["size"]),
            "wss_objects": wss,
            "n_req": int(r["nreq"]),
            "miss_ratio": float(r["mr"]),
        }


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    force = "--force" in sys.argv
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    # Skip files still being downloaded (curl writes in place; check size is stable)
    traces = sorted(TRACE_DIR.glob("*.zst"), key=lambda p: p.stat().st_size)
    if args:
        traces = [t for t in traces if any(a in t.name for a in args)]

    for trace in traces:
        name = trace_name_of(trace)
        print(f"[{dataset_of(name)}] {name} ({trace.stat().st_size / 1e6:.0f} MB)", flush=True)
        for algo in ALGOS:
            run_one(trace, algo, force)

    # Rebuild the combined CSV from every raw file on disk
    rows = []
    for raw in sorted(RAW_DIR.glob("*__*.txt")):
        trace = raw.stem.split("__")[0]
        rows.extend(parse_raw(raw, trace))
    out_csv = OUT_DIR / "miss_ratios.csv"
    with out_csv.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} rows -> {out_csv}")


if __name__ == "__main__":
    main()
