#!/usr/bin/env python3
"""mine_decisions.py - find architecture decisions already embodied in git history.

Stdlib only. Read-only. Run inside a git work tree.

Signals (each row is a CANDIDATE, to be confirmed by reading the commit/PR):
  dependency   a dependency added to or removed from a manifest (net, not bumps);
               a removal and an addition in the same commit is reported as a
               possible replacement ("X -> Y?")
  tooling      first appearance of files that mark a technology choice
               (Dockerfile, Terraform, Kubernetes, CI systems, monorepo tools,
               TypeScript, ORMs/migrations, API schemas, linters)
  message      commit subjects with decision language (migrate, switch to,
               replace, adopt, deprecate, drop support, move to, rewrite)
  restructure  commits that rename or move many files at once

Usage:
  mine_decisions.py [--since 2018-01-01] [--csv candidates.csv] [--min-moves 25]
Exit codes: 0 ok, 2 not a git repo.
"""
import argparse
import csv
import json
import re
import subprocess
import sys
from collections import defaultdict

MANIFESTS = [":(glob)**/" + m for m in (
    "package.json", "requirements*.txt", "requirements/*.txt", "pyproject.toml", "Pipfile", "go.mod",
    "Gemfile", "Cargo.toml", "pom.xml", "build.gradle", "build.gradle.kts", "composer.json", "*.csproj")]
DEP_LINE = [
    ("package.json", re.compile(r'^[+-]\s+"((?:@[\w.\-]+/)?[\w.\-]+)":\s*"[\^~><=*\d\w.:/\-|\s]+",?\s*$')),
    ("composer.json", re.compile(r'^[+-]\s+"([\w.\-]+/[\w.\-]+)":\s*"[^"]+",?\s*$')),
    ("requirements", re.compile(r"^[+-]([A-Za-z0-9][\w.\-]*)(?:\[[^\]]*\])?\s*(?:[=<>!~]=?|$)")),
    ("pyproject.toml", re.compile(r'^[+-]\s*"([A-Za-z0-9][\w.\-]*)(?:\[[^\]]*\])?\s*[<>=!~;"]')),
    ("pyproject.toml", re.compile(r"^[+-]([A-Za-z0-9][\w.\-]*)\s*=\s*[\"{]")),
    ("go.mod", re.compile(r"^[+-]\s*(?:require\s+)?([\w.\-]+\.[\w]+/[\w.\-/]+)\s+v[\d.]+")),
    ("Gemfile", re.compile(r"^[+-]\s*gem\s+['\"]([\w\-]+)['\"]")),
    ("Cargo.toml", re.compile(r"^[+-]([A-Za-z0-9_\-]+)\s*=\s*[\"{]")),
    ("pom.xml", re.compile(r"^[+-]\s*<artifactId>([\w.\-]+)</artifactId>")),
    ("build.gradle", re.compile(r"^[+-]\s*(?:implementation|api|compileOnly|runtimeOnly|testImplementation)\s*\(?\s*['\"]([\w.\-]+:[\w.\-]+)")),
    ("csproj", re.compile(r'^[+-]\s*<PackageReference\s+Include="([\w.\-]+)"')),
]
NOT_DEPS = {"name", "version", "description", "main", "module", "types", "license", "private", "type",
            "author", "homepage", "python", "go", "edition", "authors", "readme", "requires-python", "scripts",
            "packageManager", "workspaces", "engines", "files", "bin", "exports", "repository", "keywords"}
