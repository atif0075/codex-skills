#!/usr/bin/env python3
"""Post-launch metrics readout (stdlib only, read-only).

Input: daily metrics CSV with columns
  date, source, visits, signups [, activated] [, paid]
one row per day per traffic source (e.g. producthunt, hackernews, x, direct, organic,
newsletter). Export it from analytics (UTM source / referrer grouping) and the product
DB (signups and activations attributed to the first-touch source).

It compares three windows:
  baseline   --baseline-days days before --launch (daily average)
  launch     --launch-days days starting at --launch
  after      the same number of days right after the launch window (decay / retention of attention)

and prints per-source totals, conversion rates, lift vs baseline and a daily table.

Example:
  launch_readout.py --csv daily.csv --launch 2026-11-04 --launch-days 7 --baseline-days 28

Exit codes: 0 ok, 1 bad input.
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from datetime import date, timedelta

METRICS = ["visits", "signups", "activated", "paid"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", required=True)
    ap.add_argument("--launch", required=True, help="launch day YYYY-MM-DD")
    ap.add_argument("--launch-days", type=int, default=7)
    ap.add_argument("--baseline-days", type=int, default=28)
    a = ap.parse_args()

    L = date.fromisoformat(a.launch)
    b0, b1 = L - timedelta(days=a.baseline_days), L - timedelta(days=1)
    l0, l1 = L, L + timedelta(days=a.launch_days - 1)
    p0, p1 = l1 + timedelta(days=1), l1 + timedelta(days=a.launch_days)

    data = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))  # window -> source -> metric
    daily = defaultdict(lambda: defaultdict(float))
    have = set()
    days_seen = defaultdict(set)
    try:
        with open(a.csv, newline="", encoding="utf-8") as fh:
            r = csv.DictReader(fh)
            cols = set(r.fieldnames or [])
            if not {"date", "source", "visits", "signups"} <= cols:
                print("CSV needs date, source, visits, signups", file=sys.stderr)
                return 1
            have = {m for m in METRICS if m in cols}
            for row in r:
                d = date.fromisoformat(row["date"][:10])
                src = row["source"].strip().lower() or "(none)"
                win = "baseline" if b0 <= d <= b1 else "launch" if l0 <= d <= l1 else "after" if p0 <= d <= p1 else None
                if win is None:
                    continue
                days_seen[win].add(d)
                for m in have:
                    v = float(row[m] or 0)
                    data[win][src][m] += v
                    data[win]["ALL"][m] += v
                    if win in ("launch", "after"):
                        daily[d][m] += v
    except (OSError, ValueError) as exc:
        print(f"cannot read CSV: {exc}", file=sys.stderr)
        return 1

    for w, n in (("baseline", a.baseline_days), ("launch", a.launch_days), ("after", a.launch_days)):
        if len(days_seen[w]) < n:
            print(f"WARN {w} window has data for {len(days_seen[w])}/{n} days", file=sys.stderr)

    def rate(num, den):
        return f"{num / den:.1%}" if den else "-"

    print("# Launch readout\n")
    print(f"baseline {b0}..{b1} ({a.baseline_days}d)   launch {l0}..{l1}   after {p0}..{p1}\n")
    print("## By source, launch window\n")
    hdr = ["source"] + [m for m in METRICS if m in have] + ["signup rate", "activation rate"] if "activated" in have \
        else ["source"] + [m for m in METRICS if m in have] + ["signup rate"]
    print("| " + " | ".join(hdr) + " |")
    print("|" + "---|" * len(hdr))
    srcs = sorted(data["launch"], key=lambda s: (s != "ALL", -data["launch"][s]["signups"]))
    for s in srcs:
        d = data["launch"][s]
        cells = [s] + [f"{d[m]:,.0f}" for m in METRICS if m in have] + [rate(d["signups"], d["visits"])]
        if "activated" in have:
            cells.append(rate(d["activated"], d["signups"]))
        print("| " + " | ".join(cells) + " |")

    print("\n## Lift vs baseline (daily averages)\n")
    print("| metric | baseline/day | launch/day | lift | after/day | after vs baseline |")
    print("|---|---|---|---|---|---|")
    for m in [x for x in METRICS if x in have]:
        bd = data["baseline"]["ALL"][m] / a.baseline_days
        ld = data["launch"]["ALL"][m] / a.launch_days
        ad = data["after"]["ALL"][m] / a.launch_days
        lift = f"{ld / bd:.1f}x" if bd else "-"
        aft = f"{ad / bd:.1f}x" if bd else "-"
        print(f"| {m} | {bd:,.1f} | {ld:,.1f} | {lift} | {ad:,.1f} | {aft} |")

    print("\n## Daily (launch + after windows)\n")
    cols = [m for m in METRICS if m in have]
    print("| date | " + " | ".join(cols) + " |")
    print("|---|" + "---|" * len(cols))
    for d in sorted(daily):
        print(f"| {d} | " + " | ".join(f"{daily[d][m]:,.0f}" for m in cols) + " |")
    print("\nReport activation and paid conversion of the launch cohort, not visits or votes. Sources are "
          "first-touch; dark social and copied links land in direct.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
