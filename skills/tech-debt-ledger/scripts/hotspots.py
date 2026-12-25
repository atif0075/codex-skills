#!/usr/bin/env python3
"""hotspots.py - rank code hotspots from git history: churn x complexity, with
bug-fix density, author spread and a recent-vs-older trend.

Stdlib only. Run inside a git work tree. Read-only.

Per file (current tip, source files only):
  commits        commits touching the file within --since
  fix_commits    of those, commits whose message matches --fix-pattern
  authors        distinct author emails within --since
  recent_share   share of commits in the most recent third of the window
                 (>0.33 means activity is increasing)
  loc            non-blank lines
  ws_complexity  indentation-based complexity: sum of leading indentation
                 levels over non-blank lines (language agnostic; correlates with
                 nesting; it is a ranking signal, not cyclomatic complexity)
  hotspot        normalized commits x normalized ws_complexity

Also aggregates by directory (--depth) so leadership sees areas, not files.
Exit codes: 0 ok, 2 not a git repo / no data.
"""
import argparse
import csv
import datetime as dt
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict

SOURCE_EXT = {".py", ".js", ".jsx", ".ts", ".tsx", ".go", ".rb", ".java", ".kt", ".cs", ".php",
              ".rs", ".swift", ".scala", ".c", ".cc", ".cpp", ".h", ".hpp", ".m", ".ex", ".exs",
              ".vue", ".svelte", ".sql"}
VENDOR = re.compile(r"(^|/)(vendor|node_modules|third_party|dist|build|generated|__generated__)/|\.min\.|_pb2\.py$|\.pb\.go$")


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--since", default="12 months ago")
    p.add_argument("--fix-pattern", default=r"\b(fix|bug|hotfix|regression|incident|revert)\b")
    p.add_argument("--depth", type=int, default=2, help="directory depth for area roll-up")
    p.add_argument("--top", type=int, default=25)
    p.add_argument("--csv", help="write per-file rows")
    p.add_argument("--tab-width", type=int, default=4)
    return p.parse_args()


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def ws_complexity(path, tab):
    total, loc = 0, 0
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            lines = fh.readlines()
    except OSError:
        return 0, 0
    indents = []
    for ln in lines:
        if not ln.strip():
            continue
        loc += 1
        raw = ln[: len(ln) - len(ln.lstrip())].replace("\t", " " * tab)
        indents.append(len(raw))
    if not indents:
        return 0, 0
    nonzero = [i for i in indents if i]
    unit = min(nonzero) if nonzero else tab
    unit = unit if unit in (2, 3, 4, 8) else tab
    total = sum(i // unit for i in indents)
    return total, loc


def main():
    a = parse_args()
    try:
        root = git("rev-parse", "--show-toplevel").strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("error: run inside a git work tree", file=sys.stderr)
        return 2
    os.chdir(root)
    fix_re = re.compile(a.fix_pattern, re.I)
    log = git("log", f"--since={a.since}", "--no-merges", "--name-only",
              "--format=format:@@%H|%ae|%ct|%s")
    commits, fixes, recent = Counter(), Counter(), Counter()
    authors = defaultdict(set)
    entries, cur = [], None
    for line in log.splitlines():
        if line.startswith("@@"):
            sha, email, ts, subj = line[2:].split("|", 3)
            cur = (email, int(ts), bool(fix_re.search(subj)))
        elif line.strip() and cur:
            entries.append((line.strip(), *cur))
    if not entries:
        print("error: no commits in window", file=sys.stderr)
        return 2
    tmin = min(e[2] for e in entries)
    tmax = max(e[2] for e in entries)
    cut = tmax - (tmax - tmin) / 3.0
    for path, email, ts, is_fix in entries:
        commits[path] += 1
        authors[path].add(email)
        if is_fix:
            fixes[path] += 1
        if ts >= cut:
            recent[path] += 1
    rows = []
    for path, c in commits.items():
        if not os.path.isfile(path) or os.path.splitext(path)[1] not in SOURCE_EXT or VENDOR.search(path):
            continue
        wsc, loc = ws_complexity(path, a.tab_width)
        rows.append({"path": path, "commits": c, "fix_commits": fixes[path], "authors": len(authors[path]),
                     "recent_share": round(recent[path] / c, 2), "loc": loc, "ws_complexity": wsc})
    if not rows:
        print("error: no source files changed in window", file=sys.stderr)
        return 2
    mc = max(r["commits"] for r in rows)
    mx = max(r["ws_complexity"] for r in rows) or 1
    for r in rows:
        r["hotspot"] = round((r["commits"] / mc) * (r["ws_complexity"] / mx), 4)
    rows.sort(key=lambda r: -r["hotspot"])

    areas = defaultdict(lambda: Counter())
    for r in rows:
        area = "/".join(r["path"].split("/")[: a.depth]) if "/" in r["path"] else "(root)"
        areas[area]["files"] += 1
        areas[area]["commits"] += r["commits"]
        areas[area]["fix_commits"] += r["fix_commits"]
        areas[area]["hotspot"] += r["hotspot"]
        areas[area]["loc"] += r["loc"]

    head = git("rev-parse", "--short", "HEAD").strip()
    print(f"# Hotspots at {head} (window: {a.since}, generated {dt.date.today().isoformat()})\n")
    print("| # | file | commits | fix commits | authors | recent share | loc | ws complexity | hotspot |")
    print("|---|---|---|---|---|---|---|---|---|")
    for i, r in enumerate(rows[: a.top], 1):
        print(f"| {i} | `{r['path']}` | {r['commits']} | {r['fix_commits']} | {r['authors']} | "
              f"{r['recent_share']} | {r['loc']} | {r['ws_complexity']} | {r['hotspot']} |")
    print(f"\n## Areas (depth {a.depth})\n")
    print("| area | files | commits | fix commits | fix ratio | loc | hotspot sum |")
    print("|---|---|---|---|---|---|---|")
    for area, c in sorted(areas.items(), key=lambda kv: -kv[1]["hotspot"])[: a.top]:
        ratio = round(c["fix_commits"] / c["commits"], 2) if c["commits"] else 0
        print(f"| `{area}` | {c['files']} | {c['commits']} | {c['fix_commits']} | {ratio} | {c['loc']} | {round(c['hotspot'], 3)} |")
    total_c = sum(r["commits"] for r in rows)
    top_c = sum(r["commits"] for r in rows[: max(1, len(rows) // 20)])
    print(f"\nTop 5% of files by hotspot account for {round(100 * top_c / total_c, 1)}% of file-commits in the window.")
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
