#!/usr/bin/env python3
"""Scan a webpack or Create React App project for code that needs changes before Vite.

Usage: python3 audit_webpack_usage.py <project-dir> [--json]

Prints one line per finding (file:line  rule  hint) and a summary per rule.
Exit code 0 when nothing blocking is found, 1 when blocking findings exist, 2 on bad usage.
Standard library only.
"""
from __future__ import annotations

import json
import os
import re
import sys

SKIP_DIRS = {"node_modules", ".git", "dist", "build", "coverage", ".next", ".turbo", ".cache", "out"}
CODE_EXT = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte"}

# (rule id, regex, blocking?, hint)
RULES = [
    ("process-env", re.compile(r"\bprocess\.env\.(?!NODE_ENV\b)([A-Z0-9_]+)"), True,
     "Vite exposes import.meta.env.VITE_*; rename REACT_APP_* or set envPrefix"),
    ("process-env-node-env", re.compile(r"\bprocess\.env\.NODE_ENV\b"), False,
     "Vite replaces this in builds; prefer import.meta.env.MODE / DEV / PROD in app code"),
    ("require-call", re.compile(r"(?<![\w.])require\(\s*['\"]"), True,
     "Browser code must use ESM import; require() is undefined in Vite dev"),
    ("require-context", re.compile(r"\brequire\.context\s*\("), True,
     "Replace with import.meta.glob('./dir/*.ts', { eager: true })"),
    ("module-hot", re.compile(r"\bmodule\.hot\b"), True,
     "Replace with import.meta.hot (or delete: framework plugins handle HMR)"),
    ("module-exports", re.compile(r"\bmodule\.exports\b|\bexports\.[A-Za-z_]"), True,
     "Convert source files to ESM export syntax"),
    ("webpack-loader-syntax", re.compile(r"['\"][\w@/.-]*-loader!|['\"]!!?[\w@/.-]+!"), True,
     "Inline loader syntax is webpack-only; use Vite query suffixes (?raw, ?url, ?worker)"),
    ("webpack-magic-comment", re.compile(r"/\*\s*webpack(ChunkName|Prefetch|Preload|Mode)"), False,
     "Ignored by Vite; harmless, remove when convenient"),
    ("svg-react-component", re.compile(r"import\s*\{\s*ReactComponent\b[^}]*\}\s*from\s*['\"][^'\"]+\.svg['\"]"), True,
     "Use vite-plugin-svgr and import X from './x.svg?react'"),
    ("public-url", re.compile(r"%PUBLIC_URL%|process\.env\.PUBLIC_URL"), True,
     "Drop %PUBLIC_URL% (use absolute /path) and use import.meta.env.BASE_URL"),
    ("global-object", re.compile(r"(?<![\w.$])global\.(?!This)"), False,
     "Use globalThis; or define: { global: 'globalThis' } for a dependency"),
    ("node-builtin-import", re.compile(r"from\s+['\"](buffer|crypto|path|fs|stream|util|os|events)['\"]"), False,
     "webpack 4/CRA polyfilled Node built-ins; Vite does not. Replace or polyfill explicitly"),
    ("tilde-import", re.compile(r"@import\s+['\"]~"), True,
     "Remove the ~ prefix in Sass/Less imports, or add a resolve.alias for it"),
]

JSX_IN_JS = re.compile(r"<[A-Z][A-Za-z0-9.]*[\s/>]|<>|</")


def iter_files(root: str):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for name in filenames:
            yield os.path.join(dirpath, name)


def scan(root: str):
    findings = []
    for path in iter_files(root):
        ext = os.path.splitext(path)[1]
        rel = os.path.relpath(path, root)
        is_style = ext in {".scss", ".sass", ".less", ".css"}
        is_html = ext == ".html"
        if ext not in CODE_EXT and not is_style and not is_html:
            continue
        if os.path.basename(path).startswith(("webpack.", "craco.", "config-overrides")):
            findings.append((rel, 1, "webpack-config-file", True,
                             "Port its aliases, defines, proxy and loaders into vite.config.ts, then delete"))
            continue
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                lines = fh.readlines()
        except OSError:
            continue
        in_config_like = rel.endswith((".config.js", ".config.cjs", "setupProxy.js")) or "/scripts/" in rel
        for i, line in enumerate(lines, 1):
            for rule, rx, blocking, hint in RULES:
                if is_style and rule != "tilde-import":
                    continue
                if is_html and rule != "public-url":
                    continue
                if rule in {"require-call", "module-exports"} and in_config_like:
                    continue  # Node-side files may stay CommonJS
                if rx.search(line):
                    findings.append((rel, i, rule, blocking, hint))
        if ext == ".js" and any(JSX_IN_JS.search(l) for l in lines if not l.lstrip().startswith("//")):
            findings.append((rel, 1, "jsx-in-js", True,
                             "Rename to .jsx (Vite's React plugin only parses JSX in .jsx/.tsx by default)"))
    return findings


def main(argv: list[str]) -> int:
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 1 or not os.path.isdir(args[0]):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    root = os.path.abspath(args[0])
    findings = scan(root)
    if "--json" in argv:
        print(json.dumps([{"file": f, "line": l, "rule": r, "blocking": b, "hint": h}
                          for f, l, r, b, h in findings], indent=2))
    else:
        for f, l, r, b, h in findings:
            print(f"{f}:{l}  {'BLOCK' if b else 'warn '}  {r}  -> {h}")
        counts: dict[str, int] = {}
        for _, _, r, _, _ in findings:
            counts[r] = counts.get(r, 0) + 1
        print("\nSummary:")
        if not counts:
            print("  no webpack-specific patterns found")
        for r, n in sorted(counts.items(), key=lambda kv: -kv[1]):
            print(f"  {r:24} {n}")
    return 1 if any(b for _, _, _, b, _ in findings) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
