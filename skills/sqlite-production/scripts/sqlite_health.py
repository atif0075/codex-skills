#!/usr/bin/env python3
"""Read-only health report for a SQLite database file.

Usage: python3 sqlite_health.py <path/to/db.sqlite> [--full]

Opens the file read-only (no writes, no checkpoint), reports persistent settings,
file and WAL sizes, free pages, foreign key violations, tables without STRICT or
without indexes on foreign key columns, and runs quick_check (or integrity_check
with --full). Exits 1 if integrity or foreign key checks fail, 2 on usage errors.

Per-connection pragmas (busy_timeout, synchronous, foreign_keys) are NOT stored in
the file, so this script cannot see what the application sets; check the app code.
"""
import os
import sqlite3
import sys


def human(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024:
            return f"{n:.0f} {unit}"
        n /= 1024
    return f"{n:.1f} PB"


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    full = "--full" in sys.argv
    if len(args) != 1:
        print(__doc__.strip().splitlines()[2], file=sys.stderr)
        return 2
    path = args[0]
    if not os.path.isfile(path):
        print(f"error: {path} not found", file=sys.stderr)
        return 2

    uri = f"file:{os.path.abspath(path)}?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    q = lambda sql: con.execute(sql).fetchall()
    one = lambda sql: q(sql)[0][0]

    problems, warnings = [], []
    print(f"SQLite library    {sqlite3.sqlite_version}")
    print(f"file              {path} ({human(os.path.getsize(path))})")
    wal = path + "-wal"
    if os.path.exists(wal):
        size = os.path.getsize(wal)
        print(f"wal file          {human(size)}")
        if size > 256 * 1024 * 1024:
            warnings.append("WAL file over 256 MB: checkpoints may be starved by long readers")

    journal = one("PRAGMA journal_mode")
    page_size = one("PRAGMA page_size")
    pages = one("PRAGMA page_count")
    free = one("PRAGMA freelist_count")
    auto_vac = {0: "none", 1: "full", 2: "incremental"}.get(one("PRAGMA auto_vacuum"), "?")
    print(f"journal_mode      {journal}")
    print(f"page_size         {page_size}")
    print(f"pages             {pages} ({human(pages * page_size)})")
    print(f"free pages        {free} ({free * 100 / max(pages, 1):.1f}%)")
    print(f"auto_vacuum       {auto_vac}")
    print(f"user_version      {one('PRAGMA user_version')}")
    if journal.lower() != "wal":
        warnings.append(f"journal_mode is {journal}, not wal: readers and the writer block each other")
    if pages and free / pages > 0.25:
        warnings.append("over 25% free pages: consider VACUUM (needs exclusive access and 2x disk)")

    tables = [r[0] for r in q(
        "SELECT name FROM sqlite_schema WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    print(f"tables            {len(tables)}")
    for (name, sql) in q("SELECT name, sql FROM sqlite_schema WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
        if sql and "STRICT" not in sql.upper().rsplit(")", 1)[-1]:
            warnings.append(f"table {name} is not STRICT (type affinity accepts mismatched values)")
    for t in tables:
        fks = q(f'PRAGMA foreign_key_list("{t}")')
        if not fks:
            continue
        indexed_first_cols = set()
        for idx in q(f'PRAGMA index_list("{t}")'):
            cols = q(f'PRAGMA index_info("{idx[1]}")')
            if cols:
                indexed_first_cols.add(cols[0][2])
        for fk in fks:
            if fk[3] not in indexed_first_cols:
                warnings.append(f"{t}.{fk[3]} references {fk[2]} but has no index")

    violations = q("PRAGMA foreign_key_check")
    if violations:
        problems.append(f"{len(violations)} foreign key violation(s), first: {violations[0]}")

    check = "integrity_check" if full else "quick_check"
    result = [r[0] for r in q(f"PRAGMA {check}")]
    print(f"{check:<17} {'ok' if result == ['ok'] else 'FAILED'}")
    if result != ["ok"]:
        problems.extend(result[:10])

    for w in warnings:
        print(f"warn: {w}")
    for p in problems:
        print(f"FAIL: {p}")
    print("result            " + ("FAIL" if problems else "ok"))
    con.close()
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
