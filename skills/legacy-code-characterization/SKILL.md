---
name: legacy-code-characterization
description: Gets untested legacy code under test before changing it - writing characterization tests that pin what the code does today (bugs included), recording golden-master snapshots of whole outputs with a bundled stdlib script, pinning time, randomness and ordering, and opening seams (parameterize constructor, extract and override, sprout and wrap, module-level substitution) with minimal mechanical edits. Use when asked to change old or untested code, when nobody knows what a module really does, before refactoring a legacy area, or when a change keeps breaking things nobody expected.
license: MIT
---

# Legacy code characterization

Before the first behavioural edit, the area you will change is covered by tests that
describe what the code does now, not what anyone thinks it should do. They pass on the
untouched code, they fail if the region's behaviour shifts, and the only production edits
made to get there were small, mechanical seam-openers.

## Workflow

```text
- [ ] 1. Mark the change point and the observable effects
- [ ] 2. Choose the test level: unit, module, or whole-program golden master
- [ ] 3. Pin nondeterminism
- [ ] 4. Open the minimum seams needed
- [ ] 5. Write characterization tests and record goldens
- [ ] 6. Prove the tests can detect change
- [ ] 7. Make the requested change (or hand off to safe-refactoring)
```

### 1. Change point and effects

Read `AGENTS.md`, then find exactly which function or file the requested change touches.
Trace outward to where its effects become observable: return values, files written,
rows inserted, HTTP calls made, messages logged or printed. Those are your test points.

```bash
rg -n "def calculate_invoice|calculate_invoice\(" --type py   # definition and callers
git log --format='%h %ad %s' --date=short -15 -- billing/invoice.py   # who touches it and why
```

### 2. Pick the test level

| Situation | Level |
|---|---|
| Function is callable with plain arguments | Unit characterization tests |
| Logic is buried in a class with heavy dependencies | Open a seam, then unit tests |
| Behaviour is spread across a script or CLI producing reports or files | Golden master over real inputs |
| Too entangled to isolate within a day | Golden master now; finer tests later as seams appear |

Golden masters are fast to create and catch wide drift; unit characterization tests tell
you which behaviour moved. Use both when the change is risky.

### 3. Pin nondeterminism

Characterization fails if the same input does not give the same output. Control:

| Source | Pin it with |
|---|---|
| Wall clock | Inject a clock; or `freezegun.freeze_time`, `vi.useFakeTimers()` + `vi.setSystemTime()`, `jest.useFakeTimers()` + `jest.setSystemTime()` |
| Randomness / UUIDs | Seed (`random.seed(0)`) or inject a generator |
| Time zone and locale | Run with `TZ=UTC LC_ALL=C.UTF-8` |
| Hash / set ordering | Sort before asserting; `PYTHONHASHSEED=0` for Python str hashing |
| Environment and config | Explicit env in the test; never rely on the developer's shell |
| Network and databases | Fake at the boundary; the sandbox usually has no network anyway |

Anything you cannot pin (timestamps embedded in output, temp paths, PIDs) gets scrubbed
to a placeholder before comparison.

### 4. Open seams with minimal edits

A seam is a place where you can change behaviour for a test without editing the code at
that place. Prefer the least invasive one that works:

| Seam | How | Typical use |
|---|---|---|
| Module substitution | `monkeypatch.setattr`, `unittest.mock.patch`, `vi.mock`, `jest.mock` | Python and JS modules calling clients directly |
| Parameterize constructor | Add an optional parameter defaulting to the current hard-coded dependency | Classes that `new` their own collaborators |
| Parameterize function | Add `now=datetime.now` or `client=None` with the old value as default | Free functions using globals |
| Extract and override | Move the awkward call into a method; subclass in the test and override it | OO code without DI |
| Function variable | `var sendEmail = smtp.Send` at package level, swapped in tests | Go packages |
| Interface extraction | Introduce an interface the real type already satisfies | Go, Java, C# |

Rules for seam edits, because they happen before tests exist:

- Mechanical only: add a parameter with a default, extract a method verbatim, add an
  interface. No logic changes, no renames beyond what is needed.
- Lean on the compiler and type checker after each edit (`tsc --noEmit`, `mypy`,
  `go build ./...`), since tests cannot protect you yet.
- Every existing call site must keep working unchanged thanks to defaults.

When new behaviour can live separately, do not modify the legacy function at all:

- **Sprout**: write the new logic as a new, fully tested function or class; call it from
  one line in the legacy code.
- **Wrap**: rename the old method, create a new one with the old name that calls the old
  one plus the new behaviour before or after it.

### 5. Write characterization tests

The procedure: call the code, assert a placeholder, run, read the actual value from the
failure, paste it in. The code tells you what it does.

```python
def test_invoice_total_bulk_order_characterization():
    # Pins current behaviour (2026-10). Value looks wrong: tiers stack. See note in PR.
    invoice = make_invoice(quantity=100, unit_price=Decimal("10.00"))
    assert calculate_invoice(invoice).total == Decimal("836.00")
```

- Name and comment them as characterization so nobody mistakes them for a spec.
- Cover the paths the change will touch: run coverage on the target and add cases until
  the relevant branches are hit (`pytest --cov=billing.invoice --cov-report=term-missing`).
- Choose inputs from real usage where possible (sanitised fixtures, log samples),
  plus boundaries: empty, zero, one, maximum, invalid.
- If you find a probable bug, do not fix it now. Pin it, comment it, and tell the user.
  Callers may depend on it.

For whole-program behaviour, record a golden master with the bundled script (standard
library only; runs any command per input file and stores stdout, stderr and exit code):

```bash
python3 scripts/golden_master.py record \
  --cmd "python3 legacy/report.py --format csv {input}" \
  --inputs "tests/fixtures/orders/*.csv" --out tests/golden/report \
  --runs 3 --scrub 'Generated at [0-9:T.-]+=>Generated at <TS>'

python3 scripts/golden_master.py verify \
  --cmd "python3 legacy/report.py --format csv {input}" \
  --inputs "tests/fixtures/orders/*.csv" --out tests/golden/report \
  --scrub 'Generated at [0-9:T.-]+=>Generated at <TS>'
```

`--runs 3` refuses to record if any input produces different output across runs, which
means step 3 is not finished. `verify` prints a unified diff per changed input and exits
1. Use `--stdin` for programs that read input from standard input. Commit the golden
files with the tests, and wire `verify` into the test command if the user agrees.

### 6. Prove the tests can see change

Tests that pass are not yet proof. Make a deliberate small change in the target region
(flip a comparison, change a constant, skip a branch), run the characterization tests,
confirm at least one fails, then revert with `git checkout -- <file>` or `git restore <file>`. If
nothing fails, the tests do not cover what you are about to change; go back to step 5.

### 7. Change the code

Now the requested change can proceed. Expected test failures should be exactly the
characterization tests that pinned the behaviour being changed; update those deliberately
and say so. Any other failure is an unintended side effect. For restructuring without
behaviour change, continue with safe-refactoring.

## Hard rules

- Never "fix" behaviour while characterizing. Pin first, change later, in separate commits.
- Never delete or rewrite a characterization test because it fails after your change
  without explaining which behaviour changed and why that is intended.
- Keep seam edits and characterization tests in their own commits, before the change.
- Do not record goldens from production data containing personal information; sanitise
  fixtures first.

## Report

```markdown
### Characterization of billing/invoice.py
Seams added: `calculate_invoice(..., now=datetime.now)` (default keeps behaviour)
Tests: 14 characterization tests, branch coverage of target 38% -> 91%
Golden master: 22 order fixtures, stable over 3 runs (timestamps scrubbed)
Sensitivity check: changing `>=` to `>` at invoice.py:118 fails 3 tests
Suspected bugs pinned, not fixed: tiers stack for quantities >= 100 (invoice.py:131)
Next: implement single-tier rule; expect test_invoice_total_bulk_order_characterization to change
```
