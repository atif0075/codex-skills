#!/usr/bin/env python3
"""Poll a folder and report files only once they have stopped changing.

Standard library only. Works on local disks, network shares and synced folders where
native file events are missing or unreliable.

Each settled file is printed as one JSON line:
  {"path": "...", "size": 1234, "mtime": 1730000000.0}

Usage:
  python3 settle_watch.py INBOX [--pattern '*.pdf'] [--settle 3] [--interval 1]
                          [--recursive] [--exec 'python3 handle.py'] [--once]
                          [--timeout 60]

--exec appends the file path as the last argument and runs without a shell.
--once processes files present at start, waits until they settle, then exits
(exit 1 if any --exec command failed or files never settled before --timeout).
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import shlex
import subprocess
import sys
import time
from pathlib import Path

IGNORE = [
    "*.part", "*.crdownload", "*.download", "*.tmp", "*.temp", "*.swp", "*.swx",
    "~$*", ".~lock.*", ".DS_Store", "Thumbs.db", "desktop.ini", ".*.sb-*", "*.icloud",
]


def scan(root: Path, patterns: list[str], recursive: bool) -> dict[str, tuple[int, float]]:
    found: dict[str, tuple[int, float]] = {}
    walker = os.walk(root) if recursive else [(str(root), [], os.listdir(root))]
    for dirpath, _dirs, files in walker:
        for name in files:
            if any(fnmatch.fnmatch(name, pat) for pat in IGNORE):
                continue
            if patterns and not any(fnmatch.fnmatch(name, pat) for pat in patterns):
                continue
            path = os.path.join(dirpath, name)
            try:
                st = os.stat(path)
            except FileNotFoundError:
                continue  # vanished between listdir and stat (moved or deleted)
            if not os.path.isfile(path):
                continue
            found[path] = (st.st_size, st.st_mtime)
    return found


def run_exec(cmd: str, path: str) -> int:
    argv = shlex.split(cmd) + [path]
    try:
        return subprocess.run(argv, check=False).returncode
    except OSError as exc:
        print(f"exec failed for {path}: {exc}", file=sys.stderr)
        return 127


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder")
    ap.add_argument("--pattern", action="append", default=[], help="glob, repeatable")
    ap.add_argument("--settle", type=float, default=3.0, help="seconds unchanged before ready")
    ap.add_argument("--interval", type=float, default=1.0, help="seconds between scans")
    ap.add_argument("--recursive", action="store_true")
    ap.add_argument("--exec", dest="exec_cmd", help="command to run per settled file")
    ap.add_argument("--once", action="store_true", help="handle files present now, then exit")
    ap.add_argument("--timeout", type=float, default=0, help="stop after N seconds (0 = never)")
    args = ap.parse_args()

    root = Path(args.folder).expanduser()
    if not root.is_dir():
        print(f"not a directory: {root}", file=sys.stderr)
        return 2

    first_seen: dict[str, tuple[tuple[int, float], float]] = {}  # path -> (signature, since)
    emitted: dict[str, tuple[int, float]] = {}
    failures = 0
    start = time.monotonic()
    initial = set(scan(root, args.pattern, args.recursive)) if args.once else set()

    try:
        while True:
            now = time.monotonic()
            current = scan(root, args.pattern, args.recursive)
            if args.once:
                current = {p: s for p, s in current.items() if p in initial}
            for path, sig in current.items():
                prev = first_seen.get(path)
                if prev is None or prev[0] != sig:
                    first_seen[path] = (sig, now)  # new or still changing: restart clock
                    continue
                if emitted.get(path) == sig:
                    continue
                if now - prev[1] >= args.settle:
                    emitted[path] = sig
                    print(json.dumps({"path": path, "size": sig[0], "mtime": sig[1]}), flush=True)
                    if args.exec_cmd:
                        rc = run_exec(args.exec_cmd, path)
                        if rc != 0:
                            failures += 1
                            print(f"exec exit {rc} for {path}", file=sys.stderr)
            for gone in set(first_seen) - set(current):
                first_seen.pop(gone, None)
                emitted.pop(gone, None)
            if args.once and all(p in emitted for p in current):
                return 1 if failures else 0
            if args.timeout and now - start >= args.timeout:
                if args.once:
                    pending = [p for p in current if p not in emitted]
                    print(f"timed out; {len(pending)} file(s) never settled", file=sys.stderr)
                    return 1
                return 1 if failures else 0
            time.sleep(args.interval)
    except KeyboardInterrupt:
        return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
