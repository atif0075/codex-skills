#!/usr/bin/env python3
"""Test whether a time series has a real monotonic trend.

Reads a CSV with a header and two columns: period label (date) and value, in time
order. Reports the Mann-Kendall test (seasonal variant with --period), Sen's slope,
the slope relative to the median level, and the last-window vs previous-window change.

Usage:
  python3 trend_check.py series.csv                 # non-seasonal
  python3 trend_check.py series.csv --period 12     # monthly data with yearly seasonality
  python3 trend_check.py series.csv --window 3 --alpha 0.05
Exits 1 on unreadable input or fewer than 8 points.
"""
import argparse
import csv
import math
import statistics
import sys
from collections import Counter


def fail(msg):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(1)


def mk_stats(x):
    """Return (S, variance) for Mann-Kendall with tie correction."""
    n = len(x)
    s = 0
    for i in range(n - 1):
        for j in range(i + 1, n):
            d = x[j] - x[i]
            s += (d > 0) - (d < 0)
    ties = Counter(x).values()
    var = (n * (n - 1) * (2 * n + 5) - sum(t * (t - 1) * (2 * t + 5) for t in ties)) / 18
    return s, var


def z_and_p(s, var):
    if var <= 0:
        return 0.0, 1.0
    z = (s - 1) / math.sqrt(var) if s > 0 else (s + 1) / math.sqrt(var) if s < 0 else 0.0
    p = 2 * (1 - 0.5 * (1 + math.erf(abs(z) / math.sqrt(2))))
    return z, p


def sen_slope(x, period=None):
    slopes = []
    if period:
        for k in range(period):
            season = x[k::period]
            slopes += [(season[j] - season[i]) / (j - i) for i in range(len(season)) for j in range(i + 1, len(season))]
        return statistics.median(slopes) / period if slopes else 0.0  # per step
    slopes = [(x[j] - x[i]) / (j - i) for i in range(len(x)) for j in range(i + 1, len(x))]
    return statistics.median(slopes)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv")
    ap.add_argument("--period", type=int, help="seasonal period in steps (12 monthly, 52 weekly, 7 daily)")
    ap.add_argument("--window", type=int, help="steps per comparison window (default: period or 4)")
    ap.add_argument("--alpha", type=float, default=0.05)
    a = ap.parse_args()

    try:
        with open(a.csv, newline="", encoding="utf-8-sig") as f:
            rows = list(csv.reader(f))[1:]
        labels = [r[0] for r in rows if len(r) >= 2 and r[1].strip()]
        x = [float(r[1]) for r in rows if len(r) >= 2 and r[1].strip()]
    except (OSError, ValueError, IndexError) as e:
        fail(f"cannot read series: {e}")
    if len(x) < 8:
        fail(f"need at least 8 points, got {len(x)}")
    if a.period and len(x) < 2 * a.period:
        fail(f"seasonal test needs at least two full periods ({2 * a.period} points)")

    if a.period:
        s = var = 0
        for k in range(a.period):
            sk, vk = mk_stats(x[k::a.period])
            s, var = s + sk, var + vk
        test = f"Seasonal Mann-Kendall (period {a.period})"
    else:
        s, var = mk_stats(x)
        test = "Mann-Kendall"
    z, p = z_and_p(s, var)
    slope = sen_slope(x, a.period)
    level = statistics.median(x)
    rel = 100 * slope / level if level else float("nan")

    w = a.window or a.period or 4
    last, prev = x[-w:], x[-2 * w:-w]
    change = (sum(last) - sum(prev)) / sum(prev) * 100 if len(prev) == w and sum(prev) else None

    print(f"Series: {len(x)} points, {labels[0]} .. {labels[-1]}")
    print(f"{test}: S={s}, z={z:.2f}, p={p:.4f}")
    print(f"Sen's slope: {slope:.4g} per step ({rel:+.2f}% of median level per step)")
    if change is not None:
        print(f"Last {w} steps vs previous {w}: {change:+.1f}%")
    if p < a.alpha:
        verdict = "INCREASING" if s > 0 else "DECREASING"
        print(f"Verdict: {verdict} trend (p < {a.alpha}).")
        if abs(rel) < 0.5:
            print("Note: statistically detectable but small relative to the level; check practical size.")
    else:
        print(f"Verdict: NO significant monotonic trend at alpha={a.alpha}. Treat movement as noise or a cycle.")
    if not a.period:
        print("Hint: rerun with --period if the data has weekly or yearly seasonality.")


if __name__ == "__main__":
    main()
