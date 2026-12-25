---
name: ab-testing
description: Designs, implements and analyses A/B and multivariate experiments on websites and apps - hypothesis, primary and guardrail metrics, sample size from baseline and minimum detectable effect, deterministic assignment, exposure logging, sample ratio mismatch checks and an honest readout. Works with GrowthBook, Statsig, Optimizely, PostHog, LaunchDarkly or a home-grown flag. Use when asked to set up an experiment, size a test, decide how long to run it, check whether a result is significant, or explain why two variants show different numbers.
license: MIT
---

# A/B testing

A test is done well when the decision rule was written before launch, the sample size
came from a calculation rather than a deadline, assignment was checked for sample ratio
mismatch, and the readout reports an interval and the guardrails, not just "variant B won".

## Before writing any code

1. Read `AGENTS.md` and find what the project already uses for flags or experiments:
   `rg -n "growthbook|statsig|optimizely|posthog|launchdarkly|unleash|getFeatureFlag|useFeatureIsOn" -g '!node_modules'`.
   Reuse it. A second experimentation system in one product creates conflicting assignments.
2. Find where the primary metric is already tracked (analytics events, a warehouse table).
   If the metric is not logged today, the first task is instrumentation, not the test.
3. Ask for, or estimate from data, the baseline rate and the daily eligible traffic of the
   page or flow under test. Without both, no duration can be promised.

## Write the experiment brief first

```markdown
## Experiment: <short-slug>   (flag key: exp_<slug>_<yyyymm>)
**Hypothesis:** Because <evidence>, changing <element> for <audience> will increase
<primary metric> by at least <MDE>.
**Primary metric:** <one metric, unit = user, e.g. checkout completion per assigned user>
**Guardrails:** <metrics that must not drop: revenue per user, refund rate, page errors, LCP>
**Secondary (exploratory only):** <...>
**Audience and trigger:** <who is eligible; the event that counts as exposure>
**Split:** 50/50   **Alpha:** 0.05 two-sided   **Power:** 0.8
**Sample size:** <n per arm> -> <days> (whole weeks)
**Decision rule:** ship if primary CI excludes 0 and no guardrail degrades beyond <x>;
otherwise keep control. Inconclusive = keep control and log the learning.
```

One primary metric. Every extra metric read as "the" result raises the false-positive rate.

## Sample size and duration

Use the bundled calculator (standard library only, works offline):

```bash
python3 scripts/ab_calc.py size --baseline 0.042 --mde 0.10 --daily 6000
python3 scripts/ab_calc.py size --baseline 0.042 --mde 0.005 --absolute --arms 3
```

- `--mde` is relative by default (0.10 = a 10% lift on the baseline).
- With more than two arms it applies a Bonferroni correction across treatment-vs-control
  comparisons, so each extra arm costs traffic.
- It rounds duration up to whole weeks to cover weekday and weekend behaviour.

| Situation | Decision |
|---|---|
| Required duration > 6-8 weeks | Raise the MDE, pick a higher-traffic page, or use a metric closer to the change (click-through instead of revenue) |
| Duration < 7 days | Still run 7 days minimum; weekly cycles bias shorter tests |
| Baseline under 1% and low traffic | Do not A/B test; ship behind a flag and monitor, or run qualitative research |
| Need to stop early when results are clear | Use a sequential method your platform supports (GrowthBook and Statsig both offer sequential testing) and decide that before launch |

## Assignment and exposure

Assignment must be deterministic per unit and logged at the moment the user actually sees
the difference.

```ts
// Deterministic bucketing when no platform SDK exists (Node 20+).
import { createHash } from "node:crypto";

export function bucket(experimentKey: string, unitId: string, weights = [0.5, 0.5]): number {
  const h = createHash("sha256").update(`${experimentKey}:${unitId}`).digest();
  const x = h.readUInt32BE(0) / 2 ** 32; // uniform in [0, 1)
  let acc = 0;
  for (let i = 0; i < weights.length; i++) {
    acc += weights[i];
    if (x < acc) return i;
  }
  return weights.length - 1;
}
```

Rules:

- **Unit:** user ID when logged in, a first-party stable ID otherwise. Session IDs inflate
  sample size and break independence for anything with repeat visits.
- **Salt with the experiment key** so users are not in the same bucket in every test.
- **Exposure event** fires when the variant renders, not when the flag is evaluated on the
  server for every request. Analyse only exposed users (triggered analysis).
