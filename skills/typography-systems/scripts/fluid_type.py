#!/usr/bin/env python3
"""Generate a fluid modular type scale as CSS clamp() custom properties.

Standard library only (Python 3.10+).

  python3 fluid_type.py
  python3 fluid_type.py --min-vw 360 --max-vw 1440 --min-base 16 --max-base 19 \
      --min-ratio 1.2 --max-ratio 1.333 --steps=-2:6 --prefix text

Each step interpolates linearly between its size at --min-vw and at --max-vw. The
preferred value mixes rem and vw so browser zoom and user font-size settings still
apply. Warnings are printed (exit code 1 with --strict) when a step grows more than
2.5x between bounds, which can break WCAG 1.4.4 resize-to-200% behaviour, or when the
base size drops below 16px.
"""
from __future__ import annotations

import argparse
import sys


def fmt(n: float) -> str:
    s = f"{n:.4f}".rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"


def clamp_expr(min_px: float, max_px: float, min_vw: float, max_vw: float, root: float) -> str:
    slope = (max_px - min_px) / (max_vw - min_vw)
    intercept_px = min_px - slope * min_vw
    lo, hi = sorted((min_px, max_px))
    sign = "-" if slope < 0 else "+"
    preferred = f"{fmt(intercept_px / root)}rem {sign} {fmt(abs(slope) * 100)}vw"
    if abs(slope) < 1e-9:
        return f"{fmt(min_px / root)}rem"
    return f"clamp({fmt(lo / root)}rem, {preferred}, {fmt(hi / root)}rem)"


def parse_steps(text: str) -> range:
    try:
        a, b = text.split(":")
        start, end = int(a), int(b)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("steps must look like -2:5") from exc
    if start > end:
        raise argparse.ArgumentTypeError("steps start must be <= end")
    return range(start, end + 1)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--min-vw", type=float, default=360, help="viewport width (px) where the min sizes apply")
    p.add_argument("--max-vw", type=float, default=1280, help="viewport width (px) where the max sizes apply")
    p.add_argument("--min-base", type=float, default=16, help="body size (px) at min viewport")
    p.add_argument("--max-base", type=float, default=18, help="body size (px) at max viewport")
    p.add_argument("--min-ratio", type=float, default=1.2, help="scale ratio at min viewport (1.2 minor third)")
    p.add_argument("--max-ratio", type=float, default=1.25, help="scale ratio at max viewport (1.25 major third)")
    p.add_argument("--steps", type=parse_steps, default=parse_steps("-2:5"), help="step range, e.g. -2:5")
    p.add_argument("--root", type=float, default=16, help="root font size in px used for rem")
    p.add_argument("--prefix", default="step", help="custom property prefix")
    p.add_argument("--strict", action="store_true", help="exit 1 if any warning is printed")
    a = p.parse_args()

    if a.max_vw <= a.min_vw:
        print("error: --max-vw must be greater than --min-vw", file=sys.stderr)
        return 2

    warnings: list[str] = []
    if a.min_base < 16:
        warnings.append(f"base size {fmt(a.min_base)}px at small screens is below 16px")

    rows = []
    print(f"/* Fluid type scale: {fmt(a.min_vw)}px -> {fmt(a.max_vw)}px, "
          f"base {fmt(a.min_base)}->{fmt(a.max_base)}px, ratio {a.min_ratio}->{a.max_ratio} */")
    print(":root {")
    for step in a.steps:
        lo = a.min_base * a.min_ratio ** step
        hi = a.max_base * a.max_ratio ** step
        name = f"--{a.prefix}-{step}" if step >= 0 else f"--{a.prefix}--{abs(step)}"
        print(f"  {name}: {clamp_expr(lo, hi, a.min_vw, a.max_vw, a.root)};")
        rows.append((name, lo, hi))
        if max(lo, hi) / min(lo, hi) > 2.5:
            warnings.append(f"{name} grows {max(lo, hi) / min(lo, hi):.2f}x; keep max/min <= 2.5 for zoom safety")
        if step < 0 and min(lo, hi) < 12:
            warnings.append(f"{name} drops to {min(lo, hi):.1f}px; avoid for anything users must read")
    print("}")

    print(f"\n{'token':<14}{'@' + fmt(a.min_vw) + 'px':>10}{'@' + fmt(a.max_vw) + 'px':>10}")
    for name, lo, hi in rows:
        print(f"{name:<14}{lo:>9.1f} {hi:>9.1f}")

    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    return 1 if (a.strict and warnings) else 0


if __name__ == "__main__":
    sys.exit(main())
