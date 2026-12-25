#!/usr/bin/env python3
"""Score an LLM classifier: accuracy, per-class precision/recall/F1, macro F1,
confusion matrix, and expected calibration error (ECE) when confidences exist.

Input CSV (header required):
  gold        - true label
  pred        - predicted label
  confidence  - optional, 0..1 probability the classifier gave to `pred`

Usage:
  python3 classification_report.py results.csv [--bins 10] [--min-macro-f1 0.85]

Exits 1 on invalid input, or when --min-macro-f1 is given and not met.
"""
import argparse
import csv
import sys
from collections import Counter, defaultdict


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv")
    ap.add_argument("--bins", type=int, default=10)
    ap.add_argument("--min-macro-f1", type=float)
    args = ap.parse_args()

    rows = []
    with open(args.csv, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        cols = set(reader.fieldnames or [])
        if not {"gold", "pred"} <= cols:
            print("error: CSV needs gold and pred columns", file=sys.stderr)
            return 1
        has_conf = "confidence" in cols
        for i, r in enumerate(reader, start=2):
            conf = None
            if has_conf and r["confidence"].strip():
                try:
                    conf = float(r["confidence"])
                except ValueError:
                    print(f"error: line {i}: confidence is not a number", file=sys.stderr)
                    return 1
                if not 0 <= conf <= 1:
                    print(f"error: line {i}: confidence outside 0..1", file=sys.stderr)
                    return 1
            rows.append((r["gold"].strip(), r["pred"].strip(), conf))
    if not rows:
        print("error: no rows", file=sys.stderr)
        return 1

    labels = sorted({g for g, _, _ in rows} | {p for _, p, _ in rows})
    confusion = defaultdict(Counter)
    for g, p, _ in rows:
        confusion[g][p] += 1

    n = len(rows)
    correct = sum(1 for g, p, _ in rows if g == p)
    print(f"n={n} accuracy={correct / n:.3f}\n")
    print(f"{'label':<24}{'support':>8}{'precision':>11}{'recall':>8}{'f1':>7}")
    f1s = []
    for lab in labels:
        tp = confusion[lab][lab]
        fp = sum(confusion[g][lab] for g in labels if g != lab)
        fn = sum(confusion[lab][p] for p in labels if p != lab)
        support = tp + fn
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / support if support else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        if support:
            f1s.append(f1)
        flag = "" if support else "  (never gold: invented or rare label)"
        print(f"{lab[:23]:<24}{support:>8}{prec:>11.3f}{rec:>8.3f}{f1:>7.3f}{flag}")
    macro = sum(f1s) / len(f1s) if f1s else 0.0
    print(f"\nmacro_f1={macro:.3f}")

    print("\nconfusion (rows=gold, cols=pred)")
    width = max(6, max(len(l[:12]) for l in labels) + 1)
    print(" " * 14 + "".join(f"{l[:12]:>{width}}" for l in labels))
    for g in labels:
        print(f"{g[:13]:<14}" + "".join(f"{confusion[g][p]:>{width}}" for p in labels))

    scored = [(c, g == p) for g, p, c in rows if c is not None]
    if scored:
        bins = [[] for _ in range(args.bins)]
        for c, ok in scored:
            bins[min(int(c * args.bins), args.bins - 1)].append((c, ok))
        ece = 0.0
        print(f"\ncalibration ({len(scored)} rows with confidence)")
        print(f"{'bin':>11}{'count':>7}{'avg_conf':>10}{'accuracy':>10}")
        for i, b in enumerate(bins):
            if not b:
                continue
            avg_c = sum(c for c, _ in b) / len(b)
            acc = sum(ok for _, ok in b) / len(b)
            ece += len(b) / len(scored) * abs(avg_c - acc)
            print(f"{i / args.bins:>5.1f}-{(i + 1) / args.bins:<5.1f}{len(b):>7}{avg_c:>10.3f}{acc:>10.3f}")
        print(f"ECE={ece:.3f}  (under 0.05 is well calibrated)")

    if args.min_macro_f1 is not None and macro < args.min_macro_f1:
        print(f"\nFAIL: macro_f1 {macro:.3f} < {args.min_macro_f1}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
