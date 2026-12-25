---
name: ci-speedup
description: Cuts CI wall-clock time by measuring the critical path first, then applying the fix that matches the bottleneck - dependency and Docker layer caching, job parallelism, timing-based test sharding for pytest, Jest, Vitest and Playwright, affected-only builds with Nx, Turborepo or path filters, cancelling superseded runs, and bigger runners. Use when CI takes too long, PR feedback is slow, a test suite needs splitting across machines, caches miss, or a monorepo rebuilds everything on every change.
license: MIT
---

# CI speedup

Fast CI is measured, not guessed: you know the critical path of the slowest required run,
each change targets the biggest segment on it, and you prove the gain with before and after
numbers on the same commit. Target for PR feedback: required checks green in under 10
minutes at p50; under 5 is excellent.

## Measure before changing anything

1. Read `AGENTS.md` and the CI config to find the required checks (the ones that block merge).
2. Pull recent run durations (network, `gh` authenticated):

```bash
gh run list --workflow ci.yml --branch main --limit 20 --json databaseId,conclusion,createdAt,updatedAt
gh run view <run-id> --json jobs --jq '.jobs[] | [.name, .startedAt, .completedAt] | @tsv'
```

   On GitLab, use the pipeline's job durations in the UI or `glab ci view`.
3. Draw the critical path: queue wait, setup (checkout, toolchain, install), build, test,
   upload. Write the numbers down; this is the baseline table for the final report.
4. Find the slowest tests from JUnit XML:
   `python3 scripts/junit_timings.py reports/ --top 15 --shards 4` (offline, standard library).
   It prints the slowest tests and files and a timing-balanced split into N shards.

## Pick the fix for the bottleneck

| Bottleneck on the critical path | First fix |
|---|---|
| Queue wait before jobs start | More or bigger runners, fewer jobs per run, cancel superseded runs |
| Dependency install (`npm ci`, `pip install`) | Cache the package manager's download cache keyed on the lockfile |
| Docker build | BuildKit layer cache (`cache-from`/`cache-to`), reorder Dockerfile so deps install before source copy |
| Single long test job | Shard by timing across N parallel jobs |
| Every job rebuilds the same thing | Build once, pass artifacts, or use a remote build cache |
| Monorepo runs everything | Affected-only: Nx, Turborepo, Bazel, or path filters |
| Many short jobs each paying setup cost | Merge them; setup can exceed the work |
| Slow single tests | Fix the test (sleeps, real network, per-test DB setup) |

Change one thing at a time and re-measure; caches and sharding interact.

## Caching

- Cache the package manager store, not `node_modules`: restoring `node_modules` breaks on
  native modules and different OS images.

```yaml
- uses: actions/setup-node@v4
  with:
    node-version: 22
    cache: npm                  # keyed on package-lock.json automatically
- uses: actions/setup-python@v5
  with:
    python-version: "3.13"
    cache: pip
- uses: astral-sh/setup-uv@v6
  with:
    enable-cache: true
```

- Docker with Buildx on GitHub Actions:

```yaml
- uses: docker/build-push-action@v6
  with:
    context: .
    cache-from: type=gha
    cache-to: type=gha,mode=max
```

- Key caches on lockfiles plus OS and tool version; include a restore fallback prefix so a
  lockfile change still gets a warm partial cache.
- GitHub Actions cache is 10 GB per repo by default with LRU eviction; a dozen large caches
  evict each other and hit rate collapses. Check usage with `gh cache list --sort size_in_bytes`.
- A cache restore slower than the install it replaces is a loss. Measure both.

## Parallelism and test sharding

Shard by recorded timing, not by file count; file-count splits leave one shard running 3x
longer than the others.

| Runner | Built-in sharding |
|---|---|
| Playwright | `npx playwright test --shard=2/4`, merge with `npx playwright merge-reports` |
| Vitest | `vitest run --shard=2/4` |
| Jest | `jest --shard=2/4` (Jest 28+) |
| pytest | `pytest-xdist` (`-n auto`) within a machine; `pytest-split` with stored durations across machines |
| Go | `go test` parallelizes packages; split packages across jobs with `go list ./...` |

```yaml
jobs:
  test:
    strategy:
      fail-fast: false
      matrix:
        shard: [1, 2, 3, 4]
    steps:
      - run: npx vitest run --shard=${{ matrix.shard }}/4 --reporter=junit --outputFile=junit-${{ matrix.shard }}.xml
```

- Within one machine, use all cores first (`-n auto`, Jest workers) before adding machines;
  each extra machine pays the full setup cost.
- Stop adding shards when the setup time is more than about a third of the shard duration.
- Tests that share a database or port fail when parallelized; give each worker its own
  schema or port via the worker index (`PYTEST_XDIST_WORKER`, `VITEST_POOL_ID`).
- For a static split from timings, use the script's `--shards N --json` output to write a
  file list per shard and commit it; refresh it monthly.

## Affected-only work

| Repo shape | Tool |
|---|---|
| JS/TS monorepo, Nx | `npx nx affected -t lint test build --base=origin/main --head=HEAD` |
| JS/TS monorepo, Turborepo | `npx turbo run test --filter="...[origin/main]"` plus remote cache |
| Polyglot, large | Bazel or Pants with remote cache |
| Few independent folders | Path filters, with an always-running aggregator job for the required check |

- Affected detection needs history: `actions/checkout` with `fetch-depth: 0`, or at least
  the merge base.
- On `main`, run everything (or rely on a remote cache) so a missed dependency edge is
  caught before release.
- Required checks plus path filters strand PRs (the check never reports). Put the filter
  inside the job, or add a final job with `if: always()` that every PR runs and that
  fails when any needed job failed.

## Cheap wins

- Cancel superseded PR runs: `concurrency: { group: ci-${{ github.ref }}, cancel-in-progress: true }`
  (never on `main` or deploy workflows).
- Shallow checkout (`fetch-depth: 1`) when history is not needed.
- Skip CI for docs-only changes with filters that still satisfy required checks.
- Run lint and type-check in parallel with tests, not as a prerequisite stage.
- Bigger runners: a 4-core runner often halves test time for less than double the cost;
  check the user's billing plan before switching.
- `timeout-minutes` on every job so a hung test cannot hold a runner for 6 hours.

## Verification

- Re-run the same commit before and after (or compare 10 runs each) and report p50 and
  worst-case duration of the required checks.
- Confirm the same number of tests executed: sharding and affected-only filters can drop
  tests silently. Compare test counts in JUnit totals.
- Confirm cache hit on the second run (`cache-hit` output or log line).
- If a change does not save at least 10% on the critical path, revert it; complexity is a cost.

## Output template

```markdown
## CI speedup: <repo>
| Segment | Before | After | Change |
|---|---|---|---|
| Install | 2m40s | 35s | npm cache on lockfile |
| Test | 11m10s | 3m20s | 4 timing-balanced shards |
| Required checks p50 | 16m | 6m | |
Tests executed: 2,431 before / 2,431 after
Cost impact: <runner minutes per run before/after>
Follow-ups: <slow tests to fix, remote cache to evaluate>
```

## Gotchas

- Caching build outputs keyed only on the branch serves stale artifacts; key on source hashes.
- Parallel shards each upload coverage; merge reports or coverage thresholds fail per shard.
- `fail-fast: true` (the matrix default) cancels sibling shards and hides how many failed.
- Retrying flaky tests makes CI look faster on average and slower at p95; fix flakes
  separately (see `flaky-test-triage`).
