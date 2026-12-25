#!/usr/bin/env python3
"""Pre-release lint for a Go module directory.

Usage: python3 check_gomod.py [module_dir]

Errors (exit 1):
  - replace directive pointing at a local filesystem path
  - module path major suffix does not match the highest git tag for this module
  - missing module or go directive
Warnings (exit 0):
  - requirements pinned to pseudo-versions
  - go.work present in the module directory (check it is meant to be committed)
  - replace/exclude present (ignored by consumers of a library)
Standard library only; uses `git tag` when the directory is in a git repo.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

PSEUDO = re.compile(r"v\d+\.\d+\.\d+-(?:\d+\.)?(?:0\.)?\d{14}-[0-9a-f]{12}")
SEMVER_TAG = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")


def strip_comment(line: str) -> str:
    return line.split("//", 1)[0].strip()


def parse_gomod(text: str):
    module = go = None
    requires, replaces, excludes = [], [], []
    block = None
    for raw in text.splitlines():
        line = strip_comment(raw)
        if not line:
            continue
        if block:
            if line == ")":
                block = None
                continue
            entry = line
            kind = block
        else:
            m = re.match(r"^(\w+)\s*\($", line)
            if m:
                block = m.group(1)
                continue
            parts = line.split(None, 1)
            kind, entry = parts[0], parts[1] if len(parts) > 1 else ""
        if kind == "module":
            module = entry.strip('"')
        elif kind == "go":
            go = entry
        elif kind == "require":
            requires.append(entry)
        elif kind == "replace":
            replaces.append(entry)
        elif kind == "exclude":
            excludes.append(entry)
    return module, go, requires, replaces, excludes


def git_tags(mod_dir: Path) -> list[tuple[int, int, int]]:
    try:
        top = subprocess.run(["git", "-C", str(mod_dir), "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True, check=True).stdout.strip()
        out = subprocess.run(["git", "-C", str(mod_dir), "tag", "--list"],
                             capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return []
    rel = mod_dir.resolve().relative_to(Path(top).resolve()).as_posix()
    tag_prefix = "" if rel == "." else rel + "/"
    versions = []
    for tag in out.split():
        if not tag.startswith(tag_prefix):
            continue
        m = SEMVER_TAG.match(tag[len(tag_prefix):])
        if m:
            versions.append(tuple(int(x) for x in m.groups()))
    return sorted(versions)


def main() -> int:
    mod_dir = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    gomod = mod_dir / "go.mod"
    if not gomod.is_file():
        print(f"error: {gomod} not found")
        return 1
    module, go, requires, replaces, excludes = parse_gomod(gomod.read_text())
    errors, warnings = [], []

    if not module:
        errors.append("no module directive")
    if not go:
        errors.append("no go directive (add one with: go mod edit -go=<version>)")

    for r in replaces:
        target = r.split("=>", 1)[1].strip() if "=>" in r else ""
        if target.startswith(("./", "../", "/")) or re.match(r"^[A-Za-z]:\\", target):
            errors.append(f"local-path replace: {r}")
    if replaces:
        warnings.append(f"{len(replaces)} replace directive(s): consumers of this module ignore them")
    if excludes:
        warnings.append(f"{len(excludes)} exclude directive(s): consumers of this module ignore them")

    for r in requires:
        if PSEUDO.search(r):
            warnings.append(f"pseudo-version requirement: {r}")

    if (mod_dir / "go.work").exists():
        warnings.append("go.work present: build each module with GOWORK=off before release")

    if module:
        m = re.search(r"/v(\d+)$", module)
        path_major = int(m.group(1)) if m else 1
        tags = git_tags(mod_dir)
        if tags:
            tag_major = max(1, tags[-1][0])
            if path_major == tag_major + 1:
                warnings.append(f"module path is v{path_major} but no v{path_major} tag yet "
                                "(expected while preparing a new major release)")
            elif tag_major != path_major:
                errors.append(
                    f"highest tag is v{'.'.join(map(str, tags[-1]))} but module path "
                    f"'{module}' implies major v{path_major}")
            print(f"latest tag: v{'.'.join(map(str, tags[-1]))}")

    print(f"module: {module}  go: {go}  requires: {len(requires)}")
    for w in warnings:
        print(f"warn:  {w}")
    for e in errors:
        print(f"error: {e}")
    print("result:", "NOT release-ready" if errors else "release-ready")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
