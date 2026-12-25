#!/usr/bin/env python3
"""Rank code hotspots for technical-debt triage: files that change often AND are
large or deeply nested are where debt costs the most. Standard library only;
needs git and must run inside a git checkout. Read-only.

score = commits_in_window * complexity_proxy, where complexity_proxy is
non-blank lines weighted by average indentation depth. Also counts
TODO/FIXME/HACK/XXX markers and distinct authors.

Usage:
  python3 scripts/debt_hotspots.py [--since 12.months] [--top 25] [--path src/]
                                   [--ext .py,.ts] [--csv out.csv]
"""
from __future__ import annotations

import argparse
import csv
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

MARKER_RE = re.compile(r"\b(TODO|FIXME|HACK|XXX)\b")
DEFAULT_EXT = (".py,.ts,.tsx,.js,.jsx,.mjs,.go,.rs,.java,.kt,.rb,.php,.cs,.swift,"
               ".scala,.ex,.exs,.c,.cc,.cpp,.h,.vue,.svelte,.dart")
SKIP_PARTS = {"node_modules", "vendor", "dist", "build", "generated", "__generated__",
              "migrations", "third_party"}


def git(*args: str) -> str:
    r = subprocess.run(["git", *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout


def complexity(path: Path) -> tuple[int, float, int]:
    """Return (non-blank lines, indentation-weighted size, marker count)."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return 0, 0.0, 0
    loc, weighted, markers = 0, 0.0, 0
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        loc += 1
        expanded = line.expandtabs(4)
        depth = (len(expanded) - len(expanded.lstrip(" "))) / 4
        weighted += 1 + depth
        markers += len(MARKER_RE.findall(line))
    return loc, weighted, markers


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--since", default="12.months", help="git --since window (default 12.months)")
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--path", default=".", help="limit to this path inside the repo")
    ap.add_argument("--ext", default=DEFAULT_EXT, help="comma-separated extensions to include")
    ap.add_argument("--csv", help="also write all rows to this CSV file")
    args = ap.parse_args()

    root = Path(git("rev-parse", "--show-toplevel").strip())
    exts = {e.strip().lower() for e in args.ext.split(",") if e.strip()}

    log = git("-C", str(root), "log", f"--since={args.since}", "--no-merges",
              "--format=@@%ae", "--name-only", "--", args.path)
    churn: Counter[str] = Counter()
    authors: defaultdict[str, set[str]] = defaultdict(set)
    author = ""
    for line in log.splitlines():
        if line.startswith("@@"):
            author = line[2:]
        elif line.strip():
            churn[line] += 1
            authors[line].add(author)

    rows = []
    for f, commits in churn.items():
        p = root / f
        if p.suffix.lower() not in exts or not p.is_file():
            continue
        if SKIP_PARTS.intersection(Path(f).parts):
            continue
        loc, weighted, markers = complexity(p)
        if loc == 0:
            continue
        rows.append({"file": f, "commits": commits, "authors": len(authors[f]), "loc": loc,
                     "avg_depth": round(weighted / loc - 1, 2), "markers": markers,
                     "score": round(commits * weighted)})

    if not rows:
        print(f"No matching source files changed since {args.since} under '{args.path}'")
        return 1
    rows.sort(key=lambda r: r["score"], reverse=True)

    print(f"Hotspots since {args.since} (score = commits x indentation-weighted size)\n")
    print(f"{'score':>9} {'commits':>7} {'authors':>7} {'loc':>6} {'depth':>5} {'todo':>4}  file")
    for r in rows[: args.top]:
        print(f"{r['score']:>9} {r['commits']:>7} {r['authors']:>7} {r['loc']:>6} "
              f"{r['avg_depth']:>5} {r['markers']:>4}  {r['file']}")
    total = sum(r["score"] for r in rows)
    top_share = sum(r["score"] for r in rows[: args.top]) / total if total else 0
    print(f"\n{len(rows)} files scored; top {min(args.top, len(rows))} hold {top_share:.0%} of total score.")

    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        print(f"Wrote {args.csv}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
