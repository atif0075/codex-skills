# Metrics definitions and statistical pitfalls

## Definitions used here

| Metric | Definition in this analysis | Notes |
|---|---|---|
| MTTD (time to detect) | detected_at - opened_at | "Mean" is a misnomer; report median and p90. If no detection timestamp, MTTD is unavailable for that record, not zero. |
| MTTR (time to resolve) | resolved_at - detected_at | If detected_at is missing, fall back to resolved_at - opened_at and label it (it then includes detection time). |
| Incident rate | count per month (by factor/service/severity) | The trend over time; watch for coverage gaps at the window edges. |
| Attributable downtime | sum of durations for incidents in a category | Ranks categories by total pain, not just count. Use the impact duration if you have it, else MTTR. |
| Share | category count / total included | Always state the denominator and the severity filter. |

"MTTR" is used loosely in the industry for several different measures (to repair, resolve,
recovery, mitigate). State exactly which timestamps you used; do not compare your number to a
benchmark computed differently.

## Report distributions, not means

Incident durations are heavy-tailed: a handful of long incidents dominate a mean. Always give:

- median (p50): the typical incident,
- p90: the bad-but-not-rare case,
- max and the id: so the outlier is visible, not hidden in an average.

A category with median MTTR 35 min and p90 4 h tells a different story than its 1.2 h mean.

## Small samples

- Do not present a median/p90 for a category with fewer than roughly 5-8 incidents as a
  trend; label it low-n and report the raw incidents instead.
- A month-over-month "doubling" from 2 to 4 incidents is noise. Prefer quarter granularity or
  a wider window when volume is low.
- State n next to every metric. A rate without a denominator is not evidence.

## Coverage and survivorship

- Incidents without postmortems or without timestamps are partially invisible. Report how
  many lack factors and how many lack the timestamps each metric needs.
- If a data source started mid-window, the early months are undercounted; note it and
  consider trimming the window to the fully covered period for trend claims.

## Correlation is not cause

A service appearing in many incidents may be the symptom (everything routes through it), not
the cause. Use the contributing factors and postmortems to distinguish "payments-api is where
failures surface" from "payments-api is what fails".

## Stating expected impact (read before writing the roadmap)

Roadmap impact numbers are estimates derived from the data, and must be labeled and justified:

1. Identify the incidents sharing the factor the investment addresses (by id).
2. Of those, judge how many the investment would plausibly have prevented or shortened, and
   why (e.g. "resolved by rollback" => canary+auto-rollback would likely have caught them).
3. State the estimate as a range with its basis and the count:
   "Addresses 10-14 of the 17 config_deploy incidents (those resolved by rollback); estimate,
   not a guarantee."
4. Never convert this into a promised percentage reduction in incidents or MTTR. Future
   incidents are not the past, and the fix may introduce its own failure modes.
5. Give a leading indicator to measure after the fact (e.g. "config_deploy incident count next
   quarter"), so the estimate is testable rather than asserted.

## Re-measuring

The value of the normalized dataset and metrics.json is that you can re-run them next quarter
with the same definitions and see whether the roadmap worked. Keep both in the repo and
re-run rather than recomputing by hand.
