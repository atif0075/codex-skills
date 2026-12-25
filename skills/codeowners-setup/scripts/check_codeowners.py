#!/usr/bin/env python3
"""Lint a GitHub CODEOWNERS file against the files tracked in a git repo.

Reports syntax GitHub ignores (negation, character ranges, bad owners),
tracked files with no owner, rules that match no file, and rules that are
always overridden by a later rule (last match wins). With --explain, prints
the winning rule for specific paths.

Usage:
  python3 check_codeowners.py [repo_dir] [--strict] [--explain PATH ...]

Exit codes: 0 ok, 1 problems found (syntax errors always; unowned files and
dead rules only with --strict), 2 usage error. Standard library only.
Matching follows GitHub's documented gitignore-style rules closely but is
an approximation: confirm edge cases in the GitHub UI or the codeowners
errors API.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

LOCATIONS = [".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS"]
OWNER_RE = re.compile(r"^(@[A-Za-z0-9-]+(/[A-Za-z0-9._-]+)?|[^@\s]+@[^@\s]+\.[^@\s]+)$")


def glob_to_regex(pattern: str) -> re.Pattern[str]:
    anchored = pattern.startswith("/") or "/" in pattern.rstrip("/")
    dir_only = pattern.endswith("/")
    p = pattern.strip("/")
    out, i = [], 0
    while i < len(p):
        if p.startswith("**/", i):
            out.append("(?:.*/)?"); i += 3
        elif p.startswith("**", i):
            out.append(".*"); i += 2
        elif p[i] == "*":
            out.append("[^/]*"); i += 1
        elif p[i] == "?":
            out.append("[^/]"); i += 1
        else:
            out.append(re.escape(p[i])); i += 1
    body = "".join(out)
    prefix = "^" if anchored else "^(?:.*/)?"
    last = p.rsplit("/", 1)[-1]
    if dir_only:
        suffix = "/.*$"
    elif last == "*" and "/" in p:
        suffix = "$"  # docs/* matches direct children only
    else:
        suffix = "(?:/.*)?$"
    return re.compile(prefix + body + suffix)


def parse(path: Path):
    rules, errors = [], []
    for n, raw in enumerate(path.read_text().splitlines(), start=1):
        line = raw.split(" #", 1)[0].strip() if not raw.lstrip().startswith("#") else ""
        if not line:
            continue
        parts = line.split()
        pattern, owners = parts[0], parts[1:]
        if pattern.startswith("!"):
            errors.append(f"line {n}: negation '{pattern}' is not supported; GitHub skips this line")
            continue
        if "[" in pattern or "]" in pattern:
            errors.append(f"line {n}: character ranges in '{pattern}' are not supported")
            continue
        if pattern.startswith("\\#"):
            errors.append(f"line {n}: escaping '#' with backslash is not supported")
            continue
        bad = [o for o in owners if not OWNER_RE.match(o)]
        if bad:
            errors.append(f"line {n}: invalid owner(s) {bad}; use @user, @org/team or an email")
        rules.append({"line": n, "pattern": pattern, "owners": owners,
                      "rx": glob_to_regex(pattern), "matched": 0, "won": 0})
    return rules, errors


def winner(rules, f):
    hit = None
    for r in rules:
        if r["rx"].match(f):
            r["matched"] += 1
            hit = r
    return hit


def main() -> int:
    ap = argparse.ArgumentParser(description="Lint a CODEOWNERS file")
    ap.add_argument("repo", nargs="?", default=".")
    ap.add_argument("--strict", action="store_true", help="fail on unowned files and dead rules")
    ap.add_argument("--explain", nargs="+", metavar="PATH", help="show the winning rule per path")
    args = ap.parse_args()
    repo = Path(args.repo)

    found = [repo / p for p in LOCATIONS if (repo / p).is_file()]
    if not found:
        print("error: no CODEOWNERS in .github/, root or docs/", file=sys.stderr)
        return 2
    co = found[0]
    if len(found) > 1:
        print(f"warning: GitHub uses only {found[0].relative_to(repo)}; ignoring "
              + ", ".join(str(f.relative_to(repo)) for f in found[1:]))
    if co.stat().st_size > 3 * 1024 * 1024:
        print("error: CODEOWNERS over 3 MB is ignored by GitHub")
        return 1

    rules, errors = parse(co)
    try:
        files = subprocess.run(["git", "-C", str(repo), "ls-files"], check=True,
                               capture_output=True, text=True).stdout.splitlines()
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        print(f"error: cannot list tracked files: {exc}", file=sys.stderr)
        return 2

    if args.explain:
        for f in args.explain:
            r = winner(rules, f)
            if r is None:
                print(f"{f}: no owner (no rule matches)")
            elif not r["owners"]:
                print(f"{f}: explicitly unowned by line {r['line']} '{r['pattern']}'")
            else:
                print(f"{f}: line {r['line']} '{r['pattern']}' -> {' '.join(r['owners'])}")
        return 0

    unowned = []
    for f in files:
        r = winner(rules, f)
        if r is None or not r["owners"]:
            unowned.append(f)
        if r is not None:
            r["won"] += 1

    dead = [r for r in rules if r["matched"] == 0]
    shadowed = [r for r in rules if r["matched"] > 0 and r["won"] == 0]

    print(f"CODEOWNERS: {co.relative_to(repo)}  rules: {len(rules)}  tracked files: {len(files)}")
    for e in errors:
        print(f"SYNTAX  {e}")
    for r in dead:
        print(f"DEAD    line {r['line']}: '{r['pattern']}' matches no tracked file")
    for r in shadowed:
        print(f"SHADOW  line {r['line']}: '{r['pattern']}' always overridden by a later rule")
    pct = 100 * (len(files) - len(unowned)) / max(len(files), 1)
    print(f"COVERAGE {pct:.1f}% owned; {len(unowned)} file(s) without an owner")
    for f in unowned[:20]:
        print(f"  unowned: {f}")
    if len(unowned) > 20:
        print(f"  ... {len(unowned) - 20} more")

    failed = bool(errors) or (args.strict and (unowned or dead))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
