#!/usr/bin/env python3
"""
Byte-limited caches: real web caches (CDNs, proxies) are limited by bytes,
not by object count. Every other experiment ran with --ignore-obj-size 1. This
one runs LRU, SIEVE and SIEVE-AD with real object sizes, cache size = a
fraction of the trace's working set in BYTES, and reports both the request
miss ratio (backend load) and the byte miss ratio (backend bandwidth).

  LRU-eq   LRU given SIEVE-AD's ghost memory as extra cache space:
           C x (1 + 0.5 x 16 B / mean object size); object bytes are the only
           thing a byte-limited cache counts, so no per-object metadata here.

Run inside WSL after ../build.sh (SieveAdaptive.c must have the byte-mode
window fix) and obj_sizes.sh:
    python3 run_bytes.py            # all traces; or pass name patterns
Output: results/bytes_raw/*.txt, results/bytes_miss_ratios.csv
"""
import csv
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import run_eval as E  # noqa: E402

OUT = HERE / "results"
RAW = OUT / "bytes_raw"
FRACS = [0.0005, 0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.4]
GHOST_R, GHOST_B = 0.5, 16
LINE = re.compile(r" cache size\s+(?P<size>[\d.]+)(?P<unit>[KMGT]?i?B)?,\s+(?P<nreq>\d+) req, "
                  r"miss ratio (?P<mr>[\d.]+), byte miss ratio (?P<bmr>[\d.]+)")
UNIT = {None: 1, "B": 1, "KiB": 2**10, "MiB": 2**20, "GiB": 2**30, "TiB": 2**40}


def jobs(s_obj):
    yield "LRU", "lru", None, FRACS
    yield "SIEVE", "sieve", None, FRACS
    yield "SIEVE-AD", "sieve-ad", f"mode=2,ghost-ratio={GHOST_R}", FRACS
    o = GHOST_R * GHOST_B / s_obj
    yield "LRU-eq", "lru", None, [f * (1 + o) for f in FRACS]


def run(tf, trace, label, algo, params, fracs):
    raw = RAW / f"{trace}__{label}.txt"
    if raw.exists():
        return
    threads = 4 if trace.startswith(("meta_", "wiki_")) else E.NUM_THREADS
    cmd = [str(E.CACHESIM), str(tf), "oracleGeneral", algo,
           ",".join(f"{f:.10f}" for f in fracs), "--num-thread", str(threads)]
    if params:
        cmd += ["-e", params]
    t0 = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True)
    out = p.stdout + p.stderr
    keep = [l for l in out.splitlines() if LINE.search(l)]
    if p.returncode != 0 or len(keep) != len(fracs):
        raise RuntimeError(f"{trace} {label}: rc {p.returncode}, {len(keep)} results\n{out[-1500:]}")
    raw.write_text("\n".join(keep) + "\n")
    print(f"  {label:<9} {time.time() - t0:7.1f}s", flush=True)


def build_csv():
    rows = []
    for raw in sorted(RAW.glob("*__*.txt")):
        trace, label = raw.stem.split("__")
        res = []
        for l in raw.read_text().splitlines():
            m = LINE.search(l)
            res.append((float(m["size"]) * UNIT[m["unit"]], float(m["mr"]), float(m["bmr"])))
        res.sort()  # threads print out of order; sizes grow with the fraction
        for f, (_, mr, bmr) in zip(FRACS, res):
            rows.append({"trace": trace, "algo": label, "cache_frac": f,
                         "miss_ratio": mr, "byte_miss_ratio": bmr})
    with (OUT / "bytes_miss_ratios.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} rows")


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    with (OUT / "obj_sizes.csv").open() as f:
        sizes = {r["trace"]: float(r["mean_size_per_obj"]) for r in csv.DictReader(f)}
    pats = sys.argv[1:]
    traces = sorted(E.TRACE_DIR.glob("*.zst"), key=lambda p: p.stat().st_size)
    if pats:
        traces = [t for t in traces if any(p in t.name for p in pats)]
    for tf in traces:
        trace = tf.name.split(".")[0]
        print(f"[{E.dataset_of(trace)}] {trace}", flush=True)
        for label, algo, params, fracs in jobs(sizes[trace]):
            run(tf, trace, label, algo, params, fracs)
    build_csv()


if __name__ == "__main__":
    main()
