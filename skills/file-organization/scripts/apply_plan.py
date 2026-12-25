#!/usr/bin/env python3
"""Apply a reviewed rename/move plan from a CSV with columns: src,dst.

Dry run by default. With --apply it moves files, refuses to overwrite anything, creates
parent folders, and appends every completed move to an undo log so the batch can be
reversed with --undo.

Usage:
    python3 apply_plan.py plan.csv                 # validate and show what would happen
    python3 apply_plan.py plan.csv --apply         # do it, writing plan.csv.undo.csv
    python3 apply_plan.py plan.csv.undo.csv --apply # reverse a previous batch
Exit codes: 0 = ok, 1 = some moves failed, 2 = plan invalid (nothing was moved).
"""
from __future__ import annotations

import argparse
import csv
import os
import shutil
import sys
import unicodedata
from pathlib import Path


def norm(p: Path) -> str:
    # Case- and Unicode-insensitive key: catches collisions on macOS/Windows volumes.
    return unicodedata.normalize("NFC", str(p.resolve(strict=False))).casefold()


def load(plan: Path) -> list[tuple[Path, Path]]:
    with plan.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if rows and not {"src", "dst"} <= set(rows[0]):
        raise SystemExit("plan must have src,dst columns")
    return [(Path(r["src"]), Path(r["dst"])) for r in rows if r["src"] != r["dst"]]


def validate(moves: list[tuple[Path, Path]]) -> list[str]:
    problems: list[str] = []
    sources = {norm(s) for s, _ in moves}
    targets: dict[str, Path] = {}
    for src, dst in moves:
        if not src.exists():
            problems.append(f"missing source: {src}")
        key = norm(dst)
        if key in targets:
            problems.append(f"two files map to {dst} (also {targets[key]})")
        targets[key] = src
        case_only = norm(src) == key
        if dst.exists() and not case_only and key not in sources:
            problems.append(f"target exists: {dst}")
        if key in sources and not case_only:
            problems.append(f"target {dst} is also a source in this plan; split into two passes")
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Apply a src,dst move plan safely.")
    ap.add_argument("plan", type=Path)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args(argv)

    moves = load(args.plan)
    problems = validate(moves)
    if problems:
        print(f"plan invalid, nothing moved ({len(problems)} problems):")
        for p in problems[:50]:
            print(f"  {p}")
        return 2
    if not args.apply:
        for src, dst in moves[:30]:
            print(f"WOULD MOVE {src} -> {dst}")
        print(f"{len(moves)} moves validated (dry run). Re-run with --apply.")
        return 0

    undo_path = args.plan.with_name(args.plan.name + ".undo.csv")
    failed = 0
    with undo_path.open("a", newline="", encoding="utf-8") as uf:
        undo = csv.writer(uf)
        if uf.tell() == 0:
            undo.writerow(["src", "dst"])
        for src, dst in moves:
            try:
                dst.parent.mkdir(parents=True, exist_ok=True)
                if norm(src) == norm(dst):                 # case-only rename
                    tmp = src.with_name(src.name + ".renaming")
                    os.rename(src, tmp)
                    os.rename(tmp, dst)
                else:
                    if dst.exists():
                        raise FileExistsError(dst)
                    shutil.move(str(src), str(dst))
                undo.writerow([str(dst), str(src)])
                uf.flush()
            except OSError as exc:
                failed += 1
                print(f"FAILED {src} -> {dst}: {exc}", file=sys.stderr)
    print(f"moved {len(moves) - failed}/{len(moves)}; undo log: {undo_path}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
