#!/usr/bin/env python3
"""Lint a CHANGELOG.md written in Keep a Changelog style. Standard library only.

Checks: an [Unreleased] section, version headings as "## [X.Y.Z] - YYYY-MM-DD",
versions in descending order, valid change-type subsections, no empty subsections,
no duplicate versions, and link references for every bracketed version.

Usage: python3 scripts/check_changelog.py [CHANGELOG.md] [--require-unreleased-entries]
Exit code 0 when clean, 1 when problems are found, 2 on usage errors.
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import date
from pathlib import Path

TYPES = {"Added", "Changed", "Deprecated", "Removed", "Fixed", "Security"}
VERSION_RE = re.compile(
    r"^## \[(?P<ver>[^\]]+)\](?: - (?P<date>\d{4}-\d{2}-\d{2}))?(?P<rest>.*)$")
SEMVER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$")
LINKREF_RE = re.compile(r"^\[(?P<ver>[^\]]+)\]:\s+\S+")


def semver_key(v: str):
    m = SEMVER_RE.match(v)
    if not m:
        return None
    major, minor, patch, pre = m.groups()
    # A release sorts after any of its pre-releases.
    pre_key = (1,) if pre is None else (0, *[(0, int(p), "") if p.isdigit() else (1, 0, p)
                                             for p in pre.split(".")])
    return (int(major), int(minor), int(patch), pre_key)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", nargs="?", default="CHANGELOG.md")
    ap.add_argument("--require-unreleased-entries", action="store_true",
                    help="fail if [Unreleased] has no entries (use on PRs)")
    args = ap.parse_args()
    path = Path(args.path)
    if not path.is_file():
        print(f"error: {path} not found", file=sys.stderr)
        return 2

    lines = path.read_text(encoding="utf-8").splitlines()
    problems: list[str] = []
    versions: list[tuple[int, str]] = []
    linkrefs: set[str] = set()
    current: str | None = None
    current_type: tuple[int, str] | None = None
    entries_in_type = 0
    unreleased_entries = 0

    def close_type() -> None:
        if current_type and entries_in_type == 0:
            problems.append(f"line {current_type[0]}: '### {current_type[1]}' under [{current}] has no entries")

    for n, line in enumerate(lines, start=1):
        if m := LINKREF_RE.match(line):
            linkrefs.add(m["ver"])
            continue
        if line.startswith("## "):
            close_type()
            current_type, entries_in_type = None, 0
            m = VERSION_RE.match(line)
            if not m:
                problems.append(f"line {n}: version heading should look like '## [1.2.0] - 2026-03-01': {line!r}")
                current = None
                continue
            current = m["ver"]
            if m["rest"].strip() and "[YANKED]" not in m["rest"]:
                problems.append(f"line {n}: unexpected text after heading: {m['rest'].strip()!r}")
            if current == "Unreleased":
                if versions:
                    problems.append(f"line {n}: [Unreleased] must be the first version section")
            else:
                if not m["date"]:
                    problems.append(f"line {n}: [{current}] is missing ' - YYYY-MM-DD'")
                else:
                    try:
                        date.fromisoformat(m["date"])
                    except ValueError:
                        problems.append(f"line {n}: invalid date {m['date']}")
                if semver_key(current) is None:
                    problems.append(f"line {n}: [{current}] is not a SemVer version")
            versions.append((n, current))
        elif line.startswith("### "):
            close_type()
            name = line[4:].strip()
            if name not in TYPES:
                problems.append(f"line {n}: '### {name}' is not one of {', '.join(sorted(TYPES))}")
            current_type, entries_in_type = (n, name), 0
        elif line.lstrip().startswith(("- ", "* ")) and current_type:
            entries_in_type += 1
            if current == "Unreleased":
                unreleased_entries += 1
    close_type()

    names = [v for _, v in versions]
    if "Unreleased" not in names:
        problems.append("missing '## [Unreleased]' section at the top")
    seen: set[str] = set()
    for n, v in versions:
        if v in seen:
            problems.append(f"line {n}: duplicate version [{v}]")
        seen.add(v)
    released = [(n, v, semver_key(v)) for n, v in versions if v != "Unreleased" and semver_key(v)]
    for (n1, v1, k1), (n2, v2, k2) in zip(released, released[1:]):
        if k2 >= k1:
            problems.append(f"line {n2}: [{v2}] is not older than [{v1}] above it; list versions newest first")
    for n, v in versions:
        if v not in linkrefs:
            problems.append(f"line {n}: no link reference '[{v}]: <compare url>' at the bottom")
    if args.require_unreleased_entries and unreleased_entries == 0:
        problems.append("[Unreleased] has no entries; add one for this change")

    if problems:
        print(f"{path}: {len(problems)} problem(s)")
        for p in problems:
            print(f"  - {p}")
        return 1
    print(f"{path}: OK ({len(released)} released versions, {unreleased_entries} unreleased entries)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
