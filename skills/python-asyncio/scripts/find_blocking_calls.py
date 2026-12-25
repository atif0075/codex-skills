#!/usr/bin/env python3
"""Flag blocking calls made directly inside `async def` bodies.

Usage: python3 find_blocking_calls.py <path> [<path> ...]

Walks .py files, parses them with ast (no imports executed), and reports calls
that block the event loop when made from a coroutine: time.sleep, requests.*,
urllib.request.urlopen, subprocess.run/call/check_output, socket.create_connection,
sync file I/O via open(), input(), and common sync DB drivers. Calls inside
nested sync functions or lambdas are ignored, as are calls wrapped in
asyncio.to_thread / loop.run_in_executor (the callable is passed, not called).

Exit code: 0 when nothing is found, 1 when findings exist, 2 on usage errors.
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

BLOCKING_EXACT = {
    "time.sleep": "use await asyncio.sleep()",
    "urllib.request.urlopen": "use an async HTTP client (httpx.AsyncClient, aiohttp)",
    "subprocess.run": "use asyncio.create_subprocess_exec()",
    "subprocess.call": "use asyncio.create_subprocess_exec()",
    "subprocess.check_call": "use asyncio.create_subprocess_exec()",
    "subprocess.check_output": "use asyncio.create_subprocess_exec()",
    "os.system": "use asyncio.create_subprocess_shell() or exec()",
    "socket.create_connection": "use asyncio.open_connection()",
    "open": "wrap file I/O in asyncio.to_thread() or use aiofiles/anyio",
    "input": "read stdin via a thread (asyncio.to_thread(input))",
    "psycopg2.connect": "use psycopg (v3) async or asyncpg",
    "pymysql.connect": "use aiomysql/asyncmy",
    "sqlite3.connect": "use aiosqlite or asyncio.to_thread()",
}
BLOCKING_PREFIX = {
    "requests.": "use httpx.AsyncClient or aiohttp",
}


def dotted(node: ast.AST) -> str | None:
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return None


class Finder(ast.NodeVisitor):
    def __init__(self, path: Path) -> None:
        self.path = path
        self.async_depth = 0
        self.findings: list[str] = []

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self.async_depth += 1
        self.generic_visit(node)
        self.async_depth -= 1

    def _sync_scope(self, node: ast.AST) -> None:
        saved, self.async_depth = self.async_depth, 0
        self.generic_visit(node)
        self.async_depth = saved

    visit_FunctionDef = _sync_scope  # type: ignore[assignment]
    visit_Lambda = _sync_scope  # type: ignore[assignment]

    def visit_Call(self, node: ast.Call) -> None:
        if self.async_depth:
            name = dotted(node.func)
            hint = None
            if name in BLOCKING_EXACT:
                hint = BLOCKING_EXACT[name]
            elif name:
                for prefix, h in BLOCKING_PREFIX.items():
                    if name.startswith(prefix):
                        hint = h
            if hint:
                self.findings.append(f"{self.path}:{node.lineno}:{node.col_offset + 1}: {name}() in async def -> {hint}")
        self.generic_visit(node)


def iter_files(paths: list[str]):
    for p in map(Path, paths):
        if p.is_dir():
            yield from (f for f in p.rglob("*.py") if ".venv" not in f.parts and "node_modules" not in f.parts)
        elif p.suffix == ".py":
            yield p


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__.strip().splitlines()[2], file=sys.stderr)
        return 2
    findings: list[str] = []
    for f in iter_files(argv):
        try:
            tree = ast.parse(f.read_text(encoding="utf-8"), filename=str(f))
        except (SyntaxError, UnicodeDecodeError) as exc:
            print(f"{f}: skipped ({exc.__class__.__name__})", file=sys.stderr)
            continue
        finder = Finder(f)
        finder.visit(tree)
        findings.extend(finder.findings)
    for line in findings:
        print(line)
    print(f"{len(findings)} blocking call(s) found in async code", file=sys.stderr)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
