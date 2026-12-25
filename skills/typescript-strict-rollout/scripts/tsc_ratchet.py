#!/usr/bin/env python3
"""Baseline-and-ratchet for TypeScript strictness, with per-directory locks and a burn-down.

Runs the TypeScript compiler with a strict tsconfig (or reads saved output), counts errors
per (file, TS code), and compares to a committed baseline. CI fails only when a file gains
errors of a code, when a new file has errors, or when a "locked" (already clean) directory
gets any error. Line numbers are ignored, so unrelated edits do not churn the baseline.

Subcommands:
  snapshot  write a fresh baseline from the current errors (use when adding a flag)
  check     CI gate; exit 1 on regressions
  ratchet   lower the baseline to current counts and lock directories that reached zero;
            never raises a count
  report    append totals to a history CSV; print burn-down, per-code and per-directory tables;
            optional --svg chart

Compiler input (pick one):
  --tsc "npx tsc -p tsconfig.strict.json --noEmit --pretty false"   (default command shown)
  --from-file tsc-output.txt                                         (saved output)

Examples:
  tsc_ratchet.py snapshot --baseline strict-baseline.json
  tsc_ratchet.py check --baseline strict-baseline.json
  tsc_ratchet.py ratchet --baseline strict-baseline.json --lock-depth 2
  tsc_ratchet.py report --baseline strict-baseline.json --history strict-burndown.csv --svg burndown.svg

Exit codes: 0 ok, 1 regression (check) or refused change, 2 usage/compiler error.
"""
import argparse
import csv
import json
import os
import re
import shlex
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import date

DEFAULT_TSC = "npx tsc -p tsconfig.strict.json --noEmit --pretty false"
ERR = re.compile(r"^(?P<file>.+?)\((?P<line>\d+),(?P<col>\d+)\): error (?P<code>TS\d+): (?P<msg>.*)$")


def run_tsc(a):
    if a.from_file:
        with open(a.from_file, errors="replace") as fh:
            return fh.read()
    cmd = shlex.split(a.tsc)
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, cwd=a.cwd)
    except FileNotFoundError as exc:
        print("error: cannot run %r: %s" % (a.tsc, exc), file=sys.stderr)
        sys.exit(2)
    out = p.stdout + p.stderr
    if p.returncode not in (0, 1, 2) or (p.returncode != 0 and not ERR.search(out.replace("\r", "")) and "error TS" not in out):
        print(out[-2000:], file=sys.stderr)
        print("error: compiler failed without parseable diagnostics (exit %d)" % p.returncode, file=sys.stderr)
        sys.exit(2)
    return out


def parse(text):
    errors = []
    for line in text.replace("\r", "").splitlines():
        m = ERR.match(line)
        if m:
            f = os.path.normpath(m.group("file")).replace(os.sep, "/")
            errors.append({"file": f, "line": int(m.group("line")), "code": m.group("code"), "msg": m.group("msg")})
    return errors


def count(errors):
    c = Counter()
    for e in errors:
        c["%s|%s" % (e["file"], e["code"])] += 1
    return c


def dir_of(path, depth):
    parts = path.split("/")[:-1]
    return "/".join(parts[:depth]) if parts else "."


def load(path):
    if not os.path.exists(path):
        print("error: baseline %s not found (run snapshot first)" % path, file=sys.stderr)
        sys.exit(2)
    with open(path) as fh:
        return json.load(fh)


def save(path, counts, locked, meta):
    data = {"generated": date.today().isoformat(), "total": sum(counts.values()), "meta": meta,
            "locked_dirs": sorted(set(locked)), "counts": dict(sorted(counts.items()))}
    with open(path, "w") as fh:
        json.dump(data, fh, indent=1)
        fh.write("\n")


def in_locked(path, locked):
    return any(path == d or path.startswith(d.rstrip("/") + "/") for d in locked)


def cmd_snapshot(a):
    errs = parse(run_tsc(a))
    prev_locked = []
    if os.path.exists(a.baseline):
        prev = load(a.baseline)
        prev_locked = prev.get("locked_dirs", [])
        bad = [d for d in prev_locked if any(in_locked(e["file"], [d]) for e in errs)]
        if bad and not a.force:
            print("refusing: locked directories now have errors: %s (fix them, or pass --force with a reason)" % ", ".join(bad),
                  file=sys.stderr)
            return 1
        prev_locked = [d for d in prev_locked if d not in bad]
    save(a.baseline, count(errs), prev_locked, {"command": a.from_file or a.tsc, "reason": a.reason or ""})
    print("baseline written: %d errors in %d files" % (len(errs), len({e['file'] for e in errs})))
    return 0


def cmd_check(a):
    base = load(a.baseline)
    errs = parse(run_tsc(a))
    cur = count(errs)
    bc = Counter(base["counts"])
    locked = base.get("locked_dirs", [])
    regress = {k: (bc.get(k, 0), v) for k, v in cur.items() if v > bc.get(k, 0)}
    locked_hits = [e for e in errs if in_locked(e["file"], locked)]
    improved = sum(max(0, bc[k] - cur.get(k, 0)) for k in bc)
    print("strict errors: %d now, %d in baseline, %d fixed, locked dirs: %d" % (sum(cur.values()), base["total"], improved, len(locked)))
    if regress:
        print("\nRegressions (file | code: baseline -> now):")
        for k, (b, n) in sorted(regress.items()):
            f, code = k.split("|")
            print("  %s %s: %d -> %d" % (f, code, b, n))
            for e in [e for e in errs if e["file"] == f and e["code"] == code][: a.show]:
                print("    %s:%d %s" % (e["file"], e["line"], e["msg"][:160]))
    if locked_hits:
        print("\nErrors in locked (strict-clean) directories:")
        for e in locked_hits[: a.show * 5]:
            print("  %s:%d %s %s" % (e["file"], e["line"], e["code"], e["msg"][:160]))
    if improved and not regress and not locked_hits:
        print("\nGood: %d fewer errors than baseline. Run `ratchet` in this PR to lock the gain." % improved)
    return 1 if regress or locked_hits else 0


