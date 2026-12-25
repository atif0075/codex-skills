#!/usr/bin/env python3
"""Scan SQL dumps, CSV and text files for data that looks like real PII or secrets.

Usage:
  python3 scan_pii.py PATH [PATH ...] [--allow-domain example.test] [--max-samples 3]

PATH may be a file or a directory (scanned recursively for .sql, .csv, .tsv, .txt,
.json, .jsonl, .ndjson). Exits 1 if anything is found, 0 if clean, 2 on usage errors.
Samples are partially masked so the report itself does not leak data.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

EXTENSIONS = {".sql", ".csv", ".tsv", ".txt", ".json", ".jsonl", ".ndjson"}
DEFAULT_ALLOWED = {"example.com", "example.org", "example.net", "example.test", "test", "invalid", "localhost"}

PATTERNS = {
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)\b"),
    "card": re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)"),
    "us_ssn": re.compile(r"(?<!\d)(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}(?!\d)"),
    "iban": re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b"),
    "phone": re.compile(r"(?<![\w.-])\+?\d{1,3}[ .-]?\(?\d{2,4}\)?[ .-]?\d{3,4}[ .-]?\d{3,4}(?![\w-])"),
    "jwt": re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
    "api_key": re.compile(r"\b(?:sk|pk|rk)_(?:live|test)_[A-Za-z0-9]{16,}\b|\bAKIA[0-9A-Z]{16}\b|\bgh[pousr]_[A-Za-z0-9]{36,}\b|\bxox[abpr]-[A-Za-z0-9-]{10,}\b"),
}


def luhn_ok(digits: str) -> bool:
    total, parity = 0, len(digits) % 2
    for i, ch in enumerate(digits):
        d = int(ch)
        if i % 2 == parity:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def mask(value: str) -> str:
    if len(value) <= 6:
        return value[0] + "*" * (len(value) - 1)
    return value[:3] + "*" * (len(value) - 5) + value[-2:]


def domain_allowed(domain: str, allowed: set[str]) -> bool:
    domain = domain.lower()
    return any(domain == a or domain.endswith("." + a) for a in allowed)


def scan_line(line: str, allowed: set[str]):
    taken: list[tuple[int, int]] = []  # spans already reported, so a card is not also a phone
    for kind, rx in PATTERNS.items():
        for m in rx.finditer(line):
            value = m.group(0)
            if any(m.start() < end and start < m.end() for start, end in taken):
                continue
            if kind == "email" and domain_allowed(m.group(1), allowed):
                continue
            if kind == "card":
                digits = re.sub(r"\D", "", value)
                if not (13 <= len(digits) <= 19) or len(set(digits)) == 1 or not luhn_ok(digits):
                    continue
            if kind == "phone":
                digits = re.sub(r"\D", "", value)
                # Skip obvious non-phones: dates, plain ids, fictional 555-01xx numbers.
                if len(digits) < 9 or re.fullmatch(r"(19|20)\d{6,}", digits) or "55501" in digits:
                    continue
                if not re.search(r"[ .()+-]", value):
                    continue
            taken.append(m.span())
            yield kind, value


def iter_files(paths: list[str]):
    for p in paths:
        path = Path(p)
        if path.is_dir():
            for f in sorted(path.rglob("*")):
                if f.is_file() and f.suffix.lower() in EXTENSIONS:
                    yield f
        elif path.is_file():
            yield path
        else:
            print(f"error: {p} does not exist", file=sys.stderr)
            sys.exit(2)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--allow-domain", action="append", default=[], help="email domain treated as fake (repeatable)")
    ap.add_argument("--max-samples", type=int, default=3)
    args = ap.parse_args()

    allowed = DEFAULT_ALLOWED | {d.lower().lstrip("@") for d in args.allow_domain}
    findings: dict[Path, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    counts: dict[Path, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    files = 0

    for f in iter_files(args.paths):
        files += 1
        with f.open("r", encoding="utf-8", errors="replace") as fh:
            for lineno, line in enumerate(fh, start=1):
                for kind, value in scan_line(line, allowed):
                    counts[f][kind] += 1
                    if len(findings[f][kind]) < args.max_samples:
                        findings[f][kind].append(f"line {lineno}: {mask(value)}")

    if not counts:
        print(f"clean: scanned {files} file(s), no PII-like values found")
        return 0

    total = 0
    for f in sorted(counts):
        print(f"\n{f}")
        for kind in sorted(counts[f]):
            n = counts[f][kind]
            total += n
            print(f"  {kind:8} {n:>8}")
            for s in findings[f][kind]:
                print(f"           {s}")
    print(f"\nFOUND {total} PII-like value(s) in {len(counts)} of {files} file(s)")
    return 1


if __name__ == "__main__":
    sys.exit(main())
