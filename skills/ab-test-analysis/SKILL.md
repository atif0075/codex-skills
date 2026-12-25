---
name: ab-test-analysis
description: Analyses randomised A/B and multivariate experiments correctly - sample ratio mismatch (SRM) check first, then two-proportion z-tests, Welch t-tests, delta-method ratio metrics, CUPED variance reduction, confidence intervals, power and minimum detectable effect, guardrail metrics and multiple-testing control. Use when reading out an experiment, a test result looks too good, a team wants to stop early, designing sample size for a planned test, or reviewing an experiment readout before a ship decision.
license: MIT
---

# A/B test analysis

A trustworthy readout checks the experiment's health before its result, reports the
effect as an interval rather than a p-value alone, analyses only the metrics and window
that were planned, and states the ship recommendation with the risk it carries. If the
assignment is broken, there is no result to report.

## Before computing anything

1. Find the plan: hypothesis, primary metric, guardrails, unit of randomisation (user,
   session, account), planned sample size or duration, and alpha. If none was written,
   say so in the report; post-hoc choices weaken every conclusion.
2. Confirm the analysis unit matches the randomisation unit. Randomised by user but
   analysed per session or pageview means observations are correlated and naive standard
   errors are too small; aggregate to the user, or use the delta method.
3. Read `AGENTS.md` and the data source (warehouse table, PostHog, Statsig, GrowthBook,
   Optimizely export). Use the platform's exposure table, not a reconstruction.
4. Use only users exposed to the experiment (triggered), from exposure time onward.

## Workflow

```
- [ ] 1. SRM check on assignment counts
- [ ] 2. Pre-period balance and exposure sanity (dates, platforms, duplicates across arms)
- [ ] 3. Primary metric: effect, CI, p-value at the planned horizon
- [ ] 4. Guardrails: did anything get worse beyond its threshold?
- [ ] 5. Secondary metrics and pre-registered segments, corrected for multiplicity
- [ ] 6. Practical significance vs the MDE and cost of shipping
- [ ] 7. Recommendation with caveats
```

## Step 1: sample ratio mismatch

```bash
python3 scripts/ab_stats.py srm --observed 50900 49100              # 50/50 split expected
python3 scripts/ab_stats.py srm --observed 33100 33500 33400 --expected 1 1 1
```

The script runs a chi-square goodness-of-fit test and exits 1 when p < 0.001. On SRM,
stop and investigate before reading any metric: bot filtering applied unevenly, redirects
dropping users in one arm, assignment logged after a crash-prone code path, caching,
or users counted in both arms. Report SRM as the headline finding.

Also check: users appearing in more than one arm (exclude them and report the count) and
exposure starting on the same date in all arms.

## Step 3: choose the test

| Metric | Test | Notes |
|---|---|---|
| Conversion (user converted yes/no) | Two-proportion z-test | `scripts/ab_stats.py proportions` |
| Mean per user (revenue, sessions) | Welch's t-test | Heavy tails: winsorise at p99.9 pre-registered, or bootstrap |
| Ratio of sums (CTR = clicks/views, AOV = revenue/orders) | Delta method or bootstrap by user | Denominator varies per user; a plain t-test on per-event rows is wrong |
| Count with many zeros | Welch t on per-user values | Fine at large n; bootstrap for small n |
| Time-to-event | Survival analysis | Out of scope here; ask for a statistician |

```bash
python3 scripts/ab_stats.py proportions --control 1200 50000 --treatment 1290 50100
```

The script prints both rates, absolute difference with CI, relative lift with a
delta-method CI, z and two-sided p. It uses only the standard library, so it runs in a
sandbox without installs.

For continuous metrics in Python (needs scipy, which may require an install):

```python
import numpy as np
from scipy import stats

def welch(control: np.ndarray, treatment: np.ndarray, alpha: float = 0.05):
    res = stats.ttest_ind(treatment, control, equal_var=False)
    diff = treatment.mean() - control.mean()
    se = np.sqrt(treatment.var(ddof=1) / len(treatment) + control.var(ddof=1) / len(control))
    z = stats.norm.ppf(1 - alpha / 2)
    return diff, (diff - z * se, diff + z * se), res.pvalue
```

Delta method for a ratio metric R = sum(Y)/sum(X), per user i with n users in an arm:

