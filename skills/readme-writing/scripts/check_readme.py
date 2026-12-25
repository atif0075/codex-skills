#!/usr/bin/env python3
"""Static checks for a README.md: structure, code fences, relative links, placeholders.

Usage: python3 check_readme.py README.md [--strict]
Exit codes: 0 clean (or warnings only), 1 errors found (or warnings with --strict), 2 usage error.
Standard library only; never touches the network.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

INSTALL_WORDS = ("install", "getting started", "setup", "set up", "quickstart", "quick start")
USAGE_WORDS = ("usage", "quickstart", "quick start", "example", "getting started", "how to use")
PLACEHOLDERS = re.compile(r"\b(TODO|TBD|FIXME|lorem ipsum|your-project-name|project-name-here)\b", re.I)
LINK = re.compile(r"!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
REF_DEF = re.compile(r"^\s*\[[^\]]+\]:\s*(\S+)", re.M)
HTML_SRC = re.compile(r"""(?:src|href)\s*=\s*["']([^"']+)["']""", re.I)
BADGE = re.compile(r"\[!\[[^\]]*\]\([^)]*\)\]\([^)]*\)")


def strip_code(text: str) -> tuple[str, list[tuple[int, str]]]:
    """Return text with fenced blocks blanked, plus (line_no, info_string) for each fence opener."""
    out, fences, in_fence, marker = [], [], False, ""
    for n, line in enumerate(text.splitlines(), start=1):
        m = re.match(r"^\s{0,3}(`{3,}|~{3,})(.*)$", line)
        if m and not in_fence:
            in_fence, marker = True, m.group(1)[0] * len(m.group(1))
            fences.append((n, m.group(2).strip()))
            out.append("")
            continue
        if in_fence and line.strip().startswith(marker):
            in_fence = False
            out.append("")
            continue
        out.append("" if in_fence else line)
    return "\n".join(out), fences


def main(argv: list[str]) -> int:
    args = [a for a in argv if not a.startswith("--")]
    strict = "--strict" in argv
    if len(args) != 1:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    path = Path(args[0])
    if not path.is_file():
        print(f"error: {path} not found", file=sys.stderr)
        return 2

    text = path.read_text(encoding="utf-8")
    prose, fences = strip_code(text)
    lines = prose.splitlines()
    errors: list[str] = []
    warnings: list[str] = []

    headings = [(i + 1, l.lstrip("#").strip().lower()) for i, l in enumerate(lines) if re.match(r"^#{1,6}\s", l)]
    h1 = [h for h in headings if re.match(r"^#\s", lines[h[0] - 1])]
    if not h1 and not re.search(r"<h1", text, re.I):
        errors.append("no H1 title (# Project name) found")
    if not any(any(w in h for w in INSTALL_WORDS) for _, h in headings):
        warnings.append("no Install / Getting started heading")
    if not any(any(w in h for w in USAGE_WORDS) for _, h in headings):
        warnings.append("no Usage / Quickstart / Example heading")
    if not re.search(r"licen[cs]e", text, re.I):
        warnings.append("license is never mentioned")

    for n, info in fences:
        if not info:
            warnings.append(f"line {n}: code fence has no language tag")
    if fences and fences[0][0] > 80:
        warnings.append(f"first code block starts at line {fences[0][0]}; readers want a command within the first screen")
    if not fences:
        warnings.append("no code blocks: README shows no install or usage command")

    badges = len(BADGE.findall(prose))
    if badges > 4:
        warnings.append(f"{badges} badges; keep at most 4 that carry real signal")

    for n, line in enumerate(lines, start=1):
        m = PLACEHOLDERS.search(line)
        if m:
            errors.append(f"line {n}: placeholder text '{m.group(0)}'")

    targets = [(m.group(1), prose[: m.start()].count("\n") + 1) for m in LINK.finditer(prose)]
    targets += [(m.group(1), prose[: m.start()].count("\n") + 1) for m in REF_DEF.finditer(prose)]
    targets += [(m.group(1), prose[: m.start()].count("\n") + 1) for m in HTML_SRC.finditer(prose)]
    base = path.resolve().parent
    anchors = {re.sub(r"[^\w\- ]", "", h).strip().replace(" ", "-") for _, h in headings}
    for target, n in targets:
        parsed = urlparse(target)
        if parsed.scheme in ("http", "https", "mailto", "data") or target.startswith("//"):
            continue
        if target.startswith("#"):
            if target[1:].lower() not in anchors:
                warnings.append(f"line {n}: anchor {target} matches no heading")
            continue
        rel = unquote(parsed.path)
        if not rel:
            continue
        candidate = (base / rel.lstrip("/")) if rel.startswith("/") else (base / rel)
        if not candidate.exists():
            errors.append(f"line {n}: relative link target missing: {target}")

    total = len(text.splitlines())
    if total > 400:
        warnings.append(f"{total} lines; consider moving reference material into docs/")

    for e in errors:
        print(f"ERROR   {e}")
    for w in warnings:
        print(f"WARN    {w}")
    print(f"\n{path}: {len(errors)} error(s), {len(warnings)} warning(s), {len(fences)} code block(s), {total} lines")
    return 1 if errors or (strict and warnings) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