TOOLING = [
    ("containers", r"(^|/)Dockerfile[^/]*$|(^|/)docker-compose[^/]*\.ya?ml$|(^|/)compose\.ya?ml$"),
    ("kubernetes", r"(^|/)(Chart\.yaml|kustomization\.ya?ml)$|(^|/)k8s/"),
    ("terraform", r"\.tf$"),
    ("pulumi/cdk", r"(^|/)(Pulumi\.yaml|cdk\.json)$"),
    ("serverless", r"(^|/)(serverless\.ya?ml|template\.ya?ml|samconfig\.toml)$"),
    ("ci:github-actions", r"^\.github/workflows/"),
    ("ci:gitlab", r"^\.gitlab-ci\.yml$"),
    ("ci:circleci", r"^\.circleci/"),
    ("ci:jenkins", r"(^|/)Jenkinsfile$"),
    ("monorepo", r"(^|/)(nx\.json|turbo\.json|lerna\.json|pnpm-workspace\.yaml|go\.work|WORKSPACE|MODULE\.bazel)$"),
    ("typescript", r"(^|/)tsconfig[^/]*\.json$"),
    ("db-migrations", r"(^|/)(migrations|migrate|alembic|db/migrate|prisma)/"),
    ("api-schema", r"\.(proto|graphql|gql)$|(^|/)(openapi|swagger)[^/]*\.(ya?ml|json)$"),
    ("lint/format", r"(^|/)(\.eslintrc[^/]*|eslint\.config\.[cm]?[jt]s|biome\.jsonc?|\.prettierrc[^/]*|ruff\.toml|\.rubocop\.yml|\.golangci\.ya?ml)$"),
    ("feature-flags", r"(^|/)(flags|feature[-_]?flags)[^/]*\.(ya?ml|json)$"),
    ("observability", r"(^|/)(otel|opentelemetry|prometheus|grafana|datadog)[^/]*\.(ya?ml|json)$"),
]
MSG = re.compile(r"\b(migrat(e|ed|ion)|switch(ed)? (to|from)|replac(e|ed|ing)|adopt(ed)?|introduc(e|ed)|deprecat(e|ed)|"
                 r"drop(ped)? support|move[ds]? (to|from)|rewr(ite|ote)|port(ed)? to|upgrade[ds]? to \S+ ?v?\d+|"
                 r"remove[ds]? \w+ in favou?r|in favou?r of|consolidat(e|ed))\b", re.I)


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--since", default=None, help="only commits after this date (YYYY-MM-DD)")
    p.add_argument("--csv", default="adr-candidates.csv")
    p.add_argument("--min-moves", type=int, default=25, help="renames in one commit to count as restructure")
    p.add_argument("--top", type=int, default=40, help="rows per section in the Markdown output")
    return p.parse_args()


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def manifest_kind(path):
    base = path.rsplit("/", 1)[-1]
    if base.startswith("requirements") and base.endswith(".txt"):
        return "requirements"
    if base.endswith(".csproj"):
        return "csproj"
    if base.startswith("build.gradle"):
        return "build.gradle"
    return base


