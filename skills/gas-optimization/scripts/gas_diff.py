#!/usr/bin/env python3
"""Compare two Foundry .gas-snapshot files and flag regressions.

Usage:
    python3 gas_diff.py BEFORE AFTER [--threshold PCT] [--all]

BEFORE and AFTER are .gas-snapshot files (for example, one saved from main with
`git show main:.gas-snapshot > /tmp/before.snap`). For fuzz tests the median (~)
is compared; for plain tests the single gas value. Invariant entries carry no
gas figure and are skipped.

Exit codes: 0 = no test regressed by more than the threshold, 1 = at least one
regression above the threshold, 2 = usage or parse error.
"""
from __future__ import annotations

import argparse
import re
import sys

LINE = re.compile(r"^(?P<name>\S+\(.*?\))\s+\((?P<body>.*)\)\s*$")
GAS = re.compile(r"gas:\s*(\d+)")
MEDIAN = re.compile(r"~:\s*(\d+)")


def parse(path: str) -> dict[str, int]:
    out: dict[str, int] = {}
    try:
        with open(path, encoding="utf-8") as fh:
            for raw in fh:
                line = raw.strip()
                if not line:
                    continue
                m = LINE.match(line)
                if not m:
                    continue
                body = m.group("body")
                g = GAS.search(body) or MEDIAN.search(body)
                if g:
                    out[m.group("name")] = int(g.group(1))
    except OSError as exc:
        print(f"error: cannot read {path}: {exc}", file=sys.stderr)
        sys.exit(2)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--threshold", type=float, default=1.0,
                    help="percent increase that counts as a regression (default 1.0)")
    ap.add_argument("--all", action="store_true", help="also list unchanged tests")
    args = ap.parse_args()

    before, after = parse(args.before), parse(args.after)
    if not before or not after:
        print("error: one of the snapshots has no parseable gas entries", file=sys.stderr)
        return 2

    rows = []
    for name in sorted(set(before) | set(after)):
        b, a = before.get(name), after.get(name)
        if b is None:
            rows.append((name, "-", a, "", "new"))
            continue
        if a is None:
            rows.append((name, b, "-", "", "removed"))
            continue
        delta = a - b
        pct = (delta / b * 100) if b else 0.0
        if pct > args.threshold:
            status = "REGRESSION"
        elif delta < 0:
            status = "improved"
        elif delta > 0:
            status = "up (within threshold)"
        else:
            status = "same"
        if status == "same" and not args.all:
            continue
        rows.append((name, b, a, f"{delta:+d} ({pct:+.2f}%)", status))

    regressions = [r for r in rows if r[4] == "REGRESSION"]
    total_b = sum(before[n] for n in before if n in after)
    total_a = sum(after[n] for n in after if n in before)

    if rows:
        w = max(len(r[0]) for r in rows)
        print(f"{'test'.ljust(w)}  {'before':>10}  {'after':>10}  {'delta':>20}  status")
        for name, b, a, d, s in rows:
            print(f"{name.ljust(w)}  {str(b):>10}  {str(a):>10}  {d:>20}  {s}")
    else:
        print("no changes")
    if total_b:
        print(f"\nshared tests total: {total_b} -> {total_a} "
              f"({(total_a - total_b) / total_b * 100:+.2f}%)")
    print(f"regressions above {args.threshold}%: {len(regressions)}")
    return 1 if regressions else 0


if __name__ == "__main__":
    sys.exit(main())
