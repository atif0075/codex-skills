#!/usr/bin/env python3
"""Lint Cloudflare Pages _redirects and _headers files before deploying.

Usage:
    python3 check_pages_rules.py <build-output-dir>

Looks for <dir>/_redirects and <dir>/_headers (either may be absent) and checks
syntax, status codes, rule-count limits, line lengths, duplicate sources, self
redirects and external 200 rewrites. Prints one line per problem and exits 1 if
any error was found, 0 otherwise. Standard library only.

Limits used (from Cloudflare's Pages docs; re-check if they change):
  _redirects: 2,000 static + 100 dynamic rules, 1,000 chars per rule
  _headers:   100 rules, 2,000 chars per line
"""
import re
import sys
from pathlib import Path

VALID_CODES = {"200", "301", "302", "303", "307", "308"}
MAX_STATIC, MAX_DYNAMIC, MAX_REDIRECT_LINE = 2000, 100, 1000
MAX_HEADER_RULES, MAX_HEADER_LINE = 100, 2000
HEADER_NAME = re.compile(r"^[!]?\s*[A-Za-z0-9!#$%&'*+.^_`|~-]+$")


def check_redirects(path):
    errors, warnings = [], []
    static = dynamic = 0
    seen = {}
    for n, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        where = f"{path.name}:{n}"
        if len(line) > MAX_REDIRECT_LINE:
            errors.append(f"{where}: rule longer than {MAX_REDIRECT_LINE} chars")
        parts = line.split()
        if len(parts) not in (2, 3):
            errors.append(f"{where}: expected 'source destination [code]', got {len(parts)} fields")
            continue
        src, dst = parts[0], parts[1]
        code = parts[2] if len(parts) == 3 else "302"
        if code.endswith("!"):
            errors.append(f"{where}: forced '!' codes are not supported on Pages")
            code = code[:-1]
        if code not in VALID_CODES:
            errors.append(f"{where}: status {code} not in {sorted(VALID_CODES)}")
        if not src.startswith("/"):
            errors.append(f"{where}: source must be a path starting with '/' (domain-level redirects need Bulk Redirects)")
        if code == "200" and re.match(r"^https?://", dst):
            errors.append(f"{where}: 200 rewrites (proxying) only work to relative paths, not external URLs")
        if src == dst:
            errors.append(f"{where}: redirect to itself loops")
        if "*" in src or ":" in src:
            dynamic += 1
        else:
            static += 1
        if src in seen:
            warnings.append(f"{where}: duplicate source {src} (line {seen[src]} wins, first match applies)")
        else:
            seen[src] = n
        if ":splat" in dst and "*" not in src:
            errors.append(f"{where}: destination uses :splat but source has no '*'")
    if static > MAX_STATIC:
        errors.append(f"{path.name}: {static} static rules exceeds {MAX_STATIC}")
    if dynamic > MAX_DYNAMIC:
        errors.append(f"{path.name}: {dynamic} dynamic rules exceeds {MAX_DYNAMIC}")
    summary = f"{path.name}: {static} static, {dynamic} dynamic rules"
    return errors, warnings, summary


def check_headers(path):
    errors, warnings = [], []
    rules = 0
    current = None
    has_headers = False
    for n, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        where = f"{path.name}:{n}"
        if len(raw) > MAX_HEADER_LINE:
            errors.append(f"{where}: line longer than {MAX_HEADER_LINE} chars")
        if not raw.strip() or raw.strip().startswith("#"):
            continue
        if not raw[0].isspace():
            if current is not None and not has_headers:
                warnings.append(f"{path.name}: pattern '{current}' has no headers")
            current, has_headers = raw.strip(), False
            rules += 1
            if not (current.startswith("/") or current.startswith("https://")):
                errors.append(f"{where}: URL pattern must start with '/' or 'https://'")
            continue
        if current is None:
            errors.append(f"{where}: indented header before any URL pattern")
            continue
        body = raw.strip()
        if body.startswith("!"):
            if not HEADER_NAME.match(body):
                errors.append(f"{where}: detach line must be '! Header-Name'")
            has_headers = True
            continue
        if ":" not in body:
            errors.append(f"{where}: header line needs 'Name: value'")
            continue
        name = body.split(":", 1)[0].strip()
        if not HEADER_NAME.match(name):
            errors.append(f"{where}: invalid header name '{name}'")
        has_headers = True
    if current is not None and not has_headers:
        warnings.append(f"{path.name}: pattern '{current}' has no headers")
    if rules > MAX_HEADER_RULES:
        errors.append(f"{path.name}: {rules} rules exceeds {MAX_HEADER_RULES}")
    return errors, warnings, f"{path.name}: {rules} rules"


def main():
    if len(sys.argv) != 2:
        print("usage: python3 check_pages_rules.py <build-output-dir>", file=sys.stderr)
        return 2
    out = Path(sys.argv[1])
    if not out.is_dir():
        print(f"error: {out} is not a directory", file=sys.stderr)
        return 2
    errors, warnings = [], []
    found = False
    for name, fn in (("_redirects", check_redirects), ("_headers", check_headers)):
        p = out / name
        if p.exists():
            found = True
            e, w, s = fn(p)
            errors += e
            warnings += w
            print(s)
    if not found:
        print(f"no _redirects or _headers in {out} (they must be in the build output directory)")
    for w in warnings:
        print(f"warn:  {w}")
    for e in errors:
        print(f"error: {e}")
    print(f"{len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
