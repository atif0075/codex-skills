#!/usr/bin/env python3
"""Weighted decision matrix with gates and a weight-sensitivity check.

CSV layout (first row is the header; option names follow the weight column):

    criterion,weight,optionA,optionB,optionC
    License is OSI-approved,gate,1,1,0
    Performance on our workload,30,4,3,5
    Operational burden,25,3,4,2

- weight "gate": every option needs 1 (pass) or 0 (fail); failing options are excluded.
- numeric weight: any positive number; scores must be 1-5.

Usage: python3 score_matrix.py matrix.csv [--swing 0.5]
Exits 1 on malformed input.
"""
import argparse
import csv
import sys


def fail(msg: str) -> None:
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(1)


def load(path: str):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = [r for r in csv.reader(f) if r and any(c.strip() for c in r)]
    if len(rows) < 2 or len(rows[0]) < 3:
        fail("need a header with criterion,weight and at least one option, plus one row")
    options = [o.strip() for o in rows[0][2:]]
    gates, criteria = [], []
    for n, row in enumerate(rows[1:], start=2):
        if len(row) != len(rows[0]):
            fail(f"line {n}: expected {len(rows[0])} columns, got {len(row)}")
        name, weight, cells = row[0].strip(), row[1].strip().lower(), [c.strip() for c in row[2:]]
        if weight == "gate":
            if any(c not in ("0", "1") for c in cells):
                fail(f"line {n}: gate '{name}' scores must be 0 or 1")
            gates.append((name, [c == "1" for c in cells]))
            continue
        try:
            w = float(weight)
            scores = [float(c) for c in cells]
        except ValueError:
            fail(f"line {n}: weight and scores must be numbers")
        if w <= 0:
            fail(f"line {n}: weight must be positive")
        if any(s < 1 or s > 5 for s in scores):
            fail(f"line {n}: scores must be between 1 and 5")
        criteria.append((name, w, scores))
    if not criteria:
        fail("no weighted criteria found")
    return options, gates, criteria


def totals(criteria, alive):
    wsum = sum(w for _, w, _ in criteria)
    out = {}
    for i in alive:
        raw = sum(w * s[i] for _, w, s in criteria)
        out[i] = 100 * raw / (5 * wsum)  # 100 = perfect 5 everywhere
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv")
    ap.add_argument("--swing", type=float, default=0.5, help="relative weight change to test (default 0.5 = +/-50%%)")
    args = ap.parse_args()

    options, gates, criteria = load(args.csv)
    alive = list(range(len(options)))
    for name, passes in gates:
        for i, ok in enumerate(passes):
            if not ok and i in alive:
                alive.remove(i)
                print(f"GATE FAIL  {options[i]}: {name}")
    if not alive:
        print("No option passes all gates.")
        sys.exit(0)

    base = totals(criteria, alive)
    ranked = sorted(alive, key=lambda i: base[i], reverse=True)
    print("\nRank  Option                 Score/100")
    for r, i in enumerate(ranked, start=1):
        print(f"{r:>4}  {options[i]:<22} {base[i]:6.1f}")

    if len(ranked) < 2:
        return
    leader = ranked[0]
    margin = base[leader] - base[ranked[1]]
    print(f"\nLead of {options[leader]} over {options[ranked[1]]}: {margin:.1f} points")
    if margin < 5:
        print("Margin under 5 points: treat as a tie and decide on a spike or the top risk.")

    flips = []
    for k, (name, w, _) in enumerate(criteria):
        for factor in (1 - args.swing, 1 + args.swing):
            alt = [(n, (w * factor if j == k else ww), s) for j, (n, ww, s) in enumerate(criteria)]
            t = totals(alt, alive)
            top = max(alive, key=lambda i: t[i])
            if top != leader:
                flips.append(f"  weight of '{name}' x{factor:.2f} -> {options[top]} wins")
    print(f"\nSensitivity (each weight x{1 - args.swing:.2f} and x{1 + args.swing:.2f}):")
    print("\n".join(flips) if flips else "  winner unchanged under every single-weight swing")


if __name__ == "__main__":
    main()
