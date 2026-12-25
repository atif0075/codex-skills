---
name: coverage-analysis
description: Sets up and interprets code coverage - coverage.py and pytest-cov, Vitest and Jest with V8 or Istanbul, Go coverprofile and covdata, JaCoCo, cargo-llvm-cov, coverlet - with branch coverage on, correct include and exclude scopes, CI thresholds that ratchet instead of blocking, patch coverage on changed lines, and a gap review that ranks untested code by risk instead of chasing a percentage. Use when adding coverage to CI, choosing a threshold, explaining a coverage drop, finding what critical code is untested, or when a coverage number looks too good to trust.
license: MIT
---

# Coverage analysis

Coverage tells you what code never ran during tests; it cannot tell you whether what ran was
checked. Done well means: branch coverage measured over the right files, a CI gate on new
and changed code rather than a vanity total, and a ranked list of risky untested paths that
someone can act on.

## Inspect first

1. Read `AGENTS.md` and CI config for the current test command and any coverage step,
   threshold or upload (Codecov, Coveralls, SonarQube; uploads need network and a token).
2. Find the config: `[tool.coverage]` or `.coveragerc`, `vitest.config.*` `coverage` block,
   `jest.config.*` `coverageThreshold`, `jacoco` in the build file, `codecov.yml`.
3. Run the existing coverage command once and read the report before changing anything.
4. Check the scope: are untested files reported at 0%, or silently missing? Are generated
   code, migrations, test helpers and vendored code excluded?

## Tool setup

| Stack | Command | Key settings |
|---|---|---|
| Python | `pytest --cov=src/pkg --cov-branch --cov-report=term-missing --cov-report=xml` | `[tool.coverage.run] branch = true`, `source`; `[tool.coverage.report] exclude_also`, `skip_covered` |
| Vitest | `vitest run --coverage` | `coverage.provider: "v8"`, `coverage.include: ["src/**"]` so unimported files count, `coverage.thresholds` |
| Jest | `jest --coverage` | `collectCoverageFrom`, `coverageThreshold`, `coverageProvider: "v8"` |
| Go | `go test -covermode=atomic -coverpkg=./... -coverprofile=cover.out ./...` | `go tool cover -func=cover.out`, `-html=cover.out` |
| Go binaries / integration | `go build -cover`, run with `GOCOVERDIR=dir` | `go tool covdata percent -i=dir`, `go tool covdata textfmt -i=dir -o cover.out` |
| Java / Kotlin | JaCoCo: Maven `prepare-agent`, `report`, `check`; Gradle `jacocoTestReport`, `jacocoTestCoverageVerification` | Rules on `BRANCH` and `LINE` counters per bundle or package |
| Rust | `cargo llvm-cov --lcov --output-path lcov.info` | `--fail-under-lines`, `--html`; install needs network |
| .NET | `dotnet test --collect:"XPlat Code Coverage"` | coverlet writes Cobertura XML; ReportGenerator for HTML |

```toml
# pyproject.toml
[tool.coverage.run]
branch = true
source = ["src/myapp"]
omit = ["src/myapp/migrations/*", "src/myapp/**/generated/*"]

[tool.coverage.report]
exclude_also = ["if TYPE_CHECKING:", "raise NotImplementedError", "@(abc\\.)?abstractmethod"]
show_missing = true
```

```ts
// vitest.config.ts (excerpt)
test: {
  coverage: {
    provider: "v8",
    include: ["src/**/*.{ts,tsx}"],
    exclude: ["src/**/*.stories.tsx", "src/**/generated/**"],
    reporter: ["text-summary", "lcov", "json-summary"],
    thresholds: { lines: 80, branches: 70, functions: 80, statements: 80 },
  },
},
```

Always turn on branch coverage. Line coverage marks `if (a && b) doThing()` as covered after
one test that never exercises the false paths.

## Threshold policy

