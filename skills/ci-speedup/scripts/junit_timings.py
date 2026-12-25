#!/usr/bin/env python3
"""Summarise JUnit XML timings and propose timing-balanced test shards.

Usage:
  python3 junit_timings.py <file-or-dir> [--top 15] [--shards 4] [--json]

Reads every *.xml under the path, aggregates testcase time per test and per file
(uses the 'file' attribute, else the classname), prints the slowest entries and a
greedy longest-first split of files into N shards. Exits 1 if no testcases found.
"""
import argparse
import json
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path


def load(paths):
    tests = []
    for p in paths:
        try:
            root = ET.parse(p).getroot()
        except ET.ParseError as exc:
            print(f"warn: skipping {p}: {exc}", file=sys.stderr)
            continue
        for tc in root.iter("testcase"):
            try:
                t = float(tc.get("time") or 0)
            except ValueError:
                t = 0.0
            group = tc.get("file") or tc.get("classname") or "(unknown)"
            tests.append((f"{group}::{tc.get('name', '?')}", group, t))
    return tests


def split(files, n):
    shards = [[0.0, []] for _ in range(n)]
    for name, secs in sorted(files.items(), key=lambda kv: -kv[1]):
        target = min(shards, key=lambda s: s[0])
        target[0] += secs
        target[1].append(name)
    return shards


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--top", type=int, default=15)
    ap.add_argument("--shards", type=int, default=0)
    ap.add_argument("--json", action="store_true", help="print shard file lists as JSON")
    a = ap.parse_args()

    root = Path(a.path)
    paths = [root] if root.is_file() else sorted(root.rglob("*.xml"))
    tests = load(paths)
    if not tests:
        print(f"error: no testcases found under {root}", file=sys.stderr)
        return 1

    per_file = defaultdict(float)
    for _, group, t in tests:
        per_file[group] += t
    total = sum(t for *_, t in tests)

    if a.json and a.shards:
        out = [{"shard": i + 1, "seconds": round(s[0], 2), "files": s[1]}
               for i, s in enumerate(split(per_file, a.shards))]
        print(json.dumps(out, indent=2))
        return 0

    print(f"{len(tests)} tests in {len(per_file)} files, {total:.1f}s total ({len(paths)} report files)\n")
    print(f"Slowest {a.top} tests:")
    for name, _, t in sorted(tests, key=lambda x: -x[2])[: a.top]:
        print(f"  {t:8.2f}s  {name}")
    print(f"\nSlowest {a.top} files:")
    for name, t in sorted(per_file.items(), key=lambda kv: -kv[1])[: a.top]:
        print(f"  {t:8.2f}s  {100 * t / total if total else 0:5.1f}%  {name}")
    if a.shards:
        shards = split(per_file, a.shards)
        longest = max(s[0] for s in shards)
        print(f"\nBalanced split into {a.shards} shards (critical path {longest:.1f}s vs {total:.1f}s serial):")
        for i, (secs, names) in enumerate(shards, 1):
            print(f"  shard {i}: {secs:7.1f}s  {len(names)} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
