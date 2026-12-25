#!/usr/bin/env python3
"""Print a first-hour map of a repository: languages, manifests, entry points,
test locations, CI and agent instructions. Standard library only, read-only.

Usage: python3 scripts/repo_map.py [repo_dir] [--depth N]
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

SKIP_DIRS = {
    ".git", "node_modules", "vendor", "dist", "build", "out", "target", ".venv", "venv",
    "__pycache__", ".next", ".nuxt", ".turbo", ".cache", "coverage", ".idea", ".vscode",
    "Pods", ".gradle", ".terraform", "bin", "obj", ".mypy_cache", ".pytest_cache",
}

EXT_LANG = {
    ".py": "Python", ".ts": "TypeScript", ".tsx": "TypeScript", ".js": "JavaScript",
    ".jsx": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript", ".go": "Go",
    ".rs": "Rust", ".java": "Java", ".kt": "Kotlin", ".swift": "Swift", ".rb": "Ruby",
    ".php": "PHP", ".cs": "C#", ".c": "C", ".h": "C/C++ header", ".cpp": "C++",
    ".cc": "C++", ".scala": "Scala", ".ex": "Elixir", ".exs": "Elixir", ".dart": "Dart",
    ".vue": "Vue", ".svelte": "Svelte", ".sql": "SQL", ".tf": "Terraform", ".sh": "Shell",
    ".lua": "Lua", ".zig": "Zig",
}

MANIFESTS = {
    "package.json": "Node package", "pnpm-workspace.yaml": "pnpm workspace",
    "turbo.json": "Turborepo", "nx.json": "Nx", "pyproject.toml": "Python project",
    "setup.py": "Python (legacy setup.py)", "requirements.txt": "Python requirements",
    "go.mod": "Go module", "go.work": "Go workspace", "Cargo.toml": "Rust crate/workspace",
    "pom.xml": "Maven", "build.gradle": "Gradle", "build.gradle.kts": "Gradle (Kotlin)",
    "Gemfile": "Ruby/Bundler", "composer.json": "PHP/Composer", "mix.exs": "Elixir/Mix",
    "Package.swift": "SwiftPM", "pubspec.yaml": "Dart/Flutter", "Makefile": "Make targets",
    "Taskfile.yml": "Task runner", "justfile": "just recipes", "Dockerfile": "Container build",
    "docker-compose.yml": "Compose stack", "compose.yaml": "Compose stack",
}

AGENT_DOCS = ["AGENTS.md", "AGENTS.override.md", "README.md", "CONTRIBUTING.md",
              "ARCHITECTURE.md", "docs/architecture.md", ".github/CODEOWNERS", "CODEOWNERS"]

ENTRY_NAMES = {
    "main.py", "__main__.py", "app.py", "manage.py", "wsgi.py", "asgi.py", "main.go",
    "main.rs", "lib.rs", "index.ts", "index.js", "server.ts", "server.js", "main.ts",
    "app.ts", "Program.cs", "Application.java", "main.dart", "App.tsx", "page.tsx",
    "layout.tsx", "routes.rb", "urls.py", "cli.py",
}

TEST_HINTS = ("test", "tests", "spec", "__tests__", "e2e", "integration")


def walk(root: Path, max_depth: int):
    for dirpath, dirnames, filenames in os.walk(root):
        rel = Path(dirpath).relative_to(root)
        depth = 0 if str(rel) == "." else len(rel.parts)
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith("."))
        if depth >= max_depth:
            dirnames[:] = []
        yield rel, dirnames, filenames


def git(root: Path, *args: str) -> str:
    try:
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                              text=True, timeout=30, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("repo", nargs="?", default=".")
    ap.add_argument("--depth", type=int, default=6, help="max directory depth to scan")
    args = ap.parse_args()
    root = Path(args.repo).resolve()
    if not root.is_dir():
        print(f"error: {root} is not a directory", file=sys.stderr)
        return 2

    langs: Counter[str] = Counter()
    manifests: list[str] = []
    entries: list[str] = []
    test_dirs: set[str] = set()
    top_sizes: Counter[str] = Counter()
    for rel, dirnames, filenames in walk(root, args.depth):
        top = rel.parts[0] if rel.parts else "(root)"
        for name in dirnames:
            if name.lower() in TEST_HINTS:
                test_dirs.add(str(rel / name))
        for f in filenames:
            p = rel / f
            lang = EXT_LANG.get(Path(f).suffix.lower())
            if lang:
                langs[lang] += 1
                top_sizes[top] += 1
            if f in MANIFESTS and len(manifests) < 40:
                manifests.append(f"{p}  ({MANIFESTS[f]})")
            if f in ENTRY_NAMES and len(entries) < 40:
                entries.append(str(p))

    print(f"# Repo map: {root.name}\n")
    print("## Read first")
    found = [d for d in AGENT_DOCS if (root / d).exists()]
    print("\n".join(f"- {d}" for d in found) or "- (no AGENTS.md / README found)")

    print("\n## Languages (source files)")
    for lang, n in langs.most_common(8):
        print(f"- {lang}: {n}")

    print("\n## Where the code lives (source files per top-level dir)")
    for d, n in top_sizes.most_common(12):
        print(f"- {d}/: {n}")

    print("\n## Manifests and build files")
    print("\n".join(f"- {m}" for m in manifests) or "- none found")

    print("\n## Likely entry points (by filename)")
    print("\n".join(f"- {e}" for e in entries) or "- none matched; check manifest scripts/bin")

    print("\n## Test locations")
    print("\n".join(f"- {t}/" for t in sorted(test_dirs)[:20]) or "- no test dirs by name")

    ci = [p for p in (".github/workflows", ".gitlab-ci.yml", ".circleci", "Jenkinsfile",
                      "azure-pipelines.yml", ".buildkite") if (root / p).exists()]
    print("\n## CI")
    print("\n".join(f"- {c}" for c in ci) or "- none found")

    log = git(root, "log", "--since=6.months", "--name-only", "--format=")
    if log:
        churn = Counter(l for l in log.splitlines() if l.strip())
        print("\n## Most-changed files, last 6 months (where work happens)")
        for f, n in churn.most_common(10):
            print(f"- {n:4d}  {f}")
    else:
        print("\n## Git history: unavailable (not a git repo or git missing)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