def main():
    a = parse_args()
    try:
        git("rev-parse", "--git-dir")
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("error: not a git repository", file=sys.stderr)
        return 2
    since = [f"--since={a.since}"] if a.since else []
    rows = []

    # dependencies: walk manifest diffs oldest -> newest
    log = git("log", "--reverse", "--no-merges", *since, "-p", "--unified=0",
              "--format=@@COMMIT %H|%ad|%an|%s", "--date=short", "--", *MANIFESTS)
    commit, path = None, None
    adds, rems = defaultdict(set), defaultdict(set)
    meta = {}
    for line in log.splitlines():
        if line.startswith("@@COMMIT "):
            sha, date, author, subj = line[9:].split("|", 3)
            commit = sha
            meta[sha] = (date, author, subj)
            continue
        if line.startswith("+++ b/"):
            path = line[6:]
            continue
        if line.startswith(("+++", "---", "@@")) or not commit or not path:
            continue
        kind = manifest_kind(path)
        for k, rx in DEP_LINE:
            if k != kind:
                continue
            m = rx.match(line)
            if m and m.group(1) not in NOT_DEPS:
                (adds if line[0] == "+" else rems)[(commit, path)].add(m.group(1))
    for (sha, path) in sorted(set(adds) | set(rems), key=lambda k: meta[k[0]][0]):
        added = adds[(sha, path)] - rems[(sha, path)]
        removed = rems[(sha, path)] - adds[(sha, path)]
        date, author, subj = meta[sha]
        if added and removed:
            summary = f"possible replacement: {', '.join(sorted(removed))} -> {', '.join(sorted(added))}"
        elif added:
            summary = f"added: {', '.join(sorted(added))}"
        elif removed:
            summary = f"removed: {', '.join(sorted(removed))}"
        else:
            continue  # version bumps only
        rows.append({"date": date, "sha": sha[:12], "kind": "dependency", "topic": ", ".join(sorted(added | removed))[:80],
                     "summary": summary, "evidence": f"{path} @ {sha[:12]}", "subject": subj})

    # tooling: first appearance of marker files
    created = git("log", "--reverse", "--no-merges", *since, "--diff-filter=A", "--name-only",
                  "--format=@@COMMIT %H|%ad|%an|%s", "--date=short")
    seen_tool = {}
    commit = None
    for line in created.splitlines():
        if line.startswith("@@COMMIT "):
            commit = line[9:].split("|", 3)
            continue
        if not line.strip() or not commit:
            continue
        for tool, rx in TOOLING:
            if tool not in seen_tool and re.search(rx, line):
                seen_tool[tool] = True
                rows.append({"date": commit[1], "sha": commit[0][:12], "kind": "tooling", "topic": tool,
                             "summary": f"first {tool} file: {line}", "evidence": f"{line} @ {commit[0][:12]}",
                             "subject": commit[3]})

    # messages and restructures
    stat = git("log", "--no-merges", *since, "-M", "--name-status", "--format=@@COMMIT %H|%ad|%an|%s", "--date=short")
    commit, moves = None, 0

    def flush():
        if commit and moves >= a.min_moves:
            rows.append({"date": commit[1], "sha": commit[0][:12], "kind": "restructure", "topic": "layout",
                         "summary": f"{moves} files renamed/moved", "evidence": f"git show --stat {commit[0][:12]}",
                         "subject": commit[3]})

    for line in stat.splitlines():
        if line.startswith("@@COMMIT "):
            flush()
            commit, moves = line[9:].split("|", 3), 0
            if MSG.search(commit[3]):
                rows.append({"date": commit[1], "sha": commit[0][:12], "kind": "message",
                             "topic": MSG.search(commit[3]).group(0).lower(), "summary": commit[3][:120],
                             "evidence": f"git show {commit[0][:12]}", "subject": commit[3]})
        elif line.startswith("R"):
            moves += 1
    flush()

    rows.sort(key=lambda r: r["date"])
    with open(a.csv, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["date", "sha", "kind", "topic", "summary", "evidence", "subject"])
        w.writeheader()
        w.writerows(rows)
    origin = git("config", "--get", "remote.origin.url").strip() if subprocess.run(
        ["git", "config", "--get", "remote.origin.url"], capture_output=True).returncode == 0 else ""
    print(f"# Decision candidates ({len(rows)} rows -> {a.csv})\n")
    if origin:
        print(f"Remote: {origin}. Find the PR for a commit: `gh api repos/<owner>/<repo>/commits/<sha>/pulls --jq '.[].html_url'`\n")
    for kind in ("tooling", "dependency", "restructure", "message"):
        sel = [r for r in rows if r["kind"] == kind]
        print(f"## {kind} ({len(sel)})\n")
        for r in sel[: a.top]:
            print(f"- {r['date']} `{r['sha']}` {r['summary']} ({r['subject'][:70]})")
        if len(sel) > a.top:
            print(f"- ... {len(sel) - a.top} more in the CSV")
        print()
    print(json.dumps({k: sum(1 for r in rows if r["kind"] == k) for k in ("tooling", "dependency", "restructure", "message")}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
