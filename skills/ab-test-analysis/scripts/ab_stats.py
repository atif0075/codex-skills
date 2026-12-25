#!/usr/bin/env python3
"""Standard-library A/B test helpers: SRM check, two-proportion test, sample size.

Usage:
  python3 ab_stats.py srm --observed 50310 49690 [--expected 0.5 0.5]
  python3 ab_stats.py proportions --control 1200 50000 --treatment 1290 50100 [--alpha 0.05]
  python3 ab_stats.py sample-size --baseline 0.04 --mde 0.05 --relative [--alpha 0.05] [--power 0.8]

Exit codes: 0 ok, 1 SRM detected (srm subcommand), 2 bad input.
"""
from __future__ import annotations

import argparse
import math
import sys
from statistics import NormalDist

N = NormalDist()


def _gamma_q(s: float, x: float) -> float:
    """Regularised upper incomplete gamma Q(s, x)."""
    if x <= 0:
        return 1.0
    if x < s + 1:  # series for P, then Q = 1 - P
        term = total = 1.0 / s
        a = s
        for _ in range(10_000):
            a += 1
            term *= x / a
            total += term
            if abs(term) < abs(total) * 1e-15:
                break
        return max(0.0, 1.0 - total * math.exp(-x + s * math.log(x) - math.lgamma(s)))
    # continued fraction (modified Lentz)
    tiny = 1e-300
    b = x + 1 - s
    c = 1 / tiny
    d = 1 / b
    h = d
    for i in range(1, 10_000):
        an = -i * (i - s)
        b += 2
        d = an * d + b
        d = tiny if abs(d) < tiny else d
        c = b + an / c
        c = tiny if abs(c) < tiny else c
        d = 1 / d
        delta = d * c
        h *= delta
        if abs(delta - 1) < 1e-15:
            break
    return math.exp(-x + s * math.log(x) - math.lgamma(s)) * h


def chi2_sf(stat: float, df: int) -> float:
    return _gamma_q(df / 2.0, stat / 2.0)


def cmd_srm(a: argparse.Namespace) -> int:
    obs = a.observed
    k = len(obs)
    exp_w = a.expected or [1.0 / k] * k
    if len(exp_w) != k or k < 2:
        print("error: need >= 2 observed counts and matching expected shares", file=sys.stderr)
        return 2
    total = sum(obs)
    wsum = sum(exp_w)
    expected = [total * w / wsum for w in exp_w]
    stat = sum((o - e) ** 2 / e for o, e in zip(obs, expected))
    p = chi2_sf(stat, k - 1)
    for i, (o, e) in enumerate(zip(obs, expected)):
        print(f"arm {i}: observed {o:>12,}  expected {e:>14,.1f}  share {o / total:.4%}")
    print(f"chi2 = {stat:.3f}, df = {k - 1}, p = {p:.3g}")
    if p < a.threshold:
        print(f"SRM DETECTED (p < {a.threshold}): do not trust effect estimates until explained")
        return 1
    print(f"no SRM at threshold {a.threshold}")
    return 0


def cmd_proportions(a: argparse.Namespace) -> int:
    xc, nc = a.control
    xt, nt = a.treatment
    if min(nc, nt) <= 0 or not (0 <= xc <= nc and 0 <= xt <= nt):
        print("error: counts must satisfy 0 <= conversions <= users, users > 0", file=sys.stderr)
        return 2
    pc, pt = xc / nc, xt / nt
    pooled = (xc + xt) / (nc + nt)
    se_pooled = math.sqrt(pooled * (1 - pooled) * (1 / nc + 1 / nt))
    z = (pt - pc) / se_pooled if se_pooled > 0 else 0.0
    p_value = 2 * (1 - N.cdf(abs(z)))
    se_diff = math.sqrt(pc * (1 - pc) / nc + pt * (1 - pt) / nt)
    zcrit = N.inv_cdf(1 - a.alpha / 2)
    lo, hi = (pt - pc) - zcrit * se_diff, (pt - pc) + zcrit * se_diff
    print(f"control   {xc:,}/{nc:,} = {pc:.4%}")
    print(f"treatment {xt:,}/{nt:,} = {pt:.4%}")
    print(f"absolute diff = {pt - pc:+.4%}  {100 * (1 - a.alpha):.0f}% CI [{lo:+.4%}, {hi:+.4%}]")
    if pc > 0:
        # delta-method CI on relative lift (log ratio)
        se_log = math.sqrt((1 - pc) / (pc * nc) + (1 - pt) / (pt * nt)) if pt > 0 else float("nan")
        ratio = pt / pc
        rlo = math.exp(math.log(ratio) - zcrit * se_log) - 1 if pt > 0 else float("nan")
        rhi = math.exp(math.log(ratio) + zcrit * se_log) - 1 if pt > 0 else float("nan")
        print(f"relative lift = {ratio - 1:+.2%}  CI [{rlo:+.2%}, {rhi:+.2%}]")
    print(f"z = {z:.3f}, two-sided p = {p_value:.4g}, alpha = {a.alpha}")
    return 0


def cmd_sample_size(a: argparse.Namespace) -> int:
    p1 = a.baseline
    p2 = p1 * (1 + a.mde) if a.relative else p1 + a.mde
    if not (0 < p1 < 1 and 0 < p2 < 1):
        print("error: baseline and baseline+effect must be in (0, 1)", file=sys.stderr)
        return 2
    za = N.inv_cdf(1 - a.alpha / 2)
    zb = N.inv_cdf(a.power)
    pbar = (p1 + p2) / 2
    n = (za * math.sqrt(2 * pbar * (1 - pbar)) + zb * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2 / (p2 - p1) ** 2
    n = math.ceil(n)
    print(f"baseline {p1:.4%} -> {p2:.4%} (absolute {p2 - p1:+.4%}, relative {p2 / p1 - 1:+.2%})")
    print(f"alpha {a.alpha} two-sided, power {a.power}")
    print(f"users per arm: {n:,}  (total for 2 arms: {2 * n:,})")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("srm", help="sample ratio mismatch chi-square test")
    s.add_argument("--observed", type=int, nargs="+", required=True)
    s.add_argument("--expected", type=float, nargs="+", help="expected shares, default equal")
    s.add_argument("--threshold", type=float, default=0.001)
    s.set_defaults(fn=cmd_srm)
    p = sub.add_parser("proportions", help="two-proportion z-test with CIs")
    p.add_argument("--control", type=int, nargs=2, metavar=("CONVERSIONS", "USERS"), required=True)
    p.add_argument("--treatment", type=int, nargs=2, metavar=("CONVERSIONS", "USERS"), required=True)
    p.add_argument("--alpha", type=float, default=0.05)
    p.set_defaults(fn=cmd_proportions)
    z = sub.add_parser("sample-size", help="users per arm for a conversion metric")
    z.add_argument("--baseline", type=float, required=True)
    z.add_argument("--mde", type=float, required=True, help="minimum detectable effect")
    z.add_argument("--relative", action="store_true", help="interpret mde as relative lift")
    z.add_argument("--alpha", type=float, default=0.05)
    z.add_argument("--power", type=float, default=0.8)
    z.set_defaults(fn=cmd_sample_size)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
