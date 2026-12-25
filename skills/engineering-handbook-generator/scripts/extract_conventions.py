#!/usr/bin/env python3
"""extract_conventions.py - derive the conventions a repo actually follows, with
evidence, as raw material for the handbook's conventions page.

Stdlib only. Read-only. Run at the repository root.

Reports:
  tooling      formatter/linter/type-checker/test configs present (file evidence)
  editorconfig indent style/size from .editorconfig
  commits      share of recent commit subjects following Conventional Commits,
               most common types/scopes, typical subject length
  branches     common remote branch prefixes (feature/, fix/, user/...)
  file names   kebab-case vs snake_case vs camelCase vs PascalCase per extension
  tests        where tests live and how they are named
  layout       top-level directories with file counts

Each finding is a measured share, so the handbook can say "92% of commits in the
last 6 months use Conventional Commits" instead of asserting a rule nobody follows.

Usage: extract_conventions.py [--since "6 months ago"] [--md conventions-facts.md]
Exit codes: 0 ok, 2 not a git repo.
"""
import argparse
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict

TOOLS = {
    "Prettier": [".prettierrc", ".prettierrc.json", ".prettierrc.js", ".prettierrc.cjs", ".prettierrc.yaml", "prettier.config.js", "prettier.config.mjs"],
    "ESLint": [".eslintrc", ".eslintrc.js", ".eslintrc.cjs", ".eslintrc.json", "eslint.config.js", "eslint.config.mjs", "eslint.config.ts"],
    "Biome": ["biome.json", "biome.jsonc"],
    "TypeScript": ["tsconfig.json"],
    "Ruff": ["ruff.toml", ".ruff.toml"],
    "Black/isort/Ruff via pyproject": ["pyproject.toml"],
    "mypy": ["mypy.ini", ".mypy.ini"],
    "pytest": ["pytest.ini", "conftest.py"],
    "Jest": ["jest.config.js", "jest.config.ts", "jest.config.cjs"],
    "Vitest": ["vitest.config.ts", "vitest.config.js", "vitest.config.mts"],
    "golangci-lint": [".golangci.yml", ".golangci.yaml", ".golangci.toml"],
    "RuboCop": [".rubocop.yml"],
    "pre-commit": [".pre-commit-config.yaml"],
    "Husky": [".husky"],
    "lefthook": ["lefthook.yml"],
    "commitlint": ["commitlint.config.js", "commitlint.config.cjs", ".commitlintrc", ".commitlintrc.json"],
    "EditorConfig": [".editorconfig"],
    "Renovate/Dependabot": ["renovate.json", ".github/dependabot.yml"],
    "CODEOWNERS": [".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS"],
    "PR template": [".github/pull_request_template.md", ".github/PULL_REQUEST_TEMPLATE.md"],
}
CC = re.compile(r"^(?P<type>[a-z]+)(\((?P<scope>[^)]+)\))?!?: .+")
STYLES = {
    "kebab-case": re.compile(r"^[a-z0-9]+(-[a-z0-9]+)+$"),
    "snake_case": re.compile(r"^[a-z0-9]+(_[a-z0-9]+)+$"),
    "camelCase": re.compile(r"^[a-z]+[a-z0-9]*([A-Z][a-z0-9]*)+$"),
    "PascalCase": re.compile(r"^([A-Z][a-z0-9]+)+$"),
    "lowercase": re.compile(r"^[a-z0-9]+$"),
}


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--since", default="6 months ago")
    p.add_argument("--md", dest="md_out")
    return p.parse_args()


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def main():
    a = parse_args()
    try:
        root = git("rev-parse", "--show-toplevel").strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("error: not inside a git repository", file=sys.stderr)
        return 2
    os.chdir(root)
    files = [f for f in git("ls-files").splitlines() if f]
    out = [f"# Convention facts ({git('rev-parse', '--short', 'HEAD').strip()})\n", "## Tooling present\n"]
    for tool, cands in TOOLS.items():
        hits = [c for c in cands if os.path.exists(c)]
        if tool.startswith("Black") and hits:
            with open("pyproject.toml", encoding="utf-8") as fh:
                txt = fh.read()
            found = [t for t in ("[tool.black]", "[tool.isort]", "[tool.ruff", "[tool.mypy]", "[tool.pytest") if t in txt]
            if not found:
                continue
            hits = [f"pyproject.toml {', '.join(found)}"]
        if hits:
            out.append(f"- {tool}: `{hits[0]}`")
    if os.path.exists(".editorconfig"):
        with open(".editorconfig", encoding="utf-8") as fh:
            ec = fh.read()
        style = re.findall(r"indent_style\s*=\s*(\w+)", ec)
        size = re.findall(r"indent_size\s*=\s*(\w+)", ec)
        out.append(f"- EditorConfig indent: style {sorted(set(style)) or '?'}, size {sorted(set(size)) or '?'}")

    subjects = [s for s in git("log", f"--since={a.since}", "--no-merges", "--format=%s").splitlines() if s]
    out.append(f"\n## Commit messages (since {a.since}, {len(subjects)} commits)\n")
    if subjects:
        cc = [CC.match(s) for s in subjects]
        ok = [m for m in cc if m]
        out.append(f"- Conventional Commits format: {round(100 * len(ok) / len(subjects))}% of subjects")
        types = Counter(m.group("type") for m in ok)
        scopes = Counter(m.group("scope") for m in ok if m.group("scope"))
        if types:
            out.append("- Types: " + ", ".join(f"{t} {c}" for t, c in types.most_common(8)))
        if scopes:
            out.append("- Scopes: " + ", ".join(f"{t} {c}" for t, c in scopes.most_common(8)))
        lens = sorted(len(s) for s in subjects)
        out.append(f"- Subject length median {lens[len(lens) // 2]}, 90th percentile {lens[min(len(lens) - 1, round(0.9 * (len(lens) - 1)))]}")
        tickets = sum(1 for s in subjects if re.search(r"\b[A-Z][A-Z0-9]+-\d+\b|#\d+", s))
        out.append(f"- Subjects referencing a ticket or PR number: {round(100 * tickets / len(subjects))}%")

    branches = [b.strip() for b in git("branch", "-r", "--format=%(refname:short)").splitlines() if "/" in b]
    prefixes = Counter(b.split("/", 2)[1] for b in branches if b.count("/") >= 2)
    out.append(f"\n## Branch names ({len(branches)} remote branches)\n")
    out.append("- Prefixes: " + (", ".join(f"{p}/ {c}" for p, c in prefixes.most_common(8)) or "none detected"))

    styles = defaultdict(Counter)
    for f in files:
        stem, ext = os.path.splitext(os.path.basename(f))
        stem = stem.split(".")[0]
        if not ext or len(stem) < 3:
            continue
        for name, rx in STYLES.items():
            if rx.match(stem):
                styles[ext][name] += 1
                break
    out.append("\n## File naming by extension\n")
    for ext, c in sorted(styles.items(), key=lambda kv: -sum(kv[1].values()))[:10]:
        tot = sum(c.values())
        out.append(f"- `{ext}` ({tot}): " + ", ".join(f"{n} {round(100 * v / tot)}%" for n, v in c.most_common(3)))

    test_files = [f for f in files if re.search(r"(^|/)(tests?|__tests__|spec)/|(_test|\.test|\.spec|_spec)\.[a-z]+$|(^|/)test_[^/]+\.py$", f)]
    patterns = Counter()
    for f in test_files:
        b = os.path.basename(f)
        if re.search(r"\.test\.[a-z]+$", b):
            patterns["*.test.*"] += 1
        elif re.search(r"\.spec\.[a-z]+$", b):
            patterns["*.spec.*"] += 1
        elif b.startswith("test_"):
            patterns["test_*.py"] += 1
        elif re.search(r"_test\.[a-z]+$", b):
            patterns["*_test.*"] += 1
        else:
            patterns["other in test dir"] += 1
    colocated = sum(1 for f in test_files if not re.search(r"(^|/)(tests?|__tests__|spec)/", f))
    out.append(f"\n## Tests ({len(test_files)} files)\n")
    out.append("- Naming: " + (", ".join(f"{p} {c}" for p, c in patterns.most_common()) or "none found"))
    if test_files:
        out.append(f"- Co-located with source: {round(100 * colocated / len(test_files))}%; in test directories: {100 - round(100 * colocated / len(test_files))}%")

    tops = Counter(f.split("/")[0] for f in files if "/" in f)
    out.append("\n## Top-level layout\n")
    out += [f"- `{d}/` {c} files" for d, c in tops.most_common(15)]
    text = "\n".join(out) + "\n"
    print(text)
    if a.md_out:
        with open(a.md_out, "w", encoding="utf-8") as fh:
            fh.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
