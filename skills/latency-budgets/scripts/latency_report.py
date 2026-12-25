#!/usr/bin/env python3
"""Percentiles from raw latency samples, checked against a latency budget.

Standard library only. Reads one number per line (milliseconds) from a file or stdin,
or one column of a CSV with --csv-column. Prints count, mean, p50/p90/p95/p99/p99.9/max,
and optionally:

  --budget p95=300 --budget p99=800   fail (exit 1) if a percentile exceeds its budget
  --fanout 20                          show how per-call tail latency compounds when one
                                       request waits for N parallel calls

Usage:
  python3 latency_report.py samples.txt --budget p99=500
  python3 latency_report.py access.csv --csv-column duration_ms --budget p95=250 --fanout 10
  some_command | python3 latency_report.py -

Exit: 0 within budget, 1 budget exceeded, 2 bad input.
"""
from __future__ import annotations

import argparse
import csv
import math
import statistics
import sys

PCTS = [50, 90, 95, 99, 99.9]


def percentile(sorted_vals: list[float], p: float) -> float:
    """Nearest-rank percentile: the smallest value with at least p% of samples at or below it."""
    if not sorted_vals:
        raise ValueError("no samples")
    rank = max(1, math.ceil(p / 100 * len(sorted_vals)))
    return sorted_vals[rank - 1]


def read_samples(path: str, column: str | None) -> list[float]:
    fh = sys.stdin if path == "-" else open(path, newline="", encoding="utf-8")
    vals: list[float] = []
    with fh:
        if column:
            for row in csv.DictReader(fh):
                try:
                    vals.append(float(row[column]))
                except (KeyError, TypeError, ValueError):
                    continue
        else:
            for line in fh:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                try:
                    vals.append(float(line))
                except ValueError:
                    continue
    return vals


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("path", help="file with samples in ms, or - for stdin")
    ap.add_argument("--csv-column", help="read this column from a CSV with a header row")
    ap.add_argument("--budget", action="append", default=[], help="e.g. p95=300 (ms); repeatable")
    ap.add_argument("--fanout", type=int, help="number of parallel calls one request waits for")
    a = ap.parse_args()

    vals = sorted(read_samples(a.path, a.csv_column))
    if len(vals) < 2:
        print("need at least 2 numeric samples", file=sys.stderr)
        return 2

    res = {f"p{p:g}": percentile(vals, p) for p in PCTS}
    res["max"] = vals[-1]
    print(f"samples={len(vals)} mean={statistics.fmean(vals):.1f} ms")
    for k, v in res.items():
        print(f"  {k:>6}: {v:10.1f} ms")
    if len(vals) < 1000:
        print("  note: fewer than 1,000 samples; p99 and above are unreliable")

    failed = 0
    for b in a.budget:
        key, _, limit = b.partition("=")
        key = key.strip().lower()
        if key not in res or not limit:
            print(f"bad budget '{b}'; use one of {', '.join(res)}=<ms>", file=sys.stderr)
            return 2
        ok = res[key] <= float(limit)
        failed += not ok
        print(f"budget {key} <= {float(limit):g} ms: {'ok' if ok else 'EXCEEDED'} ({res[key]:.1f} ms)")

    if a.fanout:
        n = a.fanout
        print(f"\nfan-out {n}: chance a request waits on at least one call slower than ...")
        for p in (95, 99, 99.9):
            q = 1 - (p / 100) ** n
            print(f"  per-call p{p:g} ({res[f'p{p:g}']:.1f} ms): {q * 100:5.1f}% of requests")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
