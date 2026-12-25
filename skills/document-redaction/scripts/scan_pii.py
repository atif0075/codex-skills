#!/usr/bin/env python3
"""Scan extracted document text for likely PII, with checksum validation.

Usage:
  python3 scan_pii.py FILE [FILE ...]        # human-readable report
  python3 scan_pii.py --json FILE            # JSON report (values masked)
  cat text.txt | python3 scan_pii.py -       # read stdin

Exit codes: 0 = no findings, 1 = findings, 2 = usage or read error.
Detects: email, card number (Luhn), IBAN (mod-97), US SSN, phone number, IPv4.
Values are always masked in output so the report itself does not leak data.
"""
import argparse
import json
import re
import sys

EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
CARD = re.compile(r"\b(?:\d[ -]?){12,18}\d\b")
IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]){11,30}\b")
SSN = re.compile(r"\b(\d{3})-(\d{2})-(\d{4})\b")
PHONE = re.compile(r"(?<![\w-])(?:\+\d{1,3}[ .-]?)?(?:\(\d{2,4}\)[ .-]?)?\d{2,4}[ .-]\d{3,4}[ .-]\d{3,4}(?![\w-])")
IPV4 = re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b")


def luhn_ok(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def iban_ok(raw: str) -> bool:
    s = raw.replace(" ", "")
    if not 15 <= len(s) <= 34:
        return False
    rearranged = s[4:] + s[:4]
    num = "".join(str(int(c, 36)) for c in rearranged)
    return int(num) % 97 == 1


def ssn_ok(m: re.Match) -> bool:
    area, group, serial = m.group(1), m.group(2), m.group(3)
    return not (area in ("000", "666") or area.startswith("9") or group == "00" or serial == "0000")


def mask(value: str) -> str:
    v = value.strip()
    if len(v) <= 4:
        return "*" * len(v)
    return v[:2] + "*" * (len(v) - 4) + v[-2:]


def scan(text: str):
    findings = []
    lines = text.splitlines()
    for lineno, line in enumerate(lines, 1):
        taken = []  # spans already claimed, so a card is not also reported as a phone

        def add(kind, m, report=True):
            span = m.span()
            if any(s < span[1] and span[0] < e for s, e in taken):
                return
            taken.append(span)
            if report:
                    findings.append({"line": lineno, "type": kind, "value": mask(m.group(0))})

        for m in EMAIL.finditer(line):
            add("email", m)
        for m in IBAN.finditer(line):
            if iban_ok(m.group(0)):
                add("iban", m)
        for m in CARD.finditer(line):
            digits = re.sub(r"\D", "", m.group(0))
            if 13 <= len(digits) <= 19:
                # long digit runs that fail Luhn are claimed silently so they are
                # not re-reported as phone numbers
                add("card_number", m, report=luhn_ok(digits))
        for m in SSN.finditer(line):
            if ssn_ok(m):
                add("us_ssn", m)
        for m in IPV4.finditer(line):
            add("ipv4", m)
        for m in PHONE.finditer(line):
            if len(re.sub(r"\D", "", m.group(0))) >= 9:
                add("phone", m)
    return findings


def main() -> int:
    ap = argparse.ArgumentParser(description="Scan text for likely PII (values masked).")
    ap.add_argument("files", nargs="+", help="text files to scan, or - for stdin")
    ap.add_argument("--json", action="store_true", help="emit JSON")
    args = ap.parse_args()

    report = {}
    for path in args.files:
        try:
            text = sys.stdin.read() if path == "-" else open(path, encoding="utf-8", errors="replace").read()
        except OSError as exc:
            print(f"error: cannot read {path}: {exc}", file=sys.stderr)
            return 2
        report[path] = scan(text)

    total = sum(len(v) for v in report.values())
    if args.json:
        print(json.dumps({"total": total, "files": report}, indent=2))
    else:
        for path, items in report.items():
            print(f"{path}: {len(items)} finding(s)")
            for f in items:
                print(f"  line {f['line']:>5}  {f['type']:<12} {f['value']}")
        print(f"TOTAL: {total} finding(s)" if total else "OK: no PII patterns found")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
