#!/usr/bin/env python3
"""Check an SEO redirect map before it ships. Standard library only, offline.

Input: CSV with a header row containing the old and new URL columns (default
"old" and "new"; override with --old-col / --new-col).

Checks:
  - duplicate source URLs (same old URL mapped twice, possibly to different targets)
  - self-redirects (old == new after normalisation)
  - chains (a target that is itself redirected) and loops
  - relative or schemeless targets
  - many sources collapsed onto one target (often the homepage: soft-404 risk)
  - optional --inventory: URLs from the old-site crawl/GSC/backlinks that have no mapping
  - optional --flatten FILE: writes a chain-free map (each source -> final target)

Usage:
  python3 redirect_map_check.py redirects.csv
  python3 redirect_map_check.py redirects.csv --inventory old_urls.txt --flatten flat.csv
  python3 redirect_map_check.py map.csv --old-col source --new-col destination --collapse-threshold 20

Exit codes: 0 clean, 1 problems found, 2 bad input.
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter, defaultdict
from urllib.parse import urlsplit, urlunsplit


def norm(url: str, keep_query: bool) -> str:
    """Normalise for comparison: lowercase scheme/host, strip default ports and fragments."""
    url = url.strip()
    p = urlsplit(url)
    host = (p.hostname or "").lower()
    if p.port and not ((p.scheme == "http" and p.port == 80) or (p.scheme == "https" and p.port == 443)):
        host = f"{host}:{p.port}"
    path = p.path or "/"
    return urlunsplit((p.scheme.lower(), host, path, p.query if keep_query else "", ""))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("map_csv")
    ap.add_argument("--old-col", default="old")
    ap.add_argument("--new-col", default="new")
    ap.add_argument("--inventory", help="text file of old URLs (one per line) that must be mapped")
    ap.add_argument("--flatten", help="write a chain-free map to this CSV")
    ap.add_argument("--collapse-threshold", type=int, default=10,
                    help="warn when this many sources point at one target")
    ap.add_argument("--ignore-query", action="store_true", help="drop query strings when comparing")
    a = ap.parse_args()
    keep_q = not a.ignore_query

    try:
        with open(a.map_csv, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            if not reader.fieldnames or a.old_col not in reader.fieldnames or a.new_col not in reader.fieldnames:
                print(f"error: need columns '{a.old_col}' and '{a.new_col}', found {reader.fieldnames}", file=sys.stderr)
                return 2
            rows = [(r[a.old_col].strip(), r[a.new_col].strip()) for r in reader if r[a.old_col].strip()]
    except OSError as err:
        print(f"error: {err}", file=sys.stderr)
        return 2

    problems = 0
    mapping: dict[str, str] = {}
    targets_seen: dict[str, set[str]] = defaultdict(set)

    for old, new in rows:
        if not new:
            print(f"EMPTY TARGET  {old}")
            problems += 1
            continue
        if not urlsplit(new).scheme or not urlsplit(new).netloc:
            print(f"RELATIVE TARGET  {old} -> {new}  (use absolute https URLs)")
            problems += 1
        o, n = norm(old, keep_q), norm(new, keep_q)
        targets_seen[o].add(n)
        if o == n:
            print(f"SELF REDIRECT  {old}")
            problems += 1
            continue
        mapping[o] = n

    for o, ts in targets_seen.items():
        if len(ts) > 1:
            print(f"DUPLICATE SOURCE  {o} -> {sorted(ts)}")
            problems += 1

    final: dict[str, str] = {}
    for o in mapping:
        path, cur = [o], mapping[o]
        while cur in mapping:
            if cur in path:
                print(f"LOOP  {' -> '.join(path + [cur])}")
                problems += 1
                break
            path.append(cur)
            cur = mapping[cur]
        else:
            if len(path) > 1:
                print(f"CHAIN ({len(path)} hops)  {' -> '.join(path + [cur])}")
                problems += 1
            final[o] = cur

    counts = Counter(final.values())
    for target, c in counts.most_common():
        if c < a.collapse_threshold:
            break
        print(f"COLLAPSE  {c} sources -> {target}  (check these are true equivalents, not a soft-404 dump)")
        problems += 1

    if a.inventory:
        try:
            with open(a.inventory, encoding="utf-8") as f:
                inv = [line.strip() for line in f if line.strip() and not line.startswith("#")]
        except OSError as err:
            print(f"error: {err}", file=sys.stderr)
            return 2
        missing = [u for u in inv if norm(u, keep_q) not in mapping]
        for u in missing:
            print(f"UNMAPPED  {u}")
        problems += len(missing)
        print(f"inventory: {len(inv) - len(missing)}/{len(inv)} mapped")

    if a.flatten:
        with open(a.flatten, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["old", "new"])
            for o, n in final.items():
                w.writerow([o, n])
        print(f"wrote chain-free map with {len(final)} rows to {a.flatten}")

    print(f"\n{len(rows)} rows checked: {'clean' if not problems else f'{problems} problem(s)'}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
