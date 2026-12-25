#!/usr/bin/env python3
"""Audit a folder of save-file fixtures used for migration tests.

Checks that every fixture parses (JSON or gzip-compressed JSON), carries a
version field, that every version from the oldest supported to the current one
has at least one fixture, and optionally shows which key paths changed between
two saves.

Usage:
  python3 save_fixtures.py tests/save_fixtures --current 7
  python3 save_fixtures.py tests/save_fixtures --current 7 --min 3 --version-key meta.version
  python3 save_fixtures.py --diff old.json new.json

Exit code 0 when all checks pass, 1 when a fixture is unreadable, unversioned
or a version is missing. Standard library only.
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
from pathlib import Path


def load(path: Path):
    raw = path.read_bytes()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return json.loads(raw.decode("utf-8-sig"))


def get_path(data, dotted: str):
    cur = data
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def key_paths(data, prefix: str = "") -> set[str]:
    out: set[str] = set()
    if isinstance(data, dict):
        for k, v in data.items():
            p = f"{prefix}.{k}" if prefix else str(k)
            out.add(p)
            out |= key_paths(v, p)
    elif isinstance(data, list):
        for item in data[:50]:                     # sample list items; shapes usually repeat
            out |= key_paths(item, prefix + "[]")
    return out


def audit(folder: Path, current: int, minimum: int | None, version_key: str) -> int:
    files = sorted(p for p in folder.rglob("*") if p.is_file() and not p.name.startswith("."))
    if not files:
        print(f"FAIL: no fixtures in {folder}")
        return 1
    problems = 0
    by_version: dict[int, list[str]] = {}
    for f in files:
        try:
            data = load(f)
        except (OSError, ValueError, UnicodeDecodeError) as exc:
            print(f"FAIL  {f.name}: cannot parse ({exc.__class__.__name__}: {exc})")
            problems += 1
            continue
        version = get_path(data, version_key)
        if not isinstance(version, int):
            print(f"FAIL  {f.name}: missing integer '{version_key}'")
            problems += 1
            continue
        if version > current:
            print(f"FAIL  {f.name}: version {version} is newer than current {current}")
            problems += 1
        by_version.setdefault(version, []).append(f.name)
        print(f"ok    {f.name}: v{version}, {f.stat().st_size} bytes")

    if by_version:
        low = minimum if minimum is not None else min(by_version)
        missing = [v for v in range(low, current + 1) if v not in by_version]
        print(f"\nversions covered: {sorted(by_version)}; supported range v{low}..v{current}")
        if missing:
            print(f"FAIL: no fixture for versions {missing} (migration steps from these are untested)")
            problems += 1
    print("\nPASS" if not problems else f"\n{problems} problem(s)")
    return 1 if problems else 0


def diff(a: Path, b: Path) -> int:
    pa, pb = key_paths(load(a)), key_paths(load(b))
    for p in sorted(pb - pa):
        print(f"+ {p}")
    for p in sorted(pa - pb):
        print(f"- {p}")
    print(f"\n{len(pb - pa)} added, {len(pa - pb)} removed, {len(pa & pb)} unchanged key paths")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("folder", nargs="?", type=Path)
    ap.add_argument("--current", type=int, help="current save format version")
    ap.add_argument("--min", type=int, dest="minimum", help="oldest version still supported")
    ap.add_argument("--version-key", default="version", help="dotted path to the version field")
    ap.add_argument("--diff", nargs=2, type=Path, metavar=("OLD", "NEW"))
    args = ap.parse_args()
    if args.diff:
        return diff(*args.diff)
    if not args.folder or args.current is None:
        ap.error("folder and --current are required unless --diff is used")
    return audit(args.folder, args.current, args.minimum, args.version_key)


if __name__ == "__main__":
    sys.exit(main())
