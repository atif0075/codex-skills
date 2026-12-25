---
name: flaky-test-triage
description: Diagnoses and fixes flaky tests across pytest, Jest, Vitest, Go, JUnit, RSpec and Playwright - measures the failure rate by rerunning, classifies the cause (order dependence, async timing, shared state, time zones, randomness, network, resource leaks), fixes the root cause instead of adding sleeps or retries, and runs a quarantine process with owners. Use when a test passes locally but fails in CI, fails intermittently, only fails in parallel or in a certain order, or when CI retries are hiding a growing list of unreliable tests.
license: MIT
---

# Flaky test triage

A flaky test is fixed when the cause is named, the fix removes the nondeterminism (not the
symptom), and the test survives enough repeated runs to make the old failure rate
statistically implausible. A retry that turns red into green is a measurement, not a fix.

## Inspect first

1. Read `AGENTS.md` for the test command, CI config and any existing quarantine convention.
2. Collect evidence before editing: the failing CI log, the error message and stack, which
   job, runner OS, shard and worker count, and how often it fails (CI history or the
   flaky-test report from Playwright, BuildPulse, Datadog, Trunk, Buildkite Test Engine).
3. Diff the failing environment against local: parallelism, test order, time zone, locale,
   CPU count, container vs host, database version, network access.
4. Read the test and every fixture or `beforeEach` it uses. Most flakes live in setup.

## Measure the failure rate

Reproduce before fixing; a fix you cannot reproduce is a guess. Rerun the single test in a
tight loop with the same parallelism CI uses:

```bash
python3 scripts/rerun.py -n 50 --stop-after 3 -- pytest tests/test_orders.py::test_refund -q -p no:cacheprovider
python3 scripts/rerun.py -n 100 -- go test ./internal/queue -run '^TestDrain$' -count=1 -race
```

The script records exit codes and durations, saves output of failing runs to `.flaky-logs/`,
and exits 1 if any run failed. Framework-native loops are often faster:

| Runner | Repeat | Randomise order / parallel |
|---|---|---|
| pytest | `pip install pytest-repeat`; `pytest --count=50 -x tests/x.py::test_y` | `pytest-randomly` with `-p randomly --randomly-seed=1234`; `pytest -n 8` (xdist) |
| Jest | `for i in $(seq 50); do npx jest x.test.ts || break; done` | `--randomize --seed=1234`; `--runInBand` to rule out parallelism |
| Vitest | `vitest run x.test.ts --retry=0` in a loop | `--sequence.shuffle --sequence.seed=1234` |
| Go | `go test -run '^TestY$' -count=200 -race ./pkg` | `-shuffle=on` (prints the seed), `-parallel 16` |
| JUnit 5 | `@RepeatedTest(100)` temporarily | `junit.jupiter.testmethod.order.default=org.junit.jupiter.api.MethodOrderer$Random` |
| RSpec | loop with `--seed` | `--order random --seed 1234`; `rspec --bisect --seed 1234` finds the polluting spec |
| Playwright | `npx playwright test x.spec.ts --repeat-each=30 --workers=4` | `--fully-parallel`; open the trace of a failing run |

How many clean runs prove a fix? With zero failures in n runs, the true failure rate is
below about 3/n at 95% confidence (rule of three):

| Old failure rate | Clean runs needed |
|---|---|
| 10% | 30 |
| 5% | 60 |
| 2% | 150 |
| 1% | 300 |

If the failure only reproduces in CI, add a temporary CI job that loops the test, and stress
the machine locally (`stress-ng --cpu 8` or run the suite twice in parallel) to widen races.

## Classify the cause

