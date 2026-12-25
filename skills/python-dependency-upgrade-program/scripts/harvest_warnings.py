#!/usr/bin/env python3
"""Harvest deprecation warnings from a pytest run, group them, and turn them into errors.

Subcommands:
  run      run pytest with a tiny recording plugin; every warning becomes one JSON line
  report   group a harvest by category, origin and message; markdown table; --json to save
  diff     compare two report JSON files (wave N vs wave N+1): new, fixed, still present
  filters  emit pytest `filterwarnings` entries: "error" first, then one "ignore" per
           remaining third-party warning, so every NEW deprecation fails the suite

The plugin uses pytest's `pytest_warning_recorded` hook (pytest >= 6). Nothing in the
project is modified; the plugin lives in a temporary directory added to PYTHONPATH.

Examples:
  harvest_warnings.py run --python .venv/bin/python --out wave0.jsonl -- -x -q tests/
  harvest_warnings.py report wave0.jsonl --json wave0.json
  harvest_warnings.py diff wave0.json wave1.json
  harvest_warnings.py filters wave1.json --format pyproject

Exit codes: run returns pytest's exit code; diff returns 1 if new warnings appeared; others 0.
Errors in usage return 2.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import defaultdict

PLUGIN = r'''
import json, os, warnings

_OUT = os.environ["HARVEST_WARNINGS_OUT"]

def pytest_warning_recorded(warning_message, when, nodeid, location):
    cat = warning_message.category
    mod = getattr(cat, "__module__", "builtins")
    rec = {
        "category": cat.__qualname__ if mod == "builtins" else mod + "." + cat.__qualname__,
        "base": [c.__name__ for c in cat.__mro__ if c.__module__ == "builtins" and issubclass(c, Warning)][:1],
        "message": str(warning_message.message),
        "filename": warning_message.filename,
        "lineno": warning_message.lineno,
        "when": when,
        "nodeid": nodeid,
    }
    with open(_OUT, "a") as fh:
        fh.write(json.dumps(rec) + "\n")
'''

DEFAULT_W = ["default::DeprecationWarning", "default::PendingDeprecationWarning", "default::FutureWarning"]


def origin(filename):
    f = filename.replace(os.sep, "/")
    m = re.search(r"/(?:site|dist)-packages/([^/]+)", f)
    if m:
        name = m.group(1)
        name = re.sub(r"\.py$", "", name)
        return "third-party:" + name
    if "/lib/python3" in f or "/Lib/" in f or f.startswith("<frozen"):
        return "stdlib"
    return "project"


def normalize(msg):
    msg = msg.splitlines()[0] if msg else ""
    msg = re.sub(r"0x[0-9a-fA-F]+", "0x?", msg)
    msg = re.sub(r"'[^']{40,}'", "'...'", msg)
    msg = re.sub(r"\b\d{3,}\b", "N", msg)
    return msg[:200]


def cmd_run(a):
    if os.path.exists(a.out) and not a.append:
        os.remove(a.out)
    tmp = tempfile.mkdtemp(prefix="harvest-")
    with open(os.path.join(tmp, "harvest_warnings_plugin.py"), "w") as fh:
        fh.write(PLUGIN)
    env = dict(os.environ)
    env["HARVEST_WARNINGS_OUT"] = os.path.abspath(a.out)
    env["PYTHONPATH"] = tmp + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    if a.sqlalchemy_warn_20:
        env["SQLALCHEMY_WARN_20"] = "1"
    cmd = [a.python, "-m", "pytest", "-p", "harvest_warnings_plugin"]
    for w in DEFAULT_W:
        cmd += ["-W", w]
    cmd += a.pytest_args
    print("running: " + " ".join(cmd), file=sys.stderr)
    if a.dry_run:
        return 0
    open(a.out, "a").close()
    rc = subprocess.call(cmd, env=env)
    n = sum(1 for _ in open(a.out))
    print("recorded %d warnings to %s (pytest exit %d)" % (n, a.out, rc), file=sys.stderr)
    return rc


def aggregate(path):
    groups = defaultdict(lambda: {"count": 0, "locations": set(), "tests": set()})
    with open(path) as fh:
        for line in fh:
            if not line.strip():
                continue
            r = json.loads(line)
            key = (r["category"], origin(r["filename"]), normalize(r["message"]))
            g = groups[key]
            g["count"] += 1
            g["locations"].add("%s:%s" % (r["filename"], r["lineno"]))
            if r.get("nodeid"):
                g["tests"].add(r["nodeid"])
    rows = []
    for (cat, org, msg), g in groups.items():
        locs = sorted(g["locations"])
        rows.append({"category": cat, "origin": org, "message": msg, "count": g["count"],
                     "distinct_locations": len(locs), "example_location": locs[0] if locs else "",
                     "tests": len(g["tests"])})
    rows.sort(key=lambda r: (-r["count"], r["category"]))
    return rows


def key(r):
    return "%s|%s|%s" % (r["category"], r["origin"], r["message"])


def cmd_report(a):
    rows = aggregate(a.harvest)
    total = sum(r["count"] for r in rows)
    print("distinct warnings: %d, occurrences: %d\n" % (len(rows), total))
    by_origin = defaultdict(int)
    for r in rows:
        by_origin[r["origin"]] += 1
    print("| Origin | Distinct warnings |\n|---|---|")
    for o, n in sorted(by_origin.items(), key=lambda kv: -kv[1]):
        print("| %s | %d |" % (o, n))
    print("\n| # | Category | Origin | Count | Locations | Example | Message |\n|---|---|---|---|---|---|---|")
    for i, r in enumerate(rows[: a.top], 1):
        print("| %d | %s | %s | %d | %d | %s | %s |" % (i, r["category"], r["origin"], r["count"], r["distinct_locations"],
                                                    r["example_location"].replace("|", "/"), r["message"].replace("|", "/")))
    if a.json:
        with open(a.json, "w") as fh:
            json.dump(rows, fh, indent=2)
        print("\nwrote %s" % a.json)
    return 0


def cmd_diff(a):
    old = {key(r): r for r in json.load(open(a.before))}
    new = {key(r): r for r in json.load(open(a.after))}
    added = sorted(set(new) - set(old))
    fixed = sorted(set(old) - set(new))
    kept = sorted(set(old) & set(new))
    print("| | Distinct warnings |\n|---|---|")
    print("| before | %d |\n| after | %d |\n| fixed | %d |\n| new | %d |\n| still present | %d |" %
          (len(old), len(new), len(fixed), len(added), len(kept)))
    for title, keys, src in (("New", added, new), ("Fixed", fixed, old)):
        if keys:
            print("\n%s:" % title)
            for k in keys:
                r = src[k]
                print("- [%s] %s: %s (%s)" % (r["origin"], r["category"], r["message"], r["example_location"]))
    return 1 if added else 0


def cmd_filters(a):
    rows = json.load(open(a.report))
    lines = ["error"]
    project_left = [r for r in rows if r["origin"] == "project"]
    for r in rows:
        if r["origin"] == "project" and not a.include_project:
            continue
        # pytest splits filter specs on ":", so match on the message prefix before any colon
        prefix = r["message"].split(":")[0][:80]
        msg = re.escape(prefix).replace("'", ".")  # keep TOML/INI quoting simple
        lines.append("ignore:%s:%s" % (msg, r["category"]))
    if a.format == "pyproject":
        print("[tool.pytest.ini_options]\nfilterwarnings = [")
        for l in lines:
            print("    '%s'," % l)
        print("]")
    else:
        print("[pytest]\nfilterwarnings =")
        for l in lines:
            print("    " + l)
    if project_left and not a.include_project:
        print("\n# %d warnings originate in project code and are NOT ignored: fix them before enabling 'error'."
              % len(project_left), file=sys.stderr)
    print("# Each ignore line is debt: link it to an upstream issue or the wave that removes it.", file=sys.stderr)
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run pytest and record warnings")
    r.add_argument("--python", default=sys.executable, help="interpreter of the project's environment")
    r.add_argument("--out", required=True)
    r.add_argument("--append", action="store_true")
    r.add_argument("--sqlalchemy-warn-20", action="store_true", help="set SQLALCHEMY_WARN_20=1 (SQLAlchemy 1.4)")
    r.add_argument("--dry-run", action="store_true", help="print the command only")
    r.add_argument("pytest_args", nargs=argparse.REMAINDER, help="arguments after -- go to pytest")
    p = sub.add_parser("report")
    p.add_argument("harvest")
    p.add_argument("--json")
    p.add_argument("--top", type=int, default=40)
    d = sub.add_parser("diff")
    d.add_argument("before")
    d.add_argument("after")
    f = sub.add_parser("filters")
    f.add_argument("report")
    f.add_argument("--format", choices=["pyproject", "ini"], default="pyproject")
    f.add_argument("--include-project", action="store_true", help="also ignore project-origin warnings (not recommended)")
    a = ap.parse_args()
    if a.cmd == "run" and a.pytest_args and a.pytest_args[0] == "--":
        a.pytest_args = a.pytest_args[1:]
    return {"run": cmd_run, "report": cmd_report, "diff": cmd_diff, "filters": cmd_filters}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
