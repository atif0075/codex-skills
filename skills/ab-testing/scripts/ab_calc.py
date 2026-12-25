#!/usr/bin/env python3
"""A/B test arithmetic with the standard library only.

Subcommands:
  size    sample size per arm for a conversion-rate test
  srm     sample ratio mismatch check (chi-square goodness of fit)
  result  two-proportion z-test with a confidence interval for the lift

Examples:
  python3 ab_calc.py size --baseline 0.042 --mde 0.10 --daily 6000
  python3 ab_calc.py srm 50211 49302
  python3 ab_calc.py srm 33000 33500 16700 --ratios 2 2 1
  python3 ab_calc.py result 1210 25000 1325 25100

Exit codes: 0 ok, 1 SRM detected (srm), 2 bad input.
"""
from __future__ import annotations

import argparse
import math
import sys
from statistics import NormalDist

Z = NormalDist()


def sample_size(p1: float, p2: float, alpha: float, power: float, two_sided: bool) -> int:
    """Per-arm n for a two-proportion test (pooled variance under H0)."""
    za = Z.inv_cdf(1 - alpha / 2) if two_sided else Z.inv_cdf(1 - alpha)
    zb = Z.inv_cdf(power)
    pbar = (p1 + p2) / 2
    num = za * math.sqrt(2 * pbar * (1 - pbar)) + zb * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))
    return math.ceil(num ** 2 / (p2 - p1) ** 2)


def gamma_q(a: float, x: float) -> float:
    """Regularized upper incomplete gamma Q(a, x) (Numerical Recipes style)."""
    if x <= 0:
        return 1.0
    gln = math.lgamma(a)
    if x < a + 1:  # series for P, return 1 - P
        ap, total, delta = a, 1.0 / a, 1.0 / a
        for _ in range(1000):
            ap += 1
            delta *= x / ap
            total += delta
            if abs(delta) < abs(total) * 1e-14:
                break
        return max(0.0, 1.0 - total * math.exp(-x + a * math.log(x) - gln))
    b = x + 1 - a  # continued fraction for Q
    c, d = 1.0 / 1e-300, 1.0 / b
    h = d
    for i in range(1, 1000):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = 1e-300 if abs(d) < 1e-300 else d
        c = b + an / c
        c = 1e-300 if abs(c) < 1e-300 else c
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1) < 1e-14:
            break
    return math.exp(-x + a * math.log(x) - gln) * h


def cmd_size(a: argparse.Namespace) -> int:
    p1 = a.baseline
    p2 = p1 * (1 + a.mde) if not a.absolute else p1 + a.mde
    if not (0 < p1 < 1 and 0 < p2 < 1):
        print("error: baseline and baseline+effect must be between 0 and 1", file=sys.stderr)
        return 2
    comparisons = max(1, a.arms - 1)
    alpha = a.alpha / comparisons  # Bonferroni across treatment-vs-control comparisons
    n = sample_size(p1, p2, alpha, a.power, not a.one_sided)
    total = n * a.arms
    print(f"baseline {p1:.4%} -> target {p2:.4%} ({'absolute' if a.absolute else 'relative'} MDE {a.mde:g})")
    print(f"alpha {a.alpha} ({'Bonferroni ' + format(alpha, '.4f') if comparisons > 1 else 'single comparison'}), "
          f"power {a.power}, {'one' if a.one_sided else 'two'}-sided")
    print(f"per arm: {n:,}   total ({a.arms} arms): {total:,}")
    if a.daily:
        days = math.ceil(total / a.daily)
        weeks = max(1, math.ceil(days / 7))
        print(f"at {a.daily:,} eligible users/day: {days} days -> run {weeks * 7} days (whole weeks)")
    return 0


def cmd_srm(a: argparse.Namespace) -> int:
    counts = a.counts
    ratios = a.ratios or [1.0] * len(counts)
    if len(ratios) != len(counts) or len(counts) < 2 or any(c < 0 for c in counts):
        print("error: give at least two counts and one ratio per count", file=sys.stderr)
        return 2
    total = sum(counts)
    expected = [total * r / sum(ratios) for r in ratios]
    chi2 = sum((o - e) ** 2 / e for o, e in zip(counts, expected))
    p = gamma_q((len(counts) - 1) / 2, chi2 / 2)
    for i, (o, e) in enumerate(zip(counts, expected)):
        print(f"arm {i}: observed {o:,}  expected {e:,.0f}  ({(o - e) / e:+.2%})")
    print(f"chi-square {chi2:.3f}, df {len(counts) - 1}, p = {p:.6f}")
    if p < a.threshold:
        print(f"SRM DETECTED (p < {a.threshold}): do not read the results; find the assignment or logging bug")
        return 1
    print("no sample ratio mismatch at this threshold")
    return 0


def cmd_result(a: argparse.Namespace) -> int:
    c1, n1, c2, n2 = a.conv_a, a.n_a, a.conv_b, a.n_b
    if min(n1, n2) <= 0 or not (0 <= c1 <= n1 and 0 <= c2 <= n2):
        print("error: conversions must be between 0 and visitors", file=sys.stderr)
        return 2
    p1, p2 = c1 / n1, c2 / n2
    pooled = (c1 + c2) / (n1 + n2)
    se0 = math.sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n2))
    z = (p2 - p1) / se0 if se0 else 0.0
    pval = 2 * (1 - Z.cdf(abs(z)))
    se = math.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
    zc = Z.inv_cdf(1 - a.alpha / 2)
    lo, hi = (p2 - p1) - zc * se, (p2 - p1) + zc * se
    print(f"control   {c1:,}/{n1:,} = {p1:.4%}")
    print(f"treatment {c2:,}/{n2:,} = {p2:.4%}")
    print(f"absolute diff {p2 - p1:+.4%}  ({1 - a.alpha:.0%} CI {lo:+.4%} to {hi:+.4%})")
    if p1 > 0:
        print(f"relative lift {(p2 - p1) / p1:+.2%}  (CI approx {lo / p1:+.2%} to {hi / p1:+.2%})")
    print(f"z = {z:.3f}, two-sided p = {pval:.5f} -> {'significant' if pval < a.alpha else 'not significant'} at alpha {a.alpha}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("size", help="sample size per arm")
    s.add_argument("--baseline", type=float, required=True, help="control conversion rate, e.g. 0.042")
    s.add_argument("--mde", type=float, required=True, help="minimum detectable effect (relative by default)")
    s.add_argument("--absolute", action="store_true", help="treat --mde as absolute percentage points")
    s.add_argument("--alpha", type=float, default=0.05)
    s.add_argument("--power", type=float, default=0.8)
    s.add_argument("--arms", type=int, default=2, help="total arms including control")
    s.add_argument("--one-sided", action="store_true")
    s.add_argument("--daily", type=int, help="eligible users per day across all arms")
    s.set_defaults(fn=cmd_size)

    r = sub.add_parser("srm", help="sample ratio mismatch check")
    r.add_argument("counts", type=int, nargs="+", help="assigned users per arm")
    r.add_argument("--ratios", type=float, nargs="+", help="planned split, e.g. 50 50 or 2 2 1")
    r.add_argument("--threshold", type=float, default=0.001)
    r.set_defaults(fn=cmd_srm)

    t = sub.add_parser("result", help="two-proportion z-test")
    t.add_argument("conv_a", type=int)
    t.add_argument("n_a", type=int)
    t.add_argument("conv_b", type=int)
    t.add_argument("n_b", type=int)
    t.add_argument("--alpha", type=float, default=0.05)
    t.set_defaults(fn=cmd_result)

    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