```python
def ratio_var(y: np.ndarray, x: np.ndarray) -> float:
    n = len(y)
    my, mx = y.mean(), x.mean()
    vy, vx = y.var(ddof=1), x.var(ddof=1)
    cov = np.cov(y, x, ddof=1)[0, 1]
    return (vy / mx**2 - 2 * my * cov / mx**3 + my**2 * vx / mx**4) / n
```

The difference between arms then has variance `ratio_var(t) + ratio_var(c)`.

### CUPED

When a pre-experiment covariate exists (same metric in the 2-4 weeks before exposure),
CUPED cuts variance, often by 20-50% for engagement metrics:

```python
theta = np.cov(y_all, x_pre_all, ddof=1)[0, 1] / x_pre_all.var(ddof=1)   # pooled across arms
y_adj = y - theta * (x_pre - x_pre_all.mean())
```

Run the same test on `y_adj`. Estimate theta on both arms pooled, and use a covariate
measured strictly before exposure, otherwise the treatment leaks into the adjustment.

## Power and duration (design time)

```bash
python3 scripts/ab_stats.py sample-size --baseline 0.04 --mde 0.05 --relative
```

- Choose the MDE from what is worth shipping, not from what the traffic allows.
- Run whole weeks (at least 1-2 full weekly cycles) to cover day-of-week effects.
- If the required sample exceeds available traffic, say so: options are a bigger MDE, a
  more sensitive metric, CUPED, or not running the test.

## Hard rules

- **No peeking.** Looking at p-values daily and stopping at the first p < 0.05 inflates
  false positives several-fold. Analyse at the planned horizon, or use a method built
  for continuous monitoring (sequential tests, always-valid p-values) that the platform
  supports. If someone stopped early, say the p-value is not valid as reported.
- **Multiple metrics and segments.** Primary metric at full alpha. For secondary metrics
  apply Holm or Benjamini-Hochberg; label unplanned segment results "exploratory".
- **Novelty and primacy.** Plot the daily treatment effect; an effect that decays over
  the first week will not persist.
- **Non-significant is not "no effect".** Report the CI: "between -0.4% and +1.1%" tells
  the reader whether a meaningful effect is ruled out.
- **Interference.** Marketplaces, social features and shared budgets break the
  independence assumption; flag it and suggest cluster or switchback designs.
- Do not give personalised investment or financial advice from revenue experiments; the
  readout is about the product decision.

## Interpretation table

| Primary result | Guardrails | Recommendation |
|---|---|---|
| CI excludes 0, effect >= MDE | All within thresholds | Ship |
| CI excludes 0, effect < MDE | Fine | Ship if cost is low; effect smaller than planned |
| CI includes 0, narrow around 0 | Fine | No meaningful effect; decide on other grounds |
| CI includes 0, wide | Any | Underpowered; extend or redesign, do not call it neutral |
| Any | A guardrail degraded beyond threshold | Do not ship without an explicit trade-off decision |
| SRM detected | - | No conclusion; fix assignment and rerun |

## Verification

- Recompute the primary metric's arm totals from raw exposure and event tables and match
  the platform's numbers within rounding; a mismatch means the metric definitions differ.
- Run an A/A comparison (or the pre-period) through the same code: it should show no
  effect in about 95% of reruns or splits.
- Confirm the analysis window and filters match the plan exactly.

## Readout template

```markdown
# Experiment: <name> (<start> to <end>, <n> days)
**Hypothesis:** <change> increases <primary metric>
**Unit:** user, 50/50, triggered on checkout page view
**Health:** SRM p = 0.41 (ok); 112 users in both arms excluded; no exposure gaps

| Metric | Control | Treatment | Diff (95% CI) | p |
|---|---|---|---|---|
| Checkout conversion (primary) | 2.400% | 2.575% | +0.17 pts (-0.02, +0.37) | 0.076 |
| Revenue per user (guardrail) | 1.82 | 1.84 | +0.02 (-0.05, +0.09) | 0.58 |

**Interpretation:** effect is positive but the CI includes zero; the test reached 65% of its planned sample.
**Recommendation:** extend to the planned 2 weeks; do not ship on this readout.
**Caveats:** novelty effect visible days 1-3; mobile segment result is exploratory (not pre-registered).
```
