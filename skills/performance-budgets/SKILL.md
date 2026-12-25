---
name: performance-budgets
description: Sets performance budgets and enforces them as CI regression gates - quantity budgets (JS, CSS, image and font kilobytes, request counts), timing budgets (LCP, INP, TBT, API p95) and benchmark gates - with thresholds derived from current baselines, noise-tolerant comparisons, ratcheting, and a stdlib script that checks gzip sizes against budgets and a stored baseline. Use when a team wants to stop performance from regressing, asks to fail PRs that grow the bundle or slow a page, needs a budget for a new site, or wants size-limit, Lighthouse CI or benchmark checks wired into the pipeline.
license: MIT
---

# Performance budgets

A budget works when it is tied to a user-facing goal, measured the same way every time,
fails CI only on real regressions (not noise), and has an owner and a documented way to
raise it. A budget nobody enforces is a wish; one that flaps gets deleted.

## Kinds of budget

| Kind | Examples | Measured by | Gate stability |
|---|---|---|---|
| Quantity | Initial JS ≤ 170 kB gzip, CSS ≤ 50 kB, hero image ≤ 150 kB, ≤ 10 third-party requests | Build output, Lighthouse resource summary | Very stable: deterministic |
| Timing (lab) | LCP ≤ 2.5 s, TBT ≤ 200 ms, CLS ≤ 0.1 on a throttled profile | Lighthouse CI, WebPageTest | Noisy: medians and tolerance |
| Timing (field) | p75 LCP/INP/CLS in RUM, API p95 | RUM, APM | Not a PR gate: alert and review |
| Rule/score | Lighthouse performance ≥ 0.9 | Lighthouse CI | Noisy, coarse |
| Backend | Endpoint p95 ≤ 300 ms under k6 profile, benchmark time/op | Load test, benchmarks | Moderate: needs dedicated runners |

Default recommendation: gate PRs on quantity budgets (deterministic), add a small number
of lab timing assertions with headroom, and watch field metrics with alerts rather than
blocking merges on them.

## Setting the numbers

1. Start from the goal: Core Web Vitals good thresholds at p75 on mid-range mobile.
2. Translate to quantities. Rough guide for a mid-range phone on 4G: every ~100 kB of
   gzipped JS costs ~1 s of download plus parse/compile/execute time; keep initial JS
   for key routes in the low hundreds of kB at most.
3. Measure today's values (production build, median of runs).
4. Set the budget at today's value plus a small margin (3–5% for sizes, 10–15% for lab
   timings), or at the goal if already under it. Then ratchet down after each win.
5. Write each budget with: metric, scope (route/bundle/endpoint), threshold, how
   measured, owner.

## Workflow

```
- [ ] 1. Read AGENTS.md and the CI config: build command, package manager, existing checks
- [ ] 2. Pick 3-6 budgets that map to user-facing goals (key routes first)
- [ ] 3. Measure baselines with the exact command CI will run
- [ ] 4. Implement the gates (below); make failures print the offending number and the budget
- [ ] 5. Seed a deliberate regression on a branch to prove the gate fails
- [ ] 6. Document how to raise a budget (PR with justification + owner approval)
```

## Gates

### Bundle sizes (deterministic, run on every PR)

`scripts/check_budgets.py` sums gzip (or raw) sizes of files matching globs, compares to
`max_kb`, and with a baseline fails any budget that grew more than `max_growth_pct`:

```json
{
  "root": "dist",
  "budgets": [
    { "name": "initial JS", "glob": "assets/index-*.js", "max_kb": 170, "compression": "gzip" },
    { "name": "all CSS", "glob": "assets/*.css", "max_kb": 50, "compression": "gzip" },
    { "name": "fonts", "glob": "assets/*.woff2", "max_kb": 120, "compression": "none" }
  ],
  "max_growth_pct": 5
}
```

```bash
python3 scripts/check_budgets.py perf-budgets.json                          # absolute limits
python3 scripts/check_budgets.py perf-budgets.json --baseline perf-baseline.json
python3 scripts/check_budgets.py perf-budgets.json --write perf-baseline.json   # on main, after merge
```

The `root` path is relative to the config file. A glob that matches nothing fails, which
catches renamed outputs. JS ecosystems often prefer `size-limit` (`npx size-limit`) for the
same job; use whichever the repo already has. Bundle analysis itself is in
`$bundle-size-reduction`.

### Lab timings (Lighthouse CI)

Assert medians with headroom; see `$lighthouse-audits` for collection settings:

```json
"assertions": {
  "largest-contentful-paint": ["error", { "maxNumericValue": 2500, "aggregationMethod": "median" }],
  "total-blocking-time": ["error", { "maxNumericValue": 250, "aggregationMethod": "median" }],
  "cumulative-layout-shift": ["error", { "maxNumericValue": 0.1, "aggregationMethod": "median" }],
  "resource-summary:script:size": ["error", { "maxNumericValue": 400000 }]
}
```

### Backend latency and benchmarks

- Load-test gates: k6 `thresholds` such as `http_req_duration: ['p(95)<300']` fail the
  run when exceeded (`$load-testing`). Run on a dedicated, consistently sized
  environment, not shared CI runners.
- Microbenchmarks: compare against the base branch in the same job (`benchstat` for Go,
  `pytest-benchmark --benchmark-compare --benchmark-compare-fail=mean:10%`, criterion
  baselines for Rust). Absolute times across different runners are meaningless.
  Details in `$benchmark-testing`.

### Field budgets

Track p75 LCP, INP, CLS per page group and p95 API latency in RUM/APM dashboards
(`$rum-monitoring`) with alerts when the 7-day value crosses the budget. Review weekly;
do not block PRs on field data.

## Handling noise

- Deterministic metrics (bytes, request counts): exact thresholds, no retries.
- Lab timings: 3–5 runs, median, thresholds with headroom; pin Chrome/Lighthouse versions.
- Compare against the base branch measured in the same job when runner variance is high.
- If a gate fails intermittently with no code change, widen it or move it to a nightly
  job; never let people learn to re-run until green.

## Process rules

- Every budget increase is a reviewed change with a reason ("added checkout SDK, +18 kB,
  approved by perf owner"), never a silent edit in the same PR that broke it.
- Report the delta in the PR (bot comment or job summary) so reviewers see cost before
  merge, even when within budget.
- Update the stored baseline only from the main branch after merge.

## Verification

- A branch that adds a large dependency or an artificial delay makes the relevant gate
  fail with a clear message; reverting makes it pass.
- Gates have run green on main for a week without flapping.
- The budget document lists each budget, its owner and its measurement command.

## Output template

```markdown
## Performance budgets: <product>
| Budget | Scope | Threshold | Current | Gate | Owner |
|---|---|---|---|---|---|
| Initial JS | / and /product/* | 170 kB gzip | 158 kB | PR (check_budgets.py) | web-platform |
| LCP (lab, mobile) | /product/* | 2.5 s median of 5 | 2.2 s | PR (LHCI) | web-platform |
| INP (field p75) | all pages | 200 ms | 170 ms | weekly alert | product-eng |
| GET /api/search p95 | staging k6 profile | 300 ms | 240 ms | nightly | search team |
Raising a budget: PR editing perf-budgets.json with justification + owner approval
Proof: branch <name> with +60 kB dependency failed the initial JS gate
```
