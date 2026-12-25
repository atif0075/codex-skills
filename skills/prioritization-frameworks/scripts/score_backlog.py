#!/usr/bin/env python3
"""Score and rank a backlog CSV with RICE, ICE or WSJF.

Usage:
  python3 score_backlog.py backlog.csv --method rice [--out ranked.csv]

Required columns per method (header names are case-insensitive):
  rice: item, reach, impact, confidence, effort
        impact in {0.25, 0.5, 1, 2, 3}; confidence as 0-1 or 0-100 (%)
  ice:  item, impact, confidence, ease          (each 1-10)
  wsjf: item, business_value, time_criticality, risk_reduction, job_size
        (relative scores, typically Fibonacci 1,2,3,5,8,13,20)

Exits non-zero when columns are missing or values are out of range.
Standard library only.
"""
import argparse
import csv
import sys

METHODS = {
    "rice": ["item", "reach", "impact", "confidence", "effort"],
    "ice": ["item", "impact", "confidence", "ease"],
    "wsjf": ["item", "business_value", "time_criticality", "risk_reduction", "job_size"],
}
RICE_IMPACT = {0.25, 0.5, 1.0, 2.0, 3.0}


def num(row, key, line):
    raw = (row.get(key) or "").strip().rstrip("%")
    try:
        return float(raw)
    except ValueError:
        raise ValueError(f"line {line}: '{key}' is not a number: {row.get(key)!r}")


def score(method, row, line):
    if method == "rice":
        reach, impact = num(row, "reach", line), num(row, "impact", line)
        conf, effort = num(row, "confidence", line), num(row, "effort", line)
        if conf > 1:
            conf /= 100.0
        if impact not in RICE_IMPACT:
            raise ValueError(f"line {line}: impact {impact} not in {sorted(RICE_IMPACT)}")
        if not 0 < conf <= 1:
            raise ValueError(f"line {line}: confidence must be in (0, 1] or (0, 100]")
        if effort <= 0 or reach < 0:
            raise ValueError(f"line {line}: effort must be > 0 and reach >= 0")
        return reach * impact * conf / effort
    if method == "ice":
        vals = [num(row, k, line) for k in ("impact", "confidence", "ease")]
        if any(not 1 <= v <= 10 for v in vals):
            raise ValueError(f"line {line}: ICE values must be 1-10")
        return vals[0] * vals[1] * vals[2]
    bv, tc, rr = (num(row, k, line) for k in ("business_value", "time_criticality", "risk_reduction"))
    size = num(row, "job_size", line)
    if size <= 0:
        raise ValueError(f"line {line}: job_size must be > 0")
    return (bv + tc + rr) / size


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv_path")
    ap.add_argument("--method", choices=sorted(METHODS), required=True)
    ap.add_argument("--out", help="write ranked CSV with score and rank columns")
    args = ap.parse_args()

    with open(args.csv_path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            sys.exit("error: empty CSV")
        reader.fieldnames = [f.strip().lower() for f in reader.fieldnames]
        missing = [c for c in METHODS[args.method] if c not in reader.fieldnames]
        if missing:
            sys.exit(f"error: missing columns for {args.method}: {', '.join(missing)}")
        rows, errors = [], []
        for line, row in enumerate(reader, start=2):
            try:
                row["score"] = round(score(args.method, row, line), 2)
                rows.append(row)
            except ValueError as exc:
                errors.append(str(exc))
    if errors:
        print("\n".join(f"error: {e}" for e in errors), file=sys.stderr)
        sys.exit(1)
    if not rows:
        sys.exit("error: no data rows")

    rows.sort(key=lambda r: r["score"], reverse=True)
    for i, r in enumerate(rows, start=1):
        r["rank"] = i
    width = max(len(r["item"]) for r in rows)
    print(f"{'rank':>4}  {'item':<{width}}  score ({args.method})")
    for r in rows:
        print(f"{r['rank']:>4}  {r['item']:<{width}}  {r['score']}")
    top = rows[0]["score"]
    close = [r["item"] for r in rows[1:] if top and abs(top - r["score"]) / top <= 0.10]
    if close:
        print(f"\nnote: within 10% of the top score: {', '.join(close)} - treat as a tie and decide on judgement")

    if args.out:
        fields = list(rows[0].keys())
        with open(args.out, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)
        print(f"\nwrote {args.out}")


if __name__ == "__main__":
    main()
