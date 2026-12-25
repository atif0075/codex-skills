#!/usr/bin/env python3
"""Lint an iCalendar (.ics) file against the RFC 5545 rules that most often break imports.

Usage: python3 lint_ics.py <file.ics> [more.ics ...]
Exit code 0 when no errors were found, 1 otherwise. Warnings do not fail the run.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

REQUIRED_EVENT = ("UID", "DTSTAMP", "DTSTART")


def unfold(raw: str) -> list[str]:
    """Join folded continuation lines (CRLF followed by a space or tab)."""
    lines: list[str] = []
    for line in re.split(r"\r\n|\n|\r", raw):
        if line[:1] in (" ", "\t") and lines:
            lines[-1] += line[1:]
        elif line:
            lines.append(line)
    return lines


def prop_name(line: str) -> str:
    return re.split(r"[;:]", line, maxsplit=1)[0].upper()


def params(line: str) -> dict[str, str]:
    head = line.split(":", 1)[0]
    out = {}
    for part in head.split(";")[1:]:
        if "=" in part:
            k, v = part.split("=", 1)
            out[k.upper()] = v.strip('"')
    return out


def value(line: str) -> str:
    return line.split(":", 1)[1] if ":" in line else ""


def lint(path: Path) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    data = path.read_bytes()
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return [f"{path}: not valid UTF-8"], []

    physical = data.split(b"\n")
    bare_lf = sum(1 for p in physical[:-1] if not p.endswith(b"\r"))
    if bare_lf:
        errors.append(f"{path}: {bare_lf} line(s) end with LF instead of CRLF")
    for n, p in enumerate(physical, 1):
        width = len(p.rstrip(b"\r"))
        if width > 75:
            warnings.append(f"{path}:{n}: line is {width} octets; fold at 75")
            break

    lines = unfold(text)
    if not lines or lines[0].upper() != "BEGIN:VCALENDAR" or lines[-1].upper() != "END:VCALENDAR":
        errors.append(f"{path}: must start with BEGIN:VCALENDAR and end with END:VCALENDAR")

    names = [prop_name(l) for l in lines]
    if "VERSION" not in names:
        errors.append(f"{path}: VCALENDAR is missing VERSION:2.0")
    if "PRODID" not in names:
        errors.append(f"{path}: VCALENDAR is missing PRODID")

    tz_defined = {value(l) for l in lines if prop_name(l) == "TZID"}
    stack: list[str] = []
    event: dict[str, str] = {}
    event_lines: list[str] = []
    uids: dict[str, int] = {}
    count = 0
    for line in lines:
        name = prop_name(line)
        if name == "BEGIN":
            stack.append(value(line).upper())
            if stack[-1] == "VEVENT":
                event, event_lines = {}, []
            continue
        if name == "END":
            comp = value(line).upper()
            if not stack or stack[-1] != comp:
                errors.append(f"{path}: END:{comp} does not match BEGIN:{stack[-1] if stack else '-'}")
            else:
                stack.pop()
            if comp == "VEVENT":
                count += 1
                label = f"{path}: VEVENT #{count} ({event.get('SUMMARY', 'no summary')})"
                for req in REQUIRED_EVENT:
                    if req not in event:
                        errors.append(f"{label} is missing {req}")
                if "DTEND" in event and "DURATION" in event:
                    errors.append(f"{label} has both DTEND and DURATION")
                uid = event.get("UID")
                if uid:
                    uids[uid] = uids.get(uid, 0) + 1
                start = event.get("DTSTART", "")
                end = event.get("DTEND", "")
                if start and end and len(start) == len(end) and end <= start:
                    errors.append(f"{label} DTEND {end} is not after DTSTART {start} (all-day end is exclusive)")
                for l in event_lines:
                    tzid = params(l).get("TZID")
                    if tzid and tzid not in tz_defined:
                        warnings.append(f"{label} uses TZID={tzid} with no VTIMEZONE; some clients will float or misplace it")
                        break
            continue
        if stack and stack[-1] == "VEVENT":
            event.setdefault(name, value(line))
            event_lines.append(line)

    if stack:
        errors.append(f"{path}: unclosed components: {', '.join(stack)}")
    for uid, n in uids.items():
        if n > 1 and "RECURRENCE-ID" not in names:
            errors.append(f"{path}: UID {uid} appears {n} times without RECURRENCE-ID overrides")
    if count == 0:
        warnings.append(f"{path}: no VEVENT components found")
    return errors, warnings


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__.strip())
        return 2
    all_errors = 0
    for arg in argv:
        path = Path(arg)
        if not path.is_file():
            print(f"error: {arg} not found")
            all_errors += 1
            continue
        errors, warnings = lint(path)
        for w in warnings:
            print(f"warn:  {w}")
        for e in errors:
            print(f"error: {e}")
        all_errors += len(errors)
        if not errors:
            print(f"ok:    {path}")
    return 1 if all_errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
