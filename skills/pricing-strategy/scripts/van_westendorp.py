#!/usr/bin/env python3
"""Van Westendorp Price Sensitivity Meter from survey responses.

Usage:
  python3 van_westendorp.py responses.csv [--segment-col plan --segment Pro]

CSV columns (case-insensitive): too_cheap, cheap, expensive, too_expensive
  - one row per respondent, numeric prices in one currency and billing period
  - optional extra columns (e.g. segment) are ignored unless --segment-col is set

Curve conventions (as in common PSM tooling):
  too cheap      share answering too_cheap >= p           (falls with price)
  not cheap      1 - share answering cheap >= p           (rises)
  not expensive  1 - share answering expensive <= p       (falls)
  too expensive  share answering too_expensive <= p       (rises)
  PMC = too cheap x not cheap        OPP = too cheap x too expensive
  IPP = cheap x expensive            PME = too expensive x not expensive

Respondents whose answers are not ordered too_cheap <= cheap <= expensive <=
too_expensive are dropped and counted. Exits non-zero on bad input or n < 30.
Standard library only.
"""
import argparse
import csv
import sys

COLS = ["too_cheap", "cheap", "expensive", "too_expensive"]


def load(path, seg_col, seg_val):
    rows, dropped = [], 0
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            sys.exit("error: empty CSV")
        reader.fieldnames = [f.strip().lower() for f in reader.fieldnames]
        missing = [c for c in COLS if c not in reader.fieldnames]
        if missing:
            sys.exit(f"error: missing columns: {', '.join(missing)}")
        if seg_col and seg_col.lower() not in reader.fieldnames:
            sys.exit(f"error: segment column '{seg_col}' not found")
        for row in reader:
            if seg_col and (row.get(seg_col.lower()) or "").strip() != seg_val:
                continue
            try:
                vals = [float(str(row[c]).replace(",", "").strip().lstrip("$")) for c in COLS]
            except ValueError:
                dropped += 1
                continue
            if not (vals[0] <= vals[1] <= vals[2] <= vals[3]) or vals[0] >= vals[3]:
                dropped += 1
                continue
            rows.append(vals)
    return rows, dropped


def curves(rows, p):
    n = len(rows)
    too_cheap = sum(r[0] >= p for r in rows) / n
    cheap = sum(r[1] >= p for r in rows) / n
    expensive = sum(r[2] <= p for r in rows) / n
    too_exp = sum(r[3] <= p for r in rows) / n
    return {
        "too_cheap": too_cheap,
        "cheap": cheap,
        "not_cheap": 1 - cheap,
        "expensive": expensive,
        "not_expensive": 1 - expensive,
        "too_expensive": too_exp,
    }


def crossing(rows, grid, a, b):
    """First price where curve a (falling) meets or drops below curve b (rising)."""
    prev_p, prev_d = None, None
    for p in grid:
        c = curves(rows, p)
        d = c[a] - c[b]
        if d <= 0:
            if prev_d is None or prev_d == d:
                return p
            return prev_p + (p - prev_p) * prev_d / (prev_d - d)
        prev_p, prev_d = p, d
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv_path")
    ap.add_argument("--segment-col")
    ap.add_argument("--segment")
    ap.add_argument("--steps", type=int, default=2000, help="price grid resolution")
    args = ap.parse_args()
    if bool(args.segment_col) != bool(args.segment):
        sys.exit("error: use --segment-col and --segment together")

    rows, dropped = load(args.csv_path, args.segment_col, args.segment)
    print(f"respondents used: {len(rows)}  dropped (inconsistent or non-numeric): {dropped}")
    if len(rows) < 30:
        sys.exit("error: fewer than 30 valid respondents; results would be unstable")

    lo = min(r[0] for r in rows)
    hi = max(r[3] for r in rows)
    grid = [lo + (hi - lo) * i / args.steps for i in range(args.steps + 1)]
    points = {
        "PMC  point of marginal cheapness": crossing(rows, grid, "too_cheap", "not_cheap"),
        "OPP  optimal price point": crossing(rows, grid, "too_cheap", "too_expensive"),
        "IPP  indifference price point": crossing(rows, grid, "cheap", "expensive"),
        "PME  point of marginal expensiveness": crossing(rows, grid, "not_expensive", "too_expensive"),
    }
    for label, value in points.items():
        print(f"{label:<40} {'n/a' if value is None else f'{value:,.2f}'}")
    pmc = points["PMC  point of marginal cheapness"]
    pme = points["PME  point of marginal expensiveness"]
    if pmc is not None and pme is not None:
        print(f"\nacceptable price range: {pmc:,.2f} - {pme:,.2f}")
        if pmc >= pme:
            print("warning: PMC >= PME; the sample does not agree on a range")
    if dropped / max(1, len(rows) + dropped) > 0.2:
        print("warning: over 20% of answers were inconsistent; check question order and wording")


if __name__ == "__main__":
    main()
