#!/usr/bin/env python3
"""Lint tagged URLs against a UTM convention. Standard library only, works offline.

Reads URLs from a text file (one per line) or from a CSV column, and reports:
  - missing utm_source / utm_medium / utm_campaign
  - uppercase letters, spaces or characters outside [a-z0-9._-] in UTM values
  - utm_medium values outside the allowed list (GA4 default channel friendly)
  - UTM parameters after the # fragment (analytics never sees them)
  - repeated parameters, empty values, unknown utm_* keys
  - UTMs on internal links (--internal example.com)
  - the same campaign spelled several ways (case/separator variants)

Usage:
  python3 utm_lint.py links.txt
  python3 utm_lint.py campaigns.csv --column url --internal example.com
  python3 utm_lint.py links.txt --mediums cpc,email,social,paid_social,affiliate,referral,display

Exit codes: 0 clean, 1 problems found, 2 bad input.
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import defaultdict
from urllib.parse import parse_qsl, urlsplit

REQUIRED = ("utm_source", "utm_medium", "utm_campaign")
KNOWN = set(REQUIRED) | {
    "utm_term", "utm_content", "utm_id", "utm_source_platform",
    "utm_creative_format", "utm_marketing_tactic",
}
DEFAULT_MEDIUMS = (
    "cpc,paid_social,paid_search,display,email,social,organic_social,affiliate,"
    "referral,sms,push,audio,video,qr,partner"
)
VALUE_RE = re.compile(r"^[a-z0-9._-]+$")


def load_urls(path: str, column: str | None) -> list[str]:
    with open(path, newline="", encoding="utf-8") as f:
        if column:
            reader = csv.DictReader(f)
            if column not in (reader.fieldnames or []):
                raise SystemExit(f"error: column '{column}' not in {reader.fieldnames}")
            return [row[column].strip() for row in reader if row.get(column, "").strip()]
        return [line.strip() for line in f if line.strip() and not line.startswith("#")]


def norm(value: str) -> str:
    return re.sub(r"[\s_.-]+", "-", value.strip().lower())


def lint(urls: list[str], mediums: set[str], internal: list[str]) -> int:
    problems = 0
    campaigns: dict[str, set[str]] = defaultdict(set)

    for n, url in enumerate(urls, 1):
        issues: list[str] = []
        parts = urlsplit(url)
        if not parts.scheme or not parts.netloc:
            print(f"[{n}] {url}\n    - not an absolute URL")
            problems += 1
            continue
        if "utm_" in parts.fragment:
            issues.append("utm parameters are inside the #fragment; move them before '#'")
        pairs = parse_qsl(parts.query, keep_blank_values=True)
        utm = [(k, v) for k, v in pairs if k.lower().startswith("utm_")]
        host = parts.netloc.lower().split(":")[0]
        if internal and any(host == d or host.endswith("." + d) for d in internal):
            if utm:
                issues.append("UTMs on an internal link; they overwrite the real traffic source")
            if issues:
                print(f"[{n}] {url}")
                for i in issues:
                    print(f"    - {i}")
                problems += 1
            continue

        seen: dict[str, int] = defaultdict(int)
        for k, v in utm:
            seen[k] += 1
            if k != k.lower():
                issues.append(f"parameter name '{k}' must be lowercase")
            if k.lower() not in KNOWN:
                issues.append(f"unknown parameter '{k}'")
            if v == "":
                issues.append(f"{k} is empty")
            elif not VALUE_RE.match(v):
                issues.append(f"{k}='{v}' has uppercase, spaces or other characters (use a-z 0-9 . _ -)")
        for k, c in seen.items():
            if c > 1:
                issues.append(f"{k} appears {c} times")
        values = {k.lower(): v for k, v in utm}
        for k in REQUIRED:
            if k not in values:
                issues.append(f"missing {k}")
        medium = values.get("utm_medium", "")
        if medium and medium.lower() not in mediums:
            issues.append(f"utm_medium='{medium}' not in allowed list")
        if values.get("utm_campaign"):
            campaigns[norm(values["utm_campaign"])].add(values["utm_campaign"])

        if issues:
            problems += 1
            print(f"[{n}] {url}")
            for i in issues:
                print(f"    - {i}")

    for key, spellings in sorted(campaigns.items()):
        if len(spellings) > 1:
            problems += 1
            print(f"campaign spelled {len(spellings)} ways (reports will split): {sorted(spellings)}")

    print(f"\nchecked {len(urls)} URL(s): {'clean' if not problems else f'{problems} problem(s)'}")
    return 1 if problems else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", help="text file with one URL per line, or a CSV with --column")
    ap.add_argument("--column", help="CSV column holding the URL")
    ap.add_argument("--mediums", default=DEFAULT_MEDIUMS, help="comma-separated allowed utm_medium values")
    ap.add_argument("--internal", default="", help="comma-separated internal domains that must not carry UTMs")
    a = ap.parse_args()
    try:
        urls = load_urls(a.file, a.column)
    except OSError as err:
        print(f"error: {err}", file=sys.stderr)
        return 2
    if not urls:
        print("error: no URLs found", file=sys.stderr)
        return 2
    mediums = {m.strip().lower() for m in a.mediums.split(",") if m.strip()}
    internal = [d.strip().lower() for d in a.internal.split(",") if d.strip()]
    return lint(urls, mediums, internal)


if __name__ == "__main__":
    sys.exit(main())
