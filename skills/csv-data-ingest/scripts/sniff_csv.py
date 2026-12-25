#!/usr/bin/env python3
"""Inspect a delimited text file before loading it: encoding, BOM, line endings,
delimiter, header, ragged rows and columns that must stay text.

Usage: python3 sniff_csv.py <file> [--sample-bytes 2000000] [--encoding ENC]
Exit codes: 0 looks loadable, 1 problems found (ragged rows, undecodable bytes), 2 usage error.
"""
from __future__ import annotations

import argparse
import codecs
import collections
import csv
import io
import re
import sys

BOMS = [
    (codecs.BOM_UTF32_LE, "utf-32"), (codecs.BOM_UTF32_BE, "utf-32"),
    (codecs.BOM_UTF8, "utf-8-sig"), (codecs.BOM_UTF16_LE, "utf-16"), (codecs.BOM_UTF16_BE, "utf-16"),
]
CANDIDATES = ["utf-8", "cp1252", "latin-1"]
LEADING_ZERO = re.compile(r"^0\d+$")
SCI = re.compile(r"^\d(\.\d+)?E\+\d+$", re.I)
NULLISH = {"", "na", "n/a", "null", "none", "nan", "-", "#n/a"}


def detect_encoding(raw: bytes, forced: str | None) -> tuple[str, str]:
    if forced:
        return forced, "forced by --encoding"
    for bom, enc in BOMS:
        if raw.startswith(bom):
            return enc, f"BOM found ({enc})"
    for enc in CANDIDATES:
        try:
            raw.decode(enc)
        except UnicodeDecodeError:
            continue
        if enc == "utf-8":
            return enc, "valid UTF-8"
        if enc == "cp1252":
            return enc, "not valid UTF-8; decodes as cp1252 (Windows Western) - confirm with the source"
        return enc, "fallback latin-1 (every byte decodes; may be wrong)"
    return "latin-1", "fallback"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--sample-bytes", type=int, default=2_000_000)
    ap.add_argument("--encoding")
    a = ap.parse_args()
    try:
        with open(a.path, "rb") as f:
            raw = f.read(a.sample_bytes)
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if not raw:
        print("error: file is empty", file=sys.stderr)
        return 2
    problems = 0
    enc, why = detect_encoding(raw, a.encoding)
    # avoid cutting a multibyte char at the sample boundary
    text = raw.decode(enc, errors="replace")
    if len(raw) == a.sample_bytes:
        text = text.rsplit("\n", 1)[0]
    bad = text.count("�")
    print(f"encoding: {enc} ({why})")
    if bad:
        print(f"  WARNING: {bad} undecodable characters in sample")
        problems += 1
    if "Ã" in text and re.search(r"Ã[\x80-\xbf©¨¼¶]", text):
        print("  WARNING: looks like mojibake (UTF-8 bytes previously decoded as Latin-1)")
    crlf = text.count("\r\n")
    lf = text.count("\n") - crlf
    print(f"line endings: CRLF={crlf} LF={lf}")

    try:
        dialect = csv.Sniffer().sniff(text[:100_000], delimiters=",;\t|")
        delim = dialect.delimiter
    except csv.Error:
        delim = max(",;\t|", key=lambda d: text[:20_000].count(d))
        print("  sniffer failed; guessed delimiter by frequency")
    try:
        has_header = csv.Sniffer().has_header(text[:100_000])
    except (csv.Error, ValueError):
        has_header = True  # Sniffer could not decide; most exports have one
    print(f"delimiter: {delim!r}  header detected: {has_header}")

    rows = list(csv.reader(io.StringIO(text), delimiter=delim))
    if not rows:
        print("no rows parsed")
        return 1
    header = rows[0]
    body = rows[1:] if has_header else rows
    widths = collections.Counter(len(r) for r in body if r)
    expected = len(header)
    print(f"columns in first row: {expected}; data rows sampled: {len(body)}")
    print(f"row widths: {dict(widths.most_common(5))}")
    ragged = [i + 2 for i, r in enumerate(body) if r and len(r) != expected]
    if ragged:
        problems += 1
        print(f"  WARNING: {len(ragged)} ragged rows, first at lines {ragged[:5]} (unquoted delimiters or embedded newlines?)")
    if has_header:
        dupes = [h for h, c in collections.Counter(header).items() if c > 1]
        if dupes:
            print(f"  WARNING: duplicate header names: {dupes}")
        if any(h != h.strip() for h in header):
            print("  WARNING: header names with leading/trailing spaces")

    print("column notes:")
    for j, name in enumerate(header if has_header else [f"col{k}" for k in range(expected)]):
        vals = [r[j].strip() for r in body if len(r) > j]
        notes = []
        if any(LEADING_ZERO.match(v) for v in vals):
            notes.append("leading zeros -> read as text")
        if any(SCI.match(v) for v in vals):
            notes.append("scientific notation (Excel-mangled IDs?)")
        nullish = collections.Counter(v for v in vals if v.lower() in NULLISH)
        if nullish:
            notes.append(f"null-like tokens {dict(nullish.most_common(4))}")
        if any(re.match(r"^-?\d{1,3}(\.\d{3})+,\d+$", v) for v in vals):
            notes.append("European number format (1.234,56)")
        if notes:
            print(f"  {name!r}: " + "; ".join(notes))
    print("RESULT:", "problems found" if problems else "looks loadable")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
