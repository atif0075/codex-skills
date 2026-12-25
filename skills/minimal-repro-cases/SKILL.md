---
name: minimal-repro-cases
description: Shrinks a bug to the smallest self-contained reproduction - one file or one command, pinned versions, expected versus actual output - by fixing an exact failure oracle, stripping services and dependencies outside-in, and delta-debugging inputs with a bundled ddmin script, C-Reduce, cvise or shrinkray. Produces a ready-to-file upstream issue. Use when filing a bug against a library or framework, when a failure only happens inside a large app, when a maintainer asks for a minimal reproduction, or when a crashing input file is too big to reason about.
license: MIT
---

# Minimal reproduction cases

A repro is done when a stranger can run one command on a clean machine, see the same
failure signature, and nothing left in it can be removed without the failure going away.
It names exact versions, states expected versus actual, and contains no private code,
credentials or customer data.

## Workflow

```
- [ ] 1. Capture the failure and define the oracle (exact signature)
- [ ] 2. Record the environment and pin versions
- [ ] 3. Check it still fails on the latest release / main
- [ ] 4. Remove the app around it, outside-in
- [ ] 5. Shrink the input (ddmin, cvise, shrinkray)
- [ ] 6. Shrink the code by delete-and-retest
- [ ] 7. Rebuild from scratch in a clean environment and rerun
- [ ] 8. Write the report; get approval before posting upstream
```

### 1. Define the oracle first

Shrinking without a precise oracle drifts into a different bug. The oracle is a command
that exits 0 when the bug is present ("still interesting") and non-zero otherwise. Match
the most specific signal you have:

| Failure kind | Oracle |
|---|---|
| Exception | Exception type plus a stable fragment of the message, not the line number |
| Wrong output | Compare against the expected value; interesting when they differ in the known way |
| Compiler or tool crash | Exit code plus the internal error text (`internal compiler error`, `panicked at`) |
| Hang | `timeout 10 <cmd>`; interesting when the exit code is 124 |
| Flaky | Loop N runs; interesting when the failure count is above zero. Measure the base rate first |

```bash
#!/usr/bin/env bash
# interesting.sh: exit 0 only while the original bug reproduces
out=$(python3 repro.py 2>&1)
grep -q "KeyError: 'tenant_id'" <<<"$out"
```

### 2. Record the environment

Capture versions before changing anything; repros fail to transfer mostly because of
versions nobody wrote down.

```bash
python3 -VV && python3 -m pip freeze | grep -iE "^(sqlalchemy|psycopg)"
node -v && npm ls <package>          # or: npx envinfo --system --binaries --npmPackages <pkg>
go version && go env GOOS GOARCH
rustc -vV && cargo tree -i <crate>
uname -a                              # OS and architecture
```

Note anything environmental the failure might depend on: locale, timezone, CPU arch,
filesystem case sensitivity, container vs host.

### 3. Test the latest version

Before investing in shrinking, try the newest release (and `main` if cheap). If it is
already fixed, the deliverable is "upgrade to X.Y.Z" plus the changelog entry, not a
repro. If a version range is known good and bad, hand the range to `$git-bisect` on the
upstream repo. Installing new versions needs network; in a Codex sandbox without it, ask
for approval or report which versions you could test.

Search upstream issues with the exact error text before writing a new one:

```bash
gh search issues --repo owner/project "KeyError tenant_id" --limit 20   # open and closed
```

### 4. Strip the app, outside-in

Remove whole layers first; they are the biggest wins. After each removal, rerun the
oracle. If the failure disappears, the removed thing is involved: put it back and remove
something else.

1. Network services: replace the HTTP API, queue or cache with a hardcoded value or an
   in-memory fake. Databases: try SQLite or a single `docker run postgres:17` with one
   table, created in the repro.
2. Framework: call the library function directly instead of through the web request,
   CLI or job runner.
3. Your own code: inline the few lines that matter; delete the rest.
4. Configuration: start from defaults and add back only the options needed.
5. Data: replace real records with two or three synthetic ones that keep the shape that
   triggers the bug (the null field, the 256-byte string, the emoji).

### 5. Shrink inputs mechanically

When the trigger is a large input file (query, source file, JSON document, CSV), let a
tool do the deleting. The bundled script runs ddmin over lines with no dependencies:

