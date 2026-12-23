"""Rebuild results/eval_miss_ratios.csv from whatever raw runs exist (any OS)."""
import csv

import run_eval as r

rows = []
for p in sorted(r.RAW_DIR.glob("*__*.txt")):
    trace, label = p.stem.split("__")
    rows.extend(r.parse(p, trace, label))
with (r.OUT_DIR / "eval_miss_ratios.csv").open("w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print(f"{len(rows)} rows")
