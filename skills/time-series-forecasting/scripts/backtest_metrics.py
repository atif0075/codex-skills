#!/usr/bin/env python3
"""Score rolling-origin forecast backtests (statsforecast/mlforecast cross_validation output).

Usage:
    python3 backtest_metrics.py cv.csv --models AutoETS,SeasonalNaive [--season 7] [--train train.csv]

cv.csv needs columns: unique_id, ds, y, and one column per model. Optional interval columns
named <model>-lo-<level> / <model>-hi-<level> are scored for empirical coverage.
train.csv (unique_id, ds, y) enables MASE, scaled by the in-sample seasonal naive error.
Exits 1 if a requested model column is missing or no rows are scored.
"""
import argparse
import csv
import math
import re
import sys
from collections import defaultdict


def num(v):
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def seasonal_scales(path, season):
    series = defaultdict(list)
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            y = num(row.get("y"))
            if y is not None:
                series[row["unique_id"]].append((row["ds"], y))
    scales = {}
    for uid, pts in series.items():
        ys = [y for _, y in sorted(pts)]
        diffs = [abs(ys[i] - ys[i - season]) for i in range(season, len(ys))]
        if diffs and sum(diffs) > 0:
            scales[uid] = sum(diffs) / len(diffs)
    return scales


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cv_csv")
    ap.add_argument("--models", required=True, help="comma-separated model column names")
    ap.add_argument("--season", type=int, default=1, help="seasonal period for MASE scaling")
    ap.add_argument("--train", help="training data CSV for MASE")
    args = ap.parse_args()
    models = [m.strip() for m in args.models.split(",") if m.strip()]

    with open(args.cv_csv, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        cols = reader.fieldnames or []
        rows = list(reader)
    missing = [m for m in models + ["y", "unique_id"] if m not in cols]
    if missing:
        print(f"error: missing columns: {', '.join(missing)}", file=sys.stderr)
        return 1

    intervals = defaultdict(list)  # model -> [level]
    for c in cols:
        m = re.fullmatch(r"(.+)-lo-(\d+(?:\.\d+)?)", c)
        if m and m.group(1) in models and f"{m.group(1)}-hi-{m.group(2)}" in cols:
            intervals[m.group(1)].append(m.group(2))

    scales = seasonal_scales(args.train, args.season) if args.train else {}

    print(f"{'model':<20}{'n':>7}{'MAE':>10}{'RMSE':>10}{'WAPE%':>8}{'sMAPE%':>8}{'bias':>9}{'MASE':>7}  coverage")
    scored_any = False
    for model in models:
        n = 0
        abs_err = sq_err = err = abs_y = smape = 0.0
        smape_n = 0
        scaled = []
        cover = defaultdict(lambda: [0, 0])
        for r in rows:
            y, f = num(r["y"]), num(r[model])
            if y is None or f is None:
                continue
            n += 1
            e = f - y
            abs_err += abs(e)
            sq_err += e * e
            err += e
            abs_y += abs(y)
            if abs(y) + abs(f) > 0:
                smape += 2 * abs(e) / (abs(y) + abs(f))
                smape_n += 1
            s = scales.get(r["unique_id"])
            if s:
                scaled.append(abs(e) / s)
            for lvl in intervals.get(model, []):
                lo, hi = num(r[f"{model}-lo-{lvl}"]), num(r[f"{model}-hi-{lvl}"])
                if lo is not None and hi is not None:
                    cover[lvl][0] += int(lo <= y <= hi)
                    cover[lvl][1] += 1
        if n == 0:
            print(f"{model:<20}{0:>7}  no scorable rows")
            continue
        scored_any = True
        wape = 100 * abs_err / abs_y if abs_y else float("nan")
        smape_pct = 100 * smape / smape_n if smape_n else float("nan")
        mase = sum(scaled) / len(scaled) if scaled else float("nan")
        cov = " ".join(f"{lvl}%->{100 * c / t:.0f}%" for lvl, (c, t) in sorted(cover.items()) if t)
        print(f"{model:<20}{n:>7}{abs_err / n:>10.3f}{math.sqrt(sq_err / n):>10.3f}"
              f"{wape:>8.1f}{smape_pct:>8.1f}{err / n:>9.3f}{mase:>7.3f}  {cov}")
    return 0 if scored_any else 1


if __name__ == "__main__":
    sys.exit(main())
