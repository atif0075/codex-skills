---
name: mutation-testing
description: Measures how well tests catch real bugs with mutation testing - StrykerJS (Jest/Vitest runners, TypeScript checker, incremental mode), Stryker.NET, mutmut for Python, PIT for Java/Kotlin and cargo-mutants for Rust - then triages surviving mutants into missing assertions, missing cases, dead code or equivalent mutants, and gates CI on changed code. Includes a script that lists survivors from Stryker JSON or PIT XML. Use when coverage looks high but bugs slip through, when assessing test quality of a module, or when adding a mutation score gate.
license: MIT
---

# Mutation testing

The goal is not a score; it is a list of concrete weaknesses in the tests, each fixed by
a targeted assertion or case, or consciously accepted. A surviving mutant is a bug the
current tests would have shipped.

## Inspect first

1. Read `AGENTS.md` for the test command. Mutation tools rerun the suite hundreds of
   times; it must be green, deterministic and reasonably fast first.
2. Measure one full test run. If it takes more than a few minutes, scope mutation to
   one module or to changed files, never the whole repo at once.
3. Check for an existing config (`stryker.config.*`, `[tool.mutmut]` in `pyproject.toml`,
   `pitest` in the build file, `.cargo/mutants.toml`).
4. Installing these tools needs network access; ask for approval in a sandboxed session.

## Pick the tool

| Stack | Tool | Notes |
|---|---|---|
| JavaScript / TypeScript | StrykerJS | runners for Jest, Vitest, Mocha, Karma; TypeScript checker removes uncompilable mutants |
| C# | Stryker.NET (`dotnet stryker`) | can limit to changes since a branch |
| Python | mutmut 3 | uses fork; on Windows run it under WSL |
| Java / Kotlin (JVM) | PIT (pitest) | needs `pitest-junit5-plugin` for JUnit 5 |
| Rust | cargo-mutants | no config needed to start |
| Go | gremlins | less mature; scope to one package |

## Workflow

```
- [ ] 1. Confirm a green, deterministic test run and record its duration
- [ ] 2. Configure the tool for one module or the changed files
- [ ] 3. Run and produce a machine-readable report
- [ ] 4. List survivors and triage each one
- [ ] 5. Add or strengthen tests; rerun only the affected scope
- [ ] 6. Decide on a threshold and CI scope
```

### 2-3. Configure and run

StrykerJS (`npm init stryker@latest` scaffolds a config interactively):

```json
{
  "$schema": "./node_modules/@stryker-mutator/core/schema/stryker-schema.json",
  "testRunner": "vitest",
  "checkers": ["typescript"],
  "tsconfigFile": "tsconfig.json",
  "mutate": ["src/pricing/**/*.ts", "!src/**/*.test.ts"],
  "coverageAnalysis": "perTest",
  "incremental": true,
  "reporters": ["clear-text", "progress", "html", "json"],
  "thresholds": { "high": 85, "low": 70, "break": 60 }
}
```

```bash
npx stryker run                                # report in reports/mutation/
npx stryker run --mutate "src/pricing/discount.ts"
```

`incremental` reuses results for unchanged code and tests between runs, which makes
reruns during triage cheap.

mutmut:

```toml
[tool.mutmut]
paths_to_mutate = ["src/billing/"]
```

```bash
mutmut run
mutmut results            # lists surviving mutant names
mutmut show <mutant-name> # diff of one mutant
```

PIT with Maven (plugin configured in `pom.xml` with `targetClasses`, the JUnit 5 plugin
dependency, `outputFormats` XML and HTML, and `withHistory` for incremental runs):

```bash
mvn test-compile org.pitest:pitest-maven:mutationCoverage
# Gradle with the info.solidsoft.pitest plugin:
./gradlew pitest
```

cargo-mutants:

```bash
cargo mutants -f src/pricing.rs
git diff origin/main > /tmp/pr.diff && cargo mutants --in-diff /tmp/pr.diff
```

### 4. List survivors

For Stryker (json reporter) or PIT (XML output), summarize survivors by file:

```bash
python3 scripts/survivors.py reports/mutation/mutation.json
python3 scripts/survivors.py target/pit-reports/mutations.xml --include-no-coverage
python3 scripts/survivors.py reports/mutation/mutation.json --min-score 70   # exit 1 below 70%
```

The score counts Killed and Timeout as detected, Survived and NoCoverage as undetected,
and ignores compile and runtime errors. For mutmut and cargo-mutants, read their own
result commands or output folders.

### Triage each survivor

| What the mutant shows | Meaning | Action |
|---|---|---|
| `>=` became `>` and survived | boundary not tested | add the exact boundary case |
| Return value replaced, call result ignored | result never asserted | assert on the output, not just "no throw" |
| Removed a call with a side effect (save, publish) | side effect unverified | assert on state or the outbound call |
| Whole block removed, NoCoverage | no test reaches it | add a test, or delete the code if unreachable |
| String literal emptied in a log message | irrelevant to behavior | exclude logging from mutation |
| Change cannot alter observable behavior (`i < len` vs `i != len` in a loop) | equivalent mutant | mark ignored with a reason |
| Mutant survives because a timeout or retry masks it | tests too lenient on timing | tighten the test with fake timers |

Write a test that kills the mutant, then confirm by rerunning just that file. A new
test that passes against the mutant is not done.

Suppress deliberately, with a reason, using the tool's mechanism:

```ts
// Stryker disable next-line StringLiteral: log wording is not behavior
logger.info("discount applied");
```

```python
log.debug("cache miss %s", key)  # pragma: no mutate
```

### 6. Threshold and CI

- Run mutation on changed files in PRs (Stryker `--mutate` with the changed paths or
  incremental mode, Stryker.NET's since-branch option, PIT's SCM goal, cargo-mutants
  `--in-diff`) and on full modules nightly.
- Set `break` a few points below the current score of the module, then ratchet up. A
  repo-wide 80% target imposed on day one gets disabled within a week.
- Exclude generated code, DTOs, migrations and logging-only modules from `mutate`.
- Report the score next to line coverage; a large gap (coverage 95%, score 55%) is the
  most useful finding for the team.

## Gotchas

- Flaky tests make mutants look killed or survived at random; fix flakiness first.
- `coverageAnalysis: "off"` runs every test against every mutant; keep `perTest` unless
  tests share hidden global state, in which case fix that state.
- Mutants that hang are counted as Timeout (detected), which can inflate scores for
  code with infinite-loop-prone mutations; that is acceptable, not a test strength.
- Static initializers and module-level constants are evaluated once; Stryker can
  ignore static mutants (`ignoreStatic`) when they make runs slow.
- Do not chase 100%: equivalent mutants exist, and tests written only to kill trivial
  mutants (log text) add maintenance with no safety.

## Verification

1. Rerun the tool on the triaged scope: each mutant you addressed is now Killed or
   explicitly ignored with a reason.
2. The new tests pass on the real code and fail when the mutation is applied by hand.
3. The full test suite is still green and not noticeably slower.

## Output

```markdown
**Scope:** src/pricing (412 mutants, 3 m 40 s with incremental)
**Score:** 61% -> 84% (line coverage unchanged at 93%)
**Fixed:** 9 boundary cases (tier thresholds), 4 unasserted return values, 2 untested error paths
**Accepted:** 6 equivalent mutants (loop bounds), ignored with reasons
**Removed:** dead branch in legacyRounding() (NoCoverage, unreachable)
**CI:** Stryker on changed files in PRs, break at 75 for src/pricing
```
