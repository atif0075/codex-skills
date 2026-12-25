#!/usr/bin/env python3
"""Pick a semantic-cache similarity threshold from labeled query pairs.

Input CSV columns (header required):
  similarity  - cosine similarity between a new query and its nearest cached query
  acceptable  - 1 if serving the cached answer would be correct for the new query, else 0

Usage:
  python3 threshold_sweep.py pairs.csv [--min-precision 0.98] [--step 0.01]

Prints hit rate and precision (share of cache hits that were acceptable) per
threshold, then the lowest threshold whose precision meets the target.
Exits 1 if no threshold meets the target or the input is invalid.
"""
import argparse
import csv
import sys


def load(path):
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        missing = {"similarity", "acceptable"} - set(reader.fieldnames or [])
        if missing:
            sys.exit(f"error: missing columns: {', '.join(sorted(missing))}")
        for i, r in enumerate(reader, start=2):
            try:
                rows.append((float(r["similarity"]), int(r["acceptable"])))
            except ValueError:
                sys.exit(f"error: line {i}: similarity must be a number, acceptable 0 or 1")
    if not rows:
        sys.exit("error: no rows")
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv")
    ap.add_argument("--min-precision", type=float, default=0.98)
    ap.add_argument("--step", type=float, default=0.01)
    args = ap.parse_args()

    rows = load(args.csv)
    n = len(rows)
    positives = sum(a for _, a in rows)
    lo = min(s for s, _ in rows)
    print(f"pairs={n} acceptable={positives} ({positives / n:.1%})")
    print(f"{'threshold':>9} {'hits':>6} {'hit_rate':>8} {'precision':>9} {'false_hits':>10}")

    best = None
    t = 1.0
    while t >= lo - 1e-9:
        hits = [a for s, a in rows if s >= t]
        if hits:
            good = sum(hits)
            precision = good / len(hits)
            print(f"{t:9.3f} {len(hits):6d} {len(hits) / n:8.1%} {precision:9.3f} {len(hits) - good:10d}")
            if precision >= args.min_precision:
                best = (t, len(hits) / n, precision)
        t = round(t - args.step, 6)

    if best is None:
        print(f"\nno threshold reaches precision {args.min_precision}; do not enable semantic hits")
        return 1
    # Lowest threshold scanned that still meets the target maximises hit rate.
    print(f"\nrecommended threshold {best[0]:.3f}: hit_rate {best[1]:.1%}, precision {best[2]:.3f}")
    if n < 200:
        print("warning: fewer than 200 labeled pairs; the estimate is noisy")
    return 0


if __name__ == "__main__":
    sys.exit(main())
