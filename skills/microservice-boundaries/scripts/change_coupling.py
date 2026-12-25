#!/usr/bin/env python3
"""Measure how often modules change together in git history (change coupling).

Groups each changed file into a module by its leading path segments, then counts, for
every pair of modules, the commits that touched both. High co-change between two
candidate services means they are not independent.

Usage:
  python3 change_coupling.py [--repo .] [--depth 1] [--since "12 months ago"]
                             [--prefix src/] [--min-commits 5] [--top 25]

Standard library only. Requires git on PATH. Exits 1 on error.
"""
from __future__ import annotations

import argparse
import itertools
import subprocess
import sys
from collections import Counter

MAX_FILES_PER_COMMIT = 200  # skip mass reformatting / vendoring commits


def module_of(path: str, prefix: str, depth: int) -> str | None:
    if prefix and not path.startswith(prefix):
        return None
    rest = path[len(prefix):] if prefix else path
    parts = rest.split("/")
    if len(parts) <= 1:  # file directly under prefix: not inside a module
        return None
    return "/".join(parts[: min(depth, len(parts) - 1)])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=".")
    ap.add_argument("--depth", type=int, default=1, help="path segments after prefix that name a module")
    ap.add_argument("--since", default="12 months ago")
    ap.add_argument("--prefix", default="", help="only consider files under this path, e.g. src/")
    ap.add_argument("--min-commits", type=int, default=5, help="ignore modules with fewer commits")
    ap.add_argument("--top", type=int, default=25)
    args = ap.parse_args()

    cmd = ["git", "-C", args.repo, "log", "--no-merges", f"--since={args.since}",
           "--name-only", "--pretty=format:--commit--"]
    try:
        out = subprocess.run(cmd, check=True, capture_output=True, text=True).stdout
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"error: git log failed: {exc}", file=sys.stderr)
        return 1

    commits: list[set[str]] = []
    for block in out.split("--commit--"):
        files = [f for f in block.strip().splitlines() if f.strip()]
        if not files or len(files) > MAX_FILES_PER_COMMIT:
            continue
        mods = {m for f in files if (m := module_of(f, args.prefix, args.depth))}
        if mods:
            commits.append(mods)

    if not commits:
        print("no commits matched; check --prefix, --depth and --since", file=sys.stderr)
        return 1

    per_module = Counter(m for c in commits for m in c)
    keep = {m for m, n in per_module.items() if n >= args.min_commits}
    pairs: Counter[tuple[str, str]] = Counter()
    for mods in commits:
        for a, b in itertools.combinations(sorted(mods & keep), 2):
            pairs[(a, b)] += 1

    print(f"commits analysed: {len(commits)}  modules: {len(keep)}  since: {args.since}\n")
    print(f"{'module A':<32} {'module B':<32} {'together':>8} {'A%':>5} {'B%':>5}")
    rows = sorted(pairs.items(), key=lambda kv: kv[1] / min(per_module[kv[0][0]], per_module[kv[0][1]]), reverse=True)
    for (a, b), n in rows[: args.top]:
        pa = 100 * n / per_module[a]
        pb = 100 * n / per_module[b]
        print(f"{a:<32} {b:<32} {n:>8} {pa:>4.0f}% {pb:>4.0f}%")
    print("\nA% = share of A's commits that also touched B. Above ~30% both ways: treat as one unit.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
