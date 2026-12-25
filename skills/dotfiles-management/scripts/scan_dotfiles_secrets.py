#!/usr/bin/env python3
"""Scan a dotfiles repo or source directory for secrets before it is committed or pushed.

Standard library only. Prints one line per finding with the value masked, and exits 1 if
anything was found, 0 if clean, 2 on bad arguments.

Usage:
  python3 scan_dotfiles_secrets.py ~/.local/share/chezmoi
  python3 scan_dotfiles_secrets.py ~/dotfiles --allow 'example|dummy|changeme'

Covers common token formats (GitHub, OpenAI, Anthropic-style sk- keys, AWS, Slack, Stripe,
Google API keys, npm), private key blocks, credential-bearing URLs, and suspicious
assignments such as `export API_TOKEN=...` in shell rc files. Template expressions such
as {{ onepasswordRead ... }} or $(security find-generic-password ...) are not reported,
because they fetch secrets at apply time instead of storing them.
"""
from __future__ import annotations

import argparse
import os
import re
import sys

SKIP_DIRS = {".git", "node_modules", ".venv", "__pycache__"}
MAX_BYTES = 1_000_000

PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("private key block", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY")),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{60,})\b")),
    ("OpenAI-style key", re.compile(r"\bsk-(?:proj-|svcacct-|ant-)?[A-Za-z0-9_-]{20,}\b")),
    ("AWS access key id", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b")),
    ("Stripe secret key", re.compile(r"\b(?:sk|rk)_live_[A-Za-z0-9]{20,}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("npm token", re.compile(r"\bnpm_[A-Za-z0-9]{36}\b")),
    ("credentials in URL", re.compile(r"\b[a-z][a-z0-9+.-]*://[^/\s:@]+:[^/\s:@]{3,}@[^\s]+", re.I)),
    ("secret assignment", re.compile(
        r"""(?ix)\b(?:export\s+)?[A-Z0-9_]*(?:TOKEN|SECRET|PASSWORD|PASSWD|API_KEY|APIKEY|ACCESS_KEY)[A-Z0-9_]*
            \s*[:=]\s*["']?(?P<val>[^\s"'#]{8,})""")),
]

DYNAMIC = re.compile(r"\{\{|\$\(|\$\{|`|op://|keychain|security find-|pass show|bw get|getenv|os\.environ")


def mask(value: str) -> str:
    return value[:4] + "..." + value[-2:] if len(value) > 8 else "***"


def scan_file(path: str, allow: re.Pattern[str] | None) -> list[str]:
    try:
        if os.path.getsize(path) > MAX_BYTES:
            return []
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError:
        return []
    if b"\0" in data[:4096]:
        return []  # binary
    text = data.decode("utf-8", errors="replace")
    hits = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        for label, pat in PATTERNS:
            m = pat.search(line)
            if not m:
                continue
            value = m.groupdict().get("val") or m.group(0)
            if label == "secret assignment" and DYNAMIC.search(line):
                continue
            if allow and allow.search(line):
                continue
            hits.append(f"{path}:{lineno}: {label}: {mask(value)}")
            break
    return hits


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("--allow", help="regex; matching lines are ignored (placeholders)")
    args = ap.parse_args()
    root = os.path.expanduser(args.root)
    if not os.path.isdir(root):
        print(f"not a directory: {root}", file=sys.stderr)
        return 2
    allow = re.compile(args.allow, re.I) if args.allow else None
    findings: list[str] = []
    scanned = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            scanned += 1
            findings += scan_file(os.path.join(dirpath, name), allow)
    for f in findings:
        print(f)
    print(f"scanned {scanned} files, {len(findings)} finding(s)", file=sys.stderr)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
