#!/usr/bin/env python3
"""Run a test command repeatedly and measure how often it fails.

Usage:
    python3 rerun.py -n 30 -- pytest tests/test_orders.py::test_refund -x -q
    python3 rerun.py -n 50 --stop-after 3 --logs .flaky-logs -- go test ./pkg/queue -run TestDrain -count=1

Each run's exit code and duration are recorded; output of failing runs is saved to
--logs (default .flaky-logs/) so the failures can be compared. Exits 0 when every run
passed, 1 when at least one failed (flaky or broken), 2 on usage errors.
"""
from __future__ import annotations

import argparse
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Rerun a test command and report its failure rate.")
    parser.add_argument("-n", "--runs", type=int, default=20, help="number of runs (default 20)")
    parser.add_argument("--stop-after", type=int, default=0, help="stop after this many failures (0 = never)")
    parser.add_argument("--timeout", type=float, default=0, help="per-run timeout in seconds (0 = none)")
    parser.add_argument("--logs", default=".flaky-logs", help="directory for failing-run output")
    parser.add_argument("command", nargs=argparse.REMAINDER, help="test command after --")
    args = parser.parse_args()

    cmd = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not cmd or args.runs < 1:
        parser.print_usage(sys.stderr)
        print("error: give a command after -- and a run count >= 1", file=sys.stderr)
        return 2

    logs = Path(args.logs)
    results: list[tuple[int, int, float]] = []  # (run, exit code, seconds)
    for i in range(1, args.runs + 1):
        start = time.monotonic()
        try:
            proc = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                timeout=args.timeout or None,
                env={**os.environ, "FLAKY_RERUN_INDEX": str(i)},
            )
            code, out = proc.returncode, proc.stdout
        except subprocess.TimeoutExpired as exc:
            code, out = 124, (exc.stdout or b"") + b"\n[rerun.py] TIMEOUT\n"
        except FileNotFoundError:
            print(f"error: command not found: {cmd[0]}", file=sys.stderr)
            return 2
        elapsed = time.monotonic() - start
        results.append((i, code, elapsed))
        mark = "PASS" if code == 0 else f"FAIL({code})"
        print(f"run {i:>3}/{args.runs}  {mark:<9} {elapsed:7.2f}s", flush=True)
        if code != 0:
            logs.mkdir(parents=True, exist_ok=True)
            (logs / f"run-{i:03d}.log").write_bytes(out)
            failures = sum(1 for _, c, _ in results if c != 0)
            if args.stop_after and failures >= args.stop_after:
                print(f"stopping: reached {failures} failures")
                break

    total = len(results)
    failed = [r for r in results if r[1] != 0]
    durations = [r[2] for r in results]
    print("\nsummary")
    print(f"  command   : {' '.join(cmd)}")
    print(f"  runs      : {total}")
    print(f"  failures  : {len(failed)} ({100 * len(failed) / total:.1f}%)")
    print(f"  duration  : median {statistics.median(durations):.2f}s, max {max(durations):.2f}s")
    if failed:
        pass_d = [d for _, c, d in results if c == 0]
        fail_d = [d for _, c, d in failed]
        if pass_d:
            print(f"  pass med  : {statistics.median(pass_d):.2f}s   fail med: {statistics.median(fail_d):.2f}s")
        print(f"  fail runs : {', '.join(str(r[0]) for r in failed)}")
        print(f"  logs      : {logs}/run-NNN.log")
        verdict = "BROKEN (fails every run)" if len(failed) == total else "FLAKY"
    else:
        verdict = "STABLE in this sample (not proof; see sample-size table in SKILL.md)"
    print(f"  verdict   : {verdict}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
