#!/usr/bin/env python3
"""Heuristic scan of .sql files for risky SQL patterns.

Usage: python3 sql_risk_scan.py <file-or-dir> [more paths...]

Flags statements that commonly cause data loss, wrong results or slow queries:
UPDATE/DELETE without WHERE, DROP/TRUNCATE, NOT IN with a subquery, LIMIT without
ORDER BY, leading-wildcard LIKE, functions wrapped around columns in WHERE,
SELECT *, BETWEEN on timestamps, and DDL that locks tables (CREATE INDEX without
CONCURRENTLY, ADD CONSTRAINT without NOT VALID).

It is a regex heuristic, not a parser: treat every hit as a prompt to read the
statement, and expect false positives. Exits 1 if any HIGH finding exists, else 0.
Only the standard library is used.
"""
import pathlib
import re
import sys

RULES = [
    ("HIGH", "UPDATE without WHERE", re.compile(r"^\s*UPDATE\b(?!.*\bWHERE\b)", re.I | re.S)),
    ("HIGH", "DELETE without WHERE", re.compile(r"^\s*DELETE\s+FROM\b(?!.*\bWHERE\b)", re.I | re.S)),
    ("HIGH", "DROP or TRUNCATE (destructive)", re.compile(r"^\s*(DROP\s+(TABLE|SCHEMA|DATABASE|COLUMN)|TRUNCATE)\b|\bDROP\s+COLUMN\b", re.I)),
    ("HIGH", "NOT IN with subquery (returns no rows if subquery yields NULL)", re.compile(r"\bNOT\s+IN\s*\(\s*SELECT\b", re.I)),
    ("MED", "CREATE INDEX without CONCURRENTLY (Postgres: blocks writes)", re.compile(r"\bCREATE\s+(UNIQUE\s+)?INDEX\b(?!\s+CONCURRENTLY)", re.I)),
    ("MED", "ADD FOREIGN KEY/CHECK without NOT VALID (Postgres: scans under lock)", re.compile(r"\bADD\s+CONSTRAINT\b(?=.*\b(FOREIGN\s+KEY|CHECK)\b)(?!.*\bNOT\s+VALID\b)", re.I | re.S)),
    ("MED", "LIMIT without ORDER BY (nondeterministic rows)", re.compile(r"^(?!.*\bORDER\s+BY\b).*\bLIMIT\s+\d+", re.I | re.S)),
    ("MED", "Leading-wildcard LIKE (cannot use B-tree index)", re.compile(r"\bI?LIKE\s+'%", re.I)),
    ("MED", "Function on column in WHERE (may defeat index)", re.compile(r"\bWHERE\b.*\b(LOWER|UPPER|DATE|DATE_TRUNC|CAST|COALESCE|TRIM|YEAR|MONTH)\s*\(\s*[a-z_][a-z0-9_.]*\s*[,)]", re.I | re.S)),
    ("MED", "BETWEEN on a timestamp-like column (inclusive upper bound)", re.compile(r"\b\w*(_at|time|date|ts)\s+BETWEEN\b", re.I)),
    ("LOW", "SELECT * (fragile column list, prevents covering indexes)", re.compile(r"\bSELECT\s+(DISTINCT\s+)?\*", re.I)),
    ("LOW", "OFFSET pagination (slow at depth)", re.compile(r"\bOFFSET\s+\d{4,}", re.I)),
]


def statements(text: str):
    """Split on semicolons outside quotes and comments, tracking start line."""
    text = re.sub(r"--[^\n]*", lambda m: " " * len(m.group()), text)
    text = re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group()), text, flags=re.S)
    buf, line, start, in_q = [], 1, 1, False
    for ch in text:
        if ch == "'":
            in_q = not in_q
        if ch == ";" and not in_q:
            yield start, "".join(buf)
            buf, start = [], line
            continue
        if ch == "\n":
            line += 1
            if not "".join(buf).strip():
                start = line
        buf.append(ch)
    if "".join(buf).strip():
        yield start, "".join(buf)


def scan(path: pathlib.Path):
    findings = []
    for start, stmt in statements(path.read_text(encoding="utf-8", errors="replace")):
        body = stmt.strip()
        if not body:
            continue
        first = body.splitlines()[0][:90]
        for sev, label, rx in RULES:
            if rx.search(body):
                findings.append((sev, path, start, label, first))
    return findings


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: python3 sql_risk_scan.py <file-or-dir> [...]", file=sys.stderr)
        return 2
    files = []
    for arg in sys.argv[1:]:
        p = pathlib.Path(arg)
        if p.is_dir():
            files += sorted(p.rglob("*.sql"))
        elif p.is_file():
            files.append(p)
        else:
            print(f"error: {arg} not found", file=sys.stderr)
            return 2
    findings = [f for path in files for f in scan(path)]
    order = {"HIGH": 0, "MED": 1, "LOW": 2}
    for sev, path, line, label, first in sorted(findings, key=lambda f: (order[f[0]], str(f[1]), f[2])):
        print(f"{sev:4} {path}:{line}  {label}\n       {first}")
    counts = {s: sum(1 for f in findings if f[0] == s) for s in order}
    print(f"\n{len(files)} file(s) scanned: {counts['HIGH']} high, {counts['MED']} medium, {counts['LOW']} low")
    return 1 if counts["HIGH"] else 0


if __name__ == "__main__":
    sys.exit(main())
