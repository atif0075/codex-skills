#!/usr/bin/env python3
"""Audit CMakeLists.txt and *.cmake files for legacy, directory-scoped patterns.

Usage: python3 cmake_legacy_audit.py [PATH ...]   (default: current directory)
Prints file:line: CODE message for each finding. Exits 1 when findings exist,
0 when clean, 2 on usage errors. Build trees, _deps and .git are skipped.
"""
import os
import re
import sys

SKIP_DIRS = {".git", "_deps", "node_modules", "vcpkg_installed", ".cache"}
SKIP_PREFIXES = ("build", "cmake-build-", "out")
CMD = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(")
KEYWORDS = {"PUBLIC", "PRIVATE", "INTERFACE", "LINK_PUBLIC", "LINK_PRIVATE", "LINK_INTERFACE_LIBRARIES"}

SIMPLE = {
    "include_directories": ("C001", "include_directories is directory-wide; use target_include_directories"),
    "link_directories": ("C002", "link_directories hides where libraries come from; link imported targets"),
    "add_definitions": ("C003", "add_definitions is directory-wide; use target_compile_definitions"),
    "add_compile_options": ("C004", "add_compile_options is directory-wide; prefer target_compile_options or an INTERFACE warnings target"),
    "link_libraries": ("C005", "link_libraries is directory-wide; use target_link_libraries"),
}


def strip_comments(text):
    out = []
    for line in text.splitlines():
        in_str = False
        cut = len(line)
        for i, ch in enumerate(line):
            if ch == '"' and (i == 0 or line[i - 1] != "\\"):
                in_str = not in_str
            elif ch == "#" and not in_str:
                cut = i
                break
        out.append(line[:cut])
    return "\n".join(out)


def commands(text):
    """Yield (name_lower, args_string, line_number) for each command invocation."""
    pos = 0
    while True:
        m = CMD.search(text, pos)
        if not m:
            return
        depth, i = 1, m.end()
        while i < len(text) and depth:
            if text[i] == "(":
                depth += 1
            elif text[i] == ")":
                depth -= 1
            i += 1
        yield m.group(1).lower(), text[m.end():i - 1], text.count("\n", 0, m.start()) + 1
        pos = i


def audit_file(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        text = strip_comments(fh.read())
    found = []
    for name, args, line in commands(text):
        tokens = args.split()
        if name in SIMPLE:
            found.append((line, *SIMPLE[name]))
        elif name == "set" and tokens and re.fullmatch(r"CMAKE_(C|CXX)_FLAGS(_[A-Z]+)?", tokens[0]):
            found.append((line, "C010", f"setting {tokens[0]} in CMakeLists affects every target; use target_compile_options (presets/toolchains may set it)"))
        elif name == "file" and tokens and tokens[0] in ("GLOB", "GLOB_RECURSE") and "CONFIGURE_DEPENDS" not in tokens:
            found.append((line, "C011", "file(GLOB) without CONFIGURE_DEPENDS misses new files until reconfigure; list sources explicitly"))
        elif name == "target_link_libraries" and len(tokens) > 1 and not (KEYWORDS & set(tokens[1:])):
            found.append((line, "C012", f"target_link_libraries({tokens[0]} ...) without PUBLIC/PRIVATE/INTERFACE"))
        elif name == "cmake_minimum_required":
            m = re.search(r"VERSION\s+(\d+)\.(\d+)", args)
            if m:
                ver = (int(m.group(1)), int(m.group(2)))
                if ver < (3, 5):
                    found.append((line, "C020", "minimum below 3.5 fails to configure on CMake 4.x"))
                elif ver < (3, 16):
                    found.append((line, "C021", f"minimum {ver[0]}.{ver[1]} enables old policies; raise it (e.g. 3.25...3.31)"))
        if re.search(r"\$\{\w+_(LIBRARIES|INCLUDE_DIRS?)\}", args):
            found.append((line, "C030", "uses Find-module result variables; link the imported target (Foo::Foo) instead"))
        if "${CMAKE_SOURCE_DIR}" in args or "${CMAKE_BINARY_DIR}" in args:
            found.append((line, "C031", "CMAKE_SOURCE_DIR/BINARY_DIR break when this project is a subproject; use PROJECT_SOURCE_DIR or CMAKE_CURRENT_SOURCE_DIR"))
    return found


def cmake_files(root):
    if os.path.isfile(root):
        yield root
        return
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(SKIP_PREFIXES)]
        for f in filenames:
            if f == "CMakeLists.txt" or f.endswith(".cmake"):
                yield os.path.join(dirpath, f)


def main(argv):
    roots = argv[1:] or ["."]
    total = files = 0
    for root in roots:
        if not os.path.exists(root):
            print(f"no such path: {root}", file=sys.stderr)
            return 2
        for path in cmake_files(root):
            files += 1
            for line, code, msg in audit_file(path):
                print(f"{path}:{line}: {code} {msg}")
                total += 1
    print(f"{total} finding(s) in {files} CMake file(s)", file=sys.stderr)
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
