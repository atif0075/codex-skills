#!/usr/bin/env python3
"""Shrink a text file line by line while a command keeps reproducing a failure.

Implements Zeller's ddmin over lines. A candidate is "interesting" when the
command's exit code and/or output still match the original failure. The input
file is never modified; the result is written to --out.

Usage:
  python3 ddmin_lines.py input.py --cmd "python3 {file}" --expect-output "KeyError"
  python3 ddmin_lines.py query.sql --cmd "psql -f {file} db" --expect-code 3

{file} is replaced by the path of a candidate copy that keeps the original
basename (in a temporary directory), so extension-sensitive tools still work.
Standard library only; Python 3.10+.
"""
from __future__ import annotations

import argparse
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path


def make_test(cmd: str, workdir: Path, name: str, expect_code: int | None,
              expect_output: str | None, timeout: float, cwd: str | None):
    calls = {"n": 0}
    cache: dict[tuple[str, ...], bool] = {}
    target = workdir / name

    def interesting(lines: list[str]) -> bool:
        key = tuple(lines)
        if key in cache:
            return cache[key]
        calls["n"] += 1
        target.write_text("".join(lines))
        argv = shlex.split(cmd.replace("{file}", shlex.quote(str(target))))
        try:
            proc = subprocess.run(argv, capture_output=True, text=True,
                                  timeout=timeout, cwd=cwd)
        except subprocess.TimeoutExpired:
            cache[key] = False  # hangs are a different bug; do not drift into them
            return False
        ok = True
        if expect_code is not None:
            ok = ok and proc.returncode == expect_code
        else:
            ok = ok and proc.returncode != 0
        if expect_output is not None:
            ok = ok and expect_output in (proc.stdout + proc.stderr)
        cache[key] = ok
        return ok

    return interesting, calls


def ddmin(lines: list[str], test) -> list[str]:
    n = 2
    while len(lines) >= 2:
        size = len(lines) // n
        chunks = [lines[i:i + size] for i in range(0, len(lines), size)] if size else [[l] for l in lines]
        reduced = False
        for i, chunk in enumerate(chunks):
            if test(chunk):  # a single chunk reproduces on its own
                lines, n, reduced = chunk, 2, True
                break
        if not reduced:
            for i in range(len(chunks)):
                complement = [l for j, c in enumerate(chunks) if j != i for l in c]
                if test(complement):  # removing chunk i keeps the failure
                    lines, n, reduced = complement, max(n - 1, 2), True
                    break
        if not reduced:
            if n >= len(lines):
                break
            n = min(len(lines), n * 2)
    return lines


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", type=Path)
    ap.add_argument("--cmd", required=True, help='command with {file}, e.g. "python3 {file}"')
    ap.add_argument("--expect-code", type=int, default=None,
                    help="exact exit code that means 'still fails' (default: any non-zero)")
    ap.add_argument("--expect-output", default=None,
                    help="substring that must appear in stdout+stderr")
    ap.add_argument("--timeout", type=float, default=30.0, help="seconds per run")
    ap.add_argument("--cwd", default=None, help="directory to run the command in")
    ap.add_argument("--out", type=Path, default=None, help="output path (default: <stem>.min<suffix>)")
    args = ap.parse_args()

    if "{file}" not in args.cmd:
        print("error: --cmd must contain {file}", file=sys.stderr)
        return 2
    original = args.input.read_text().splitlines(keepends=True)
    out = args.out or args.input.with_name(f"{args.input.stem}.min{args.input.suffix}")

    with tempfile.TemporaryDirectory() as tmp:
        test, calls = make_test(args.cmd, Path(tmp), args.input.name, args.expect_code,
                                args.expect_output, args.timeout, args.cwd)
        if not test(original):
            print("error: the unmodified input does not reproduce the failure with this "
                  "--cmd/--expect-* combination; fix the oracle first", file=sys.stderr)
            return 1
        result = ddmin(original, test)

    out.write_text("".join(result))
    print(f"lines: {len(original)} -> {len(result)}  runs: {calls['n']}  written: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