| Symptom | Likely cause | Confirm by |
|---|---|---|
| Fails only in the full suite, passes alone | Test pollution: shared global, singleton, module cache, DB rows, env vars, mocks not restored | Bisect order (`rspec --bisect`, `pytest -p randomly` with failing seed, run halves) |
| Fails only in parallel | Shared resource: same DB, port, temp file, fixed username | Run with 1 worker; grep for hard-coded ports, paths and unique keys |
| Fails on slow CI, passes locally | Race with async work, fixed sleeps, too-short timeout, assertion before render | Add CPU stress locally; look for `sleep`, `setTimeout`, missing `await` |
| Fails at certain times or dates | Clock: midnight, month end, DST, leap day, `now()` read twice | Freeze time at the failing instant |
| Fails in CI time zone or locale only | `TZ`, locale-dependent formatting or sorting | `TZ=UTC` vs `TZ=America/Los_Angeles`; `LANG=C` |
| Different data each run | Unseeded randomness, Faker, UUID ordering, hash or map iteration order, unordered SQL | Log the seed; check `ORDER BY` and set/dict comparisons |
| Timeouts, connection refused | Real network, service not ready, container health not awaited | Block network; check readiness waits |
| Gets worse as the suite grows | Resource leak: open handles, connections, goroutines, file descriptors | Jest `--detectOpenHandles`, `goleak`, pool stats |
| Browser test, element not found or wrong element | Locator ambiguity, animation, navigation not awaited | Playwright trace, Cypress video/screenshots |

## Fix patterns

- **Async timing.** Wait for the condition, not for time. Replace `sleep(2)` with a
  polling assertion (`expect.poll`, Playwright web-first assertions, `Eventually` in Go
  testify, Awaitility in Java, `wait_for` helpers). Await every promise; enable
  `@typescript-eslint/no-floating-promises` in tests.
- **Time.** Inject a clock or freeze it (`vi.useFakeTimers().setSystemTime(...)`,
  `jest.useFakeTimers()`, `freezegun`/`time-machine`, `page.clock`). Compute "now" once.
- **Ordering.** Assert on sorted values or use order-insensitive matchers; add `ORDER BY`
  in the query under test if order matters to users.
- **Randomness.** Seed generators per test and print the seed on failure.
- **Isolation.** Each test creates its own data with unique keys (sequence or UUID), uses
  a per-worker database or schema, binds port 0, writes to a per-test temp dir, and
  restores mocks and env (`vi.restoreAllMocks()`, `monkeypatch`, `t.Setenv`).
- **External services.** Mock at the HTTP boundary or run a container with a real readiness
  check; never call shared staging APIs from unit or integration tests.
- **Leaks.** Close servers, pools and browsers in teardown; fail the suite on leaked handles.

If the test reveals a real race in production code, the fix belongs in the product, not the
test. Say so explicitly; that is the most valuable outcome of a flaky-test investigation.

## Quarantine policy

Quarantine keeps the main branch trustworthy while a fix is pending. It is a ticket, not a
graveyard.

- [ ] Tag the test (`@pytest.mark.flaky_quarantine`, `test.fixme`, `t.Skip("quarantine: #123")`,
      `@Tag("quarantine")`) and link an issue with an owner and a due date
- [ ] Keep running quarantined tests in a separate non-blocking CI job so data keeps coming
- [ ] Review the list weekly; anything older than the agreed limit (e.g. 30 days) is fixed
      or deleted with the owner's agreement
- [ ] Never quarantine tests covering payments, auth or data deletion without the owner's
      explicit sign-off

Global retries (`retries: 2`, `--reruns 2`) are acceptable only if CI reports retried-then-
passed tests as flaky (Playwright does by default; `--fail-on-flaky-tests` makes them fail
on 1.52+), so they stay visible.

## Verification

1. Reproduce the failure and record the rate before the fix.
2. Apply the fix; rerun with the clean-run count from the table at CI parallelism, plus a
   shuffled-order run of the whole file or package.
3. Confirm the fix did not weaken the test: temporarily break the code it covers and check
   the test still fails.
4. Remove temporary `@RepeatedTest`, loops and debug logging before committing.

## Output template

```markdown
## Flaky test: <test id>
**Observed:** failed 7/50 local runs at 8 workers (14%); 11 CI failures in 14 days
**Cause:** <category> - <one-sentence mechanism, e.g. test_refund reads orders created by
test_bulk_import because both use customer id 42 in the shared DB>
**Evidence:** <seed, log excerpt path, trace, bisect result>
**Fix:** <what changed and why it removes the nondeterminism>
**Proof:** 0/150 failures after fix (rate < 2% at 95%); mutation check: test still fails when <X> is broken
**Product bug?:** yes/no - <details>
```

## Gotchas

- Raising a timeout hides a race until the next slower runner.
- `--runInBand` or `-p 1` fixing the failure is a diagnosis, not a fix; CI time will double.
- Deleting or skipping the test removes coverage; get the owner's agreement first.
- A flake that disappears after a dependency bump has usually moved, not vanished.