def cmd_ratchet(a):
    base = load(a.baseline)
    errs = parse(run_tsc(a))
    cur = count(errs)
    bc = Counter(base["counts"])
    raised = {k: v for k, v in cur.items() if v > bc.get(k, 0)}
    if raised:
        print("refusing to ratchet: %d (file, code) counts are above baseline; run check" % len(raised), file=sys.stderr)
        return 1
    new_counts = Counter({k: min(v, bc[k]) for k, v in cur.items()})
    dirs_before = defaultdict(int)
    for k, v in bc.items():
        dirs_before[dir_of(k.split("|")[0], a.lock_depth)] += v
    dirs_now = defaultdict(int)
    for e in errs:
        dirs_now[dir_of(e["file"], a.lock_depth)] += 1
    locked = set(base.get("locked_dirs", []))
    newly = sorted(d for d, n in dirs_before.items() if n > 0 and dirs_now.get(d, 0) == 0 and d != ".")
    locked |= set(newly)
    save(a.baseline, new_counts, locked, base.get("meta", {}))
    print("baseline lowered: %d -> %d errors" % (base["total"], sum(new_counts.values())))
    if newly:
        print("newly locked directories: %s" % ", ".join(newly))
    return 0


def svg_chart(rows, path):
    w, h, pad = 640, 240, 40
    totals = [int(r["total"]) for r in rows]
    peak = max(totals) or 1
    n = max(1, len(rows) - 1)
    pts = " ".join("%.1f,%.1f" % (pad + i * (w - 2 * pad) / n, h - pad - t * (h - 2 * pad) / peak) for i, t in enumerate(totals))
    labels = "".join('<text x="%.1f" y="%d" font-size="10" text-anchor="middle">%s</text>' %
                     (pad + i * (w - 2 * pad) / n, h - pad + 14, r["date"][5:]) for i, r in enumerate(rows)
                     if len(rows) < 15 or i % max(1, len(rows) // 10) == 0)
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" font-family="sans-serif">'
           '<rect width="100%%" height="100%%" fill="white"/>'
           '<text x="%d" y="20" font-size="13">Strict-mode errors (peak %d, now %d)</text>'
           '<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="#999"/><line x1="%d" y1="%d" x2="%d" y2="%d" stroke="#999"/>'
           '<polyline fill="none" stroke="#2563eb" stroke-width="2" points="%s"/>%s</svg>') % (
        w, h, pad, peak, totals[-1], pad, h - pad, w - pad, h - pad, pad, pad, pad, h - pad, pts, labels)
    with open(path, "w") as fh:
        fh.write(svg)


def cmd_report(a):
    errs = parse(run_tsc(a))
    total = len(errs)
    by_code = Counter(e["code"] for e in errs)
    by_dir = Counter(dir_of(e["file"], a.lock_depth) for e in errs)
    rows = []
    if os.path.exists(a.history):
        with open(a.history) as fh:
            rows = list(csv.DictReader(fh))
    today = {"date": date.today().isoformat(), "total": str(total), "files": str(len({e['file'] for e in errs})),
             "top_codes": ";".join("%s=%d" % kv for kv in by_code.most_common(5))}
    rows = [r for r in rows if r["date"] != today["date"]] + [today]
    with open(a.history, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["date", "total", "files", "top_codes"])
        w.writeheader()
        w.writerows(rows)
    peak = max(int(r["total"]) for r in rows) or 1
    print("Burn-down (%s):" % a.history)
    for r in rows:
        print("  %s %-40s %s" % (r["date"], "#" * (int(r["total"]) * 40 // peak), r["total"]))
    print("\n| TS code | Errors |\n|---|---|")
    for code, n in by_code.most_common(a.top):
        print("| %s | %d |" % (code, n))
    locked = load(a.baseline).get("locked_dirs", []) if a.baseline and os.path.exists(a.baseline) else []
    print("\n| Directory | Errors | Locked |\n|---|---|---|")
    for d, n in by_dir.most_common(a.top):
        print("| %s | %d | |" % (d, n))
    for d in locked:
        print("| %s | 0 | yes |" % d)
    if a.svg:
        svg_chart(rows, a.svg)
        print("\nwrote %s" % a.svg)
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("snapshot", "check", "ratchet", "report"):
        p = sub.add_parser(name)
        p.add_argument("--tsc", default=DEFAULT_TSC, help="compiler command (default: %(default)s)")
        p.add_argument("--from-file", help="read compiler output from this file instead of running it")
        p.add_argument("--cwd", default=".")
        p.add_argument("--baseline", required=(name != "report"))
        p.add_argument("--lock-depth", type=int, default=2, help="directory depth used for locks and rollups")
        if name == "snapshot":
            p.add_argument("--force", action="store_true")
            p.add_argument("--reason", help="why the baseline is being reset (stored in the file)")
        if name == "check":
            p.add_argument("--show", type=int, default=5, help="errors to print per regression")
        if name == "report":
            p.add_argument("--history", required=True)
            p.add_argument("--svg")
            p.add_argument("--top", type=int, default=15)
    a = ap.parse_args()
    return {"snapshot": cmd_snapshot, "check": cmd_check, "ratchet": cmd_ratchet, "report": cmd_report}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
