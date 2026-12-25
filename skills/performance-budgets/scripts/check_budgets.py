#!/usr/bin/env python3
"""Check build output against size budgets, and optionally against a baseline.

Standard library only. Budgets live in a JSON file:

  {
    "root": "dist",
    "budgets": [
      {"name": "initial JS", "glob": "assets/index-*.js", "max_kb": 170, "compression": "gzip"},
      {"name": "all CSS", "glob": "assets/*.css", "max_kb": 40, "compression": "gzip"},
      {"name": "fonts", "glob": "assets/*.woff2", "max_kb": 120, "compression": "none"}
    ],
    "max_growth_pct": 5
  }

Each budget sums the matching files (gzip -9 size or raw size). With --baseline, any
budget that grew more than max_growth_pct versus the baseline also fails, even when it
is still under max_kb. --write saves current measurements as a new baseline.

Usage:
  python3 check_budgets.py budgets.json [--baseline perf-baseline.json] [--write out.json]

Exit code: 0 all within budget, 1 any budget exceeded or a glob matched nothing, 2 usage error.
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
from pathlib import Path


def measure(root: Path, pattern: str, compression: str) -> tuple[int, int]:
    total, count = 0, 0
    for f in sorted(root.glob(pattern)):
        if not f.is_file():
            continue
        data = f.read_bytes()
        total += len(gzip.compress(data, compresslevel=9, mtime=0)) if compression == "gzip" else len(data)
        count += 1
    return total, count


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("config", type=Path)
    ap.add_argument("--baseline", type=Path, help="previous measurements written by --write")
    ap.add_argument("--write", type=Path, help="write current measurements to this file")
    a = ap.parse_args()
    try:
        cfg = json.loads(a.config.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        print(f"cannot read config: {e}", file=sys.stderr)
        return 2
    root = (a.config.parent / cfg.get("root", ".")).resolve()
    if not root.is_dir():
        print(f"build output not found: {root} (run the production build first)", file=sys.stderr)
        return 2
    growth_limit = float(cfg.get("max_growth_pct", 0) or 0)
    baseline = {}
    if a.baseline and a.baseline.exists():
        baseline = json.loads(a.baseline.read_text(encoding="utf-8"))

    results, failed = {}, 0
    print(f"{'budget':28} {'files':>5} {'size kB':>9} {'limit kB':>9} {'vs base':>9}  status")
    for b in cfg["budgets"]:
        comp = b.get("compression", "gzip")
        size, count = measure(root, b["glob"], comp)
        kb = size / 1024
        results[b["name"]] = round(kb, 2)
        status = "ok"
        if count == 0:
            status = "FAIL no files matched"
        elif kb > b["max_kb"]:
            status = f"FAIL over by {kb - b['max_kb']:.1f} kB"
        delta = ""
        base = baseline.get(b["name"])
        if base and count:
            pct = (kb - base) / base * 100
            delta = f"{pct:+.1f}%"
            if growth_limit and pct > growth_limit and status == "ok":
                status = f"FAIL grew {pct:.1f}% (> {growth_limit:g}%)"
        if status != "ok":
            failed += 1
        print(f"{b['name'][:28]:28} {count:5d} {kb:9.1f} {b['max_kb']:9.1f} {delta:>9}  {status} [{comp}]")

    if a.write:
        a.write.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
        print(f"\nwrote measurements to {a.write}")
    print(f"\n{len(cfg['budgets'])} budgets, {failed} failing")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
