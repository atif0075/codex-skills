#!/usr/bin/env python3
"""Check a JSON-lines log sample for structure, schema and leaked secrets.

Usage:
  python3 scripts/check_logs.py sample.jsonl --require timestamp,level,message
  python3 scripts/check_logs.py sample.jsonl --require-one trace_id,request_id
  cat sample.jsonl | python3 scripts/check_logs.py -

Exits 0 when no findings, 1 when any finding, 2 on usage errors. Standard library only.
"""
import argparse
import json
import re
import sys

DEFAULT_LEVELS = {"trace", "debug", "info", "warn", "warning", "error", "fatal", "critical"}
LEVEL_KEYS = ("level", "severity", "log.level", "severity_text", "levelname")

SECRET_PATTERNS = {
    "bearer token": re.compile(r"\bBearer\s+[A-Za-z0-9\-._~+/]{16,}=*", re.I),
    "jwt": re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"),
    "aws access key": re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b"),
    "private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "password field": re.compile(r'"(password|passwd|secret|api_key|apikey)"\s*:\s*"(?!\[REDACTED\]|\*+")[^"]+"', re.I),
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
}
CARD = re.compile(r"\b(?:\d[ -]?){13,19}\b")


def luhn_ok(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d *= 2
            if d > 9:
                d -= 9
        total += d
        alt = not alt
    return total % 10 == 0


def flatten(obj, prefix=""):
    out = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            key = f"{prefix}.{k}" if prefix else str(k)
            if isinstance(v, dict):
                out[key] = v  # keep the parent so "error" as an object still counts
                out.update(flatten(v, key))
            else:
                out[key] = v
    return out


def type_name(v):
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, (int, float)):
        return "number"
    if isinstance(v, str):
        return "string"
    if isinstance(v, list):
        return "array"
    return "object"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", help="JSON-lines file, or - for stdin")
    ap.add_argument("--require", default="", help="comma-separated fields every line must have (dotted for nested)")
    ap.add_argument("--require-one", default="", help="comma-separated fields; each line needs at least one")
    ap.add_argument("--levels", default=",".join(sorted(DEFAULT_LEVELS)), help="allowed level values")
    ap.add_argument("--allow-email", action="store_true", help="do not flag email addresses")
    ap.add_argument("--max-report", type=int, default=20, help="max findings printed per category")
    args = ap.parse_args()

    required = [f for f in args.require.split(",") if f]
    one_of = [f for f in args.require_one.split(",") if f]
    levels = {x.strip().lower() for x in args.levels.split(",") if x.strip()}

    try:
        fh = sys.stdin if args.path == "-" else open(args.path, encoding="utf-8", errors="replace")
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    findings: dict[str, list[str]] = {}
    field_types: dict[str, dict[str, int]] = {}
    total = parsed = 0

    def add(cat, msg):
        findings.setdefault(cat, []).append(msg)

    with fh:
        for n, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            total += 1
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                add("not JSON", f"line {n}: {line[:100]}")
                continue
            if not isinstance(obj, dict):
                add("not a JSON object", f"line {n}")
                continue
            parsed += 1
            flat = flatten(obj)
            for f in required:
                if f not in flat:
                    add("missing required field", f"line {n}: {f}")
            if one_of and not any(f in flat for f in one_of):
                add("missing correlation field", f"line {n}: none of {', '.join(one_of)}")
            for key in LEVEL_KEYS:
                if key in flat and isinstance(flat[key], str):
                    if flat[key].lower() not in levels:
                        add("unknown level", f"line {n}: {key}={flat[key]!r}")
                    break
            for k, v in flat.items():
                if isinstance(v, dict):
                    continue
                field_types.setdefault(k, {}).setdefault(type_name(v), n)
            for name, rx in SECRET_PATTERNS.items():
                if name == "email" and args.allow_email:
                    continue
                if rx.search(line):
                    add("possible secret or PII", f"line {n}: {name}")
            for m in CARD.finditer(line):
                digits = re.sub(r"\D", "", m.group())
                if 13 <= len(digits) <= 19 and luhn_ok(digits):
                    add("possible secret or PII", f"line {n}: card-like number")
                    break

    for k, types in field_types.items():
        real = {t: ln for t, ln in types.items() if t != "null"}
        if len(real) > 1:
            desc = ", ".join(f"{t} (first line {ln})" for t, ln in sorted(real.items()))
            add("field type conflict", f"{k}: {desc}")

    print(f"lines: {total}, parsed JSON objects: {parsed}")
    if not findings:
        print("OK: no findings")
        return 0
    for cat, items in findings.items():
        print(f"\n{cat}: {len(items)}")
        for item in items[: args.max_report]:
            print(f"  {item}")
        if len(items) > args.max_report:
            print(f"  ... {len(items) - args.max_report} more")
    return 1


if __name__ == "__main__":
    sys.exit(main())