```bash
python3 scripts/ddmin_lines.py big_input.sql \
  --cmd "python3 run_query.py {file}" --expect-output "IndexError" --timeout 20
# -> lines: 3120 -> 7  runs: 412  written: big_input.min.sql
```

`{file}` is a temporary copy with the original basename. Use `--expect-code N` for an
exact exit code; with neither flag, any non-zero exit counts. The script refuses to run
if the unmodified input does not reproduce, which catches a broken oracle early.

| Input | Tool |
|---|---|
| Any line-oriented text | `scripts/ddmin_lines.py` |
| C, C++ and other source code | `cvise ./interesting.sh file.c` (or `creduce`); both expect the test script to exit 0 while interesting and run it in a temp copy |
| Arbitrary text or binary, structure-aware | `shrinkray ./interesting.sh file` (pip package) |
| Generated test input from property tests | Let Hypothesis, fast-check or proptest shrink it; copy the shrunk example |
| JSON | Delete keys and array items by hand, or flatten to lines and use ddmin |

Then hand-polish: rename identifiers to neutral names, replace magic values with obvious
ones, but rerun the oracle after each edit.

### 6. Shrink the code

Repeat until no single deletion keeps the failure: delete a statement, import, option or
argument, rerun, keep the deletion if still interesting. Also try replacing values with
simpler ones (`[]`, `0`, `""`, `None`). Stop when every remaining line is load-bearing;
say so in the report.

### 7. Rebuild clean

A repro that only works in your checkout is not a repro. Recreate it from nothing:

```python
# /// script
# requires-python = ">=3.12"
# dependencies = ["sqlalchemy==2.0.36"]
# ///
# Run with: uv run repro.py
from sqlalchemy import create_engine, text
engine = create_engine("sqlite://")
with engine.connect() as c:
    print(c.execute(text("select :x"), {"x": 1}).scalar())
```

| Ecosystem | Clean template |
|---|---|
| Python | One file with PEP 723 inline metadata, run with `uv run repro.py` |
| Node | `package.json` with exact versions plus `repro.mjs`; `npm ci && node repro.mjs` |
| Browser or framework | A minimal starter (Vite, framework CLI) with one changed file, pushed to a public repo or StackBlitz |
| Go | `go mod init repro` with one `main.go` or `_test.go`, versions in `go.mod` |
| Rust | `cargo new repro`, exact versions in `Cargo.toml` |
| System-dependent | A `Dockerfile` with a pinned base image digest or tag |

Run it in a fresh directory (or `docker run --rm`) and confirm the oracle passes there.

## Gotchas

- Oracle drift: ddmin happily finds a smaller input that fails with a different error.
  Match the specific message, and compare the final stack trace to the original.
- Removing the trigger: timing and concurrency bugs vanish when the surrounding load is
  removed. Keep a loop or a deliberate `sleep` and say the repro is probabilistic, with
  the observed failure rate.
- Test-order bugs: a test that fails only in the full suite is pollution. Narrow the
  polluter by bisecting the preceding tests (`detect-test-pollution` for pytest), then
  repro with exactly two tests.
- Private data: real customer rows, internal hostnames, tokens and proprietary code must
  never reach a public issue. Replace with synthetic values and check the final files.
- Caches: stale `__pycache__`, `node_modules/.cache`, build dirs and Docker layers can
  keep a fixed bug alive or hide a real one. Clean them before the final run.
- Debug builds and release builds can differ; state which one reproduces.

## Report template

Posting an issue or comment upstream is outward-facing: show the draft and get a clear
yes before running `gh issue create`.

````markdown
### Summary
`Session.merge()` raises KeyError when the primary key column is named `tenant_id`.

### Reproduction
```bash
uv run repro.py
```
<contents of repro.py, under ~40 lines>

### Expected
Prints `1`.

### Actual
```
KeyError: 'tenant_id'
  File ".../orm/session.py", line 3871, in merge
```

### Environment
- package 2.0.36 (also fails on 2.1.0b2 and main @ 4c1d2e9); 2.0.30 works
- Python 3.12.7, macOS 15.1 arm64 and Debian 12 x86_64

### Notes
- Every line in repro.py is required; removing any one makes it pass.
- Fails 100% of runs.
````