- **Server-side or edge assignment** for above-the-fold changes. Client-side swaps cause
  flicker, which is itself a treatment and biases results.
- **Never change weights mid-test** (e.g. 10/90 to 50/50) without restarting; time-varying
  ratios confound the comparison (Simpson's paradox).
- Keep assignment stable across devices only if the unit is a login ID; say so in the brief.

GrowthBook example (React SDK, current API):

```tsx
import { useFeatureValue } from "@growthbook/growthbook-react";

export function PricingCta() {
  const variant = useFeatureValue("exp_pricing_cta_202610", "control");
  return variant === "annual_first" ? <AnnualFirstCta /> : <DefaultCta />;
}
```

Wire the SDK's `trackingCallback` to send `experiment_viewed` with experiment and variation
IDs to the analytics tool; without it there is no exposure data to analyse. Installing an
SDK needs network; in a sandbox with network off, ask for approval before `npm install`.

## While the test runs

- Check sample ratio mismatch on day 1-2 and again at the end:

```bash
python3 scripts/ab_calc.py srm 50211 48302            # 50/50 planned
python3 scripts/ab_calc.py srm 33000 33500 16700 --ratios 2 2 1
```

  p < 0.001 means assignment or logging is broken (bots filtered on one side, redirects
  losing users, a crash in one variant). Stop, fix, restart. Never analyse an SRM test.
- Watch guardrails (errors, latency, refunds) daily; a broken variant is stopped
  regardless of the primary metric.
- Do not peek at the primary metric to decide when to stop on a fixed-horizon test. Ten
  peeks at alpha 0.05 push the real false-positive rate well above 20%.

## Analysis

```bash
python3 scripts/ab_calc.py result 1210 25000 1325 25100   # conv_A n_A conv_B n_B
```

| Metric type | Method |
|---|---|
| Conversion (binary per user) | Two-proportion z-test (the script), or the platform's engine |
| Revenue / continuous per user | Welch's t-test on per-user values; cap or winsorise extreme outliers at a pre-set percentile |
| Ratio metrics (clicks per session) | Delta method; naive per-session tests understate variance |
| Pre-period data available | CUPED variance reduction (Statsig, GrowthBook, Eppo support it) |

Interpreting:

- Report the absolute and relative effect with a confidence interval. "+9% (CI +1% to +17%)"
  tells a stakeholder far more than "p = 0.025".
- Significant but tiny lift with a CI touching zero-ish values: the true effect may be
  small; weigh against maintenance cost.
- Not significant does not mean "no effect"; it means the test could not detect one
  of the size planned.
- Segment cuts (device, country, new vs returning) are exploratory. A "winning segment"
  found after the fact needs its own follow-up test.
- Novelty and primacy effects: compare week 1 against week 2+ for UI changes users notice.

## Gotchas

- Bots and internal traffic in one arm only (e.g. a variant page that a crawler fetches)
  create SRM. Filter by the same rule on both arms.
- Redirect tests (split URL) lose users on the redirect and leak through caches; prefer
  rendering both variants at the same URL.
- Caching: a CDN caching the first variant it saw serves everyone the same page. Vary the
  cache key on the bucket cookie or assign at the edge.
- Overlapping experiments on the same surface interact. Use mutually exclusive layers or
  namespaces for tests touching the same element.
- Ending a test does not remove its code. Ship the winner, delete the flag and the losing
  branch in the same PR (see `feature-flags` for cleanup).

## Shipping

Turning a winner on for 100% of production traffic is a production change: show the
readout and get explicit user confirmation before changing rollout in the platform or
merging the cleanup PR.

## Verification

- Run the SRM check on final counts; p >= 0.001.
- Confirm exposure counts in analytics match assignment counts within a few percent.
- Recompute the primary metric from raw events (SQL or export) and compare with the
  platform's number; a mismatch means the metric definition differs.

## Readout template

```markdown
## Result: exp_pricing_cta_202610 (ran 2026-09-01 to 2026-09-15, 14 days)
**Decision:** ship B | keep control | inconclusive (keep control)
**Primary:** checkout completion 4.84% -> 5.28%, +9.1% relative (95% CI +1.1% to +17.0%), p = 0.025
**Guardrails:** revenue/user +2.0% (CI -3% to +7%); refund rate flat; JS errors flat
**Sample:** 25,000 / 25,100 exposed; SRM p = 0.64
**Caveats:** mobile drove most of the lift (exploratory, not powered)
**Next:** remove flag and control branch; follow-up test on mobile-only copy
```