| Situation | Gate |
|---|---|
| New project | Total threshold near current level, branch coverage included |
| Existing project, low coverage | No total gate; patch coverage on changed lines (for example 80%) plus a ratchet that fails if total drops more than 0.5 points |
| Critical module (payments, auth, billing, data deletion) | Per-path threshold higher than the global one (`coverageThreshold["./src/billing/"]`, JaCoCo package rule) |
| Library with public API | Every exported function exercised at least once |

Never set a total threshold above what the team can sustain; 100% targets produce tests
that execute code without asserting anything. Mutation testing (`mutation-testing`) is the
better check of test strength once coverage is reasonable.

## Patch coverage on a branch

Measure only what a change touched:

```bash
python3 scripts/diff_coverage.py coverage/lcov.info --base origin/main --fail-under 80
python3 scripts/diff_coverage.py coverage.xml --base origin/main         # Cobertura (coverage.py, coverlet, JaCoCo converted)
python3 scripts/diff_coverage.py cover.out --base origin/main            # Go coverprofile
```

The script reads LCOV, Cobertura XML or a Go profile, diffs against the base with git, and
prints covered/uncovered changed lines per file. It needs the base ref locally (`git fetch
origin main`, which needs network). In CI, `diff-cover coverage.xml --compare-branch=origin/main
--fail-under=80` or Codecov patch status do the same job.

## Gap review workflow

- [ ] Produce a per-file report sorted by missed branches, not by percentage
- [ ] Join it with risk signals: change frequency (`git log --format= --name-only --since=6.months | sort | uniq -c | sort -rn | head -30`),
      business criticality, recent bugs and incidents
- [ ] For the top items, read the uncovered lines; classify each as: needs a test, dead code
      (delete it, see `dead-code-removal`), defensive code that cannot be reached, or
      legitimately excluded (generated, debug-only)
- [ ] Write tests for the risky gaps first: error handling, permission checks, money and
      date arithmetic, state transitions
- [ ] Exclude only with a reason in config or a pragma comment (`# pragma: no cover - platform specific`)

## Reading suspicious numbers

| Observation | Usual cause |
|---|---|
| Coverage jumped after a config change | Files excluded or no longer discovered; check the file count |
| Untested files missing from report | Only imported files are instrumented; set `include` / `source` / `collectCoverageFrom` |
| Go package at 0% though tested elsewhere | Missing `-coverpkg=./...`; coverage counts only the package under test by default |
| Python subprocess or multiprocessing code shows uncovered | Enable `parallel = true` and `coverage combine`, or `patch = ["subprocess"]` in coverage 7.10+ |
| Numbers differ between V8 and Istanbul | Different counting of statements and branches; compare like with like |
| High coverage, bugs still escape | Assertions are weak; run mutation testing on that module |

## Verification

- Delete or comment out one test and confirm the reported coverage and the uncovered lines
  change where expected.
- Add a new untested file; it must appear in the report at 0%.
- In CI, confirm the gate fails on a branch that adds untested code, then passes when a test
  is added.

## Output template

```markdown
## Coverage review: <repo or module>
Tool: <tool + version>, branch coverage on. Scope: <included paths>, excluded: <list + reasons>
Total: lines 74.2%, branches 61.0% (baseline <x>). Patch coverage on this branch: 68% (gate 80%)
### Highest-risk gaps
1. `src/billing/refund.py:88-121` - partial refund rounding and currency branch never run;
   changed 14 times in 6 months; incident #412. Proposed tests: <list>
### Dead or unreachable code found
### Gate recommendation
<threshold changes, per-path rules, ratchet>
```

## Gotchas

- Coverage of test files themselves inflates the number; exclude test directories.
- Snapshot tests and smoke tests generate coverage with almost no assertions.
- Merging reports from shards: combine raw data (`coverage combine`, `go tool covdata merge`,
  `nyc merge`) before computing percentages; averaging shard percentages is wrong.
- A coverage gate that fails on unrelated total drops trains people to ignore it. Gate the
  diff, ratchet the total.
