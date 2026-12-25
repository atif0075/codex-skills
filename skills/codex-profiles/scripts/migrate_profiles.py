#!/usr/bin/env python3
"""Split legacy [profiles.<name>] tables out of a Codex config.toml.

Codex 0.134.0 and later ignore [profiles.<name>] tables and the top-level
`profile = "<name>"` selector. Each profile must live in its own file,
$CODEX_HOME/<name>.config.toml, with top-level keys. This script moves the
text of each legacy table into that file (comments preserved) and removes
the legacy tables and selector from config.toml.

Usage:
  python3 scripts/migrate_profiles.py [CONFIG]            # dry run, prints the plan
  python3 scripts/migrate_profiles.py [CONFIG] --write    # apply; keeps CONFIG.bak

CONFIG defaults to $CODEX_HOME/config.toml (CODEX_HOME defaults to ~/.codex).
Exit codes: 0 success or nothing to do, 1 refused (conflict or unsupported form), 2 usage error.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
from pathlib import Path

HEADER = re.compile(r"^\s*(\[\[?)\s*([^\]]+?)\s*(\]\]?)\s*(#.*)?$")
NAME_OK = re.compile(r"^[A-Za-z0-9_-]+$")


def split_key(key: str) -> list[str]:
    """Split a dotted TOML key, honouring simple quoted segments."""
    parts, buf, quote = [], "", None
    for ch in key:
        if quote:
            if ch == quote:
                quote = None
            else:
                buf += ch
        elif ch in "\"'":
            quote = ch
        elif ch == ".":
            parts.append(buf.strip())
            buf = ""
        else:
            buf += ch
    parts.append(buf.strip())
    return parts


def join_key(parts: list[str]) -> str:
    return ".".join(p if re.fullmatch(r"[A-Za-z0-9_-]+", p) else f'"{p}"' for p in parts)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    home = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")).expanduser()
    ap.add_argument("config", nargs="?", default=str(home / "config.toml"))
    ap.add_argument("--write", action="store_true", help="apply the migration")
    args = ap.parse_args()

    cfg = Path(args.config).expanduser()
    if not cfg.is_file():
        print(f"error: {cfg} not found", file=sys.stderr)
        return 2
    lines = cfg.read_text(encoding="utf-8").splitlines(keepends=True)

    kept: list[str] = []
    profiles: dict[str, list[str]] = {}
    current: str | None = None
    selector = None
    problems = []
    seen_header = False  # top-level keys only exist before the first table header

    for number, line in enumerate(lines, 1):
        m = HEADER.match(line)
        if m:
            seen_header = True
            parts = split_key(m.group(2))
            if parts[0] == "profiles":
                if len(parts) == 1:
                    problems.append(f"line {number}: bare [profiles] table (inline profile definitions) must be migrated by hand")
                    current = None
                    kept.append(line)
                    continue
                name = parts[1]
                current = name
                body = profiles.setdefault(name, [])
                rest = parts[2:]
                if rest:
                    body.append(f"{m.group(1)}{join_key(rest)}{m.group(3)}\n")
                elif m.group(1) == "[[":
                    problems.append(f"line {number}: [[profiles.{name}]] array form is not supported")
                continue
            current = None
            kept.append(line)
            continue
        if current is not None:
            profiles[current].append(line)
            continue
        if not seen_header and re.match(r"^\s*profile\s*=", line):
            selector = line.strip()
            continue
        if not seen_header and re.match(r"^\s*profiles\s*\.", line):
            problems.append(f"line {number}: dotted profiles.* key outside a table must be migrated by hand")
        kept.append(line)

    if not profiles and not selector:
        print(f"nothing to migrate in {cfg}")
        return 0 if not problems else 1

    for name in profiles:
        if not NAME_OK.match(name):
            problems.append(f"profile name {name!r} has characters other than letters, digits, '-' and '_'")
        target = cfg.parent / f"{name}.config.toml"
        if target.exists():
            problems.append(f"{target} already exists; merge it by hand")

    print(f"config: {cfg}")
    for name, body in profiles.items():
        print(f"\n--- {cfg.parent / (name + '.config.toml')} ---")
        print("".join(body).rstrip() or "(empty profile)")
    if selector:
        print(f"\nremove selector: {selector}  (pass --profile on the command line instead)")
    if problems:
        print("\nrefusing to write:", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        return 1
    if not args.write:
        print("\ndry run only; re-run with --write to apply")
        return 0

    shutil.copy2(cfg, cfg.with_suffix(cfg.suffix + ".bak"))
    for name, body in profiles.items():
        text = "".join(body).strip("\n") + "\n"
        (cfg.parent / f"{name}.config.toml").write_text(f"# migrated from [profiles.{name}] in {cfg.name}\n" + text, encoding="utf-8")
    cfg.write_text("".join(kept), encoding="utf-8")
    print(f"\nwrote {len(profiles)} profile file(s); backup at {cfg}.bak")
    return 0


if __name__ == "__main__":
    sys.exit(main())
