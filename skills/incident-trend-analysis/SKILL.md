---
name: incident-trend-analysis
description: Mines a year (or more) of incidents and postmortems for systemic fixes - normalizes messy incident data from PagerDuty, Opsgenie, Jira or a spreadsheet into one schema, classifies each by contributing factor and affected service, computes MTTD and MTTR by category with distributions not just averages, finds repeat-offender services and recurring factors, and turns the patterns into a prioritized reliability roadmap with expected-impact ranges stated as estimates. Produces the normalized dataset, the analysis, and the roadmap. Use when asked to "find patterns in our incidents", "what keeps breaking", "analyze our postmortems", "where should we invest in reliability", "MTTR by cause", or when a team has a pile of incidents and no idea what they add up to.
license: MIT
---

# Incident Trend Analysis

Done well means: a year of incident records from wherever they live are normalized into one
consistent dataset; each incident is classified by contributing factor(s) and affected
service with an auditable rule, not vibes; MTTD and MTTR are reported by category as
distributions (median and p90, not just the mean a few outliers skew); repeat-offender
services and recurring contributing factors are named with the incidents behind them; and the
output is a prioritized reliability roadmap where every item ties to the incidents it would
prevent or shorten, with expected-impact ranges clearly labeled as estimates and their basis
shown. All numbers come from the user's data, never invented.

## Before you start

Ask for, or confirm:

- [ ] Where incidents live and read access: PagerDuty, Opsgenie, Jira/Linear, a spreadsheet,
      a folder of postmortem docs, or a mix. Exports are fine (CSV/JSON).
- [ ] The time window (12 months is typical; more if volume is low).
- [ ] What counts as an incident for this analysis (SEV1-3 only? customer-impacting only?
      page-worthy only?). Mixing alert noise with real incidents poisons the trends.
- [ ] The severity scheme and whether timestamps exist for detection and resolution (needed
      for MTTD/MTTR). If not, you can still do factor and frequency analysis.
- [ ] Who owns the reliability roadmap, so the output lands with them.

Hard stops / honesty constraints:

- This analysis is only as good as the inputs. If postmortems are sparse or contributing
  factors are missing, say so and scope the claims to what the data supports. Do not fill gaps
  with assumptions.
- Expected-impact numbers on roadmap items are estimates. Label every one as an estimate and
  state its basis (e.g. "these 9 incidents shared this factor; fixing it could have avoided
  them, roughly X of this year's SEV2 count"). Never present a projected reduction as a
  guarantee.
- Contributing-factor classification is a judgment. Make the rule explicit and auditable so a
  human can check and correct it. Blameless: classify factors and systems, never people.
- Do not copy sensitive incident content (customer names, security detail, PII) into the
  shared report. Reference incident ids; keep sensitive raw data out of the deliverable.

## Phase 1: Collect and normalize

```
- [ ] 1.1 Export incidents from each source
- [ ] 1.2 Normalize into one schema
- [ ] 1.3 Sanity-check coverage and gaps
```

Read `references/incident-schema.md` for the target schema and the field mapping from each
common source. Then normalize with the bundled tool, which maps known source formats into the
schema and flags rows missing fields needed for a given analysis.

```bash
python3 scripts/incident_normalize.py --source pagerduty --in exports/pd.json --out .inc/incidents.jsonl
python3 scripts/incident_normalize.py --source jira --in exports/jira.csv --append --out .inc/incidents.jsonl
python3 scripts/incident_normalize.py --source csv --in exports/sheet.csv --map config/map.json --append --out .inc/incidents.jsonl
python3 scripts/incident_normalize.py --validate .inc/incidents.jsonl
```

The normalized record has: id, title, opened_at, detected_at, resolved_at, severity, services
(list), contributing_factors (list, may be empty at this stage), source, and a free-text
summary. `--validate` reports how many records have the timestamps needed for MTTD/MTTR and
how many have factors, so you know what each later phase can claim.

Sanity-check: does the incident count per month look complete, or did a source only start
mid-year? Note coverage gaps; they bound the conclusions.

Exit gate: one validated dataset exists, the included-severity filter is applied, and coverage
gaps are written down.

## Phase 2: Classify contributing factors

Most trend value comes from a consistent factor taxonomy. Read
`references/contributing-factor-taxonomy.md` for the categories (e.g. config/deploy change,
capacity/scaling, dependency failure, code defect, data issue, infrastructure/cloud, expired
cert/credential, external provider, process/human factor, monitoring gap). These describe how
the system or process failed, not who.

Classify each incident. Where postmortems name a factor, use it. Where they do not, derive a
candidate factor from the summary with an explicit rule and mark it `auto` so a human reviews
it. The helper proposes factors from keyword rules you can edit:

```bash
python3 scripts/incident_analyze.py classify --in .inc/incidents.jsonl --rules config/factor-rules.json \
  --out .inc/classified.jsonl --review .inc/to-review.csv
```

An incident can have more than one factor (a deploy that hit an un-scaled dependency). Record
all that apply. Send `to-review.csv` (the auto-classified and the unclassifiable) to the team
or review it yourself against the summaries; correct the dataset. Classification accuracy is
the foundation of every later number, so do not skip the review.

Exit gate: every included incident has at least one factor or is explicitly marked "unknown",
and the auto-classified ones have been reviewed.

## Phase 3: Measure

Compute the metrics from the classified dataset. Report distributions, not just averages: one
12-hour incident drags the mean MTTR for a whole category while the median is 40 minutes.

```bash
python3 scripts/incident_analyze.py metrics --in .inc/classified.jsonl --out .inc/metrics.json --markdown .inc/metrics.md
```

It reports, overall and by factor, by service and by severity:

- count and share of incidents,
- MTTD = detected_at - opened_at (or the data's detection proxy), median and p90,
- MTTR = resolved_at - detected_at (or opened_at if no detection time), median and p90,
- time trend (incidents per month) to see if a category is growing,
- repeat offenders: services appearing in the most incidents, and factors recurring most.

Read `references/metrics-and-pitfalls.md` for exact definitions (what MTTD/MTTR measure here,
how to handle missing timestamps, why mean MTTR is misleading, and the small-sample caution).
Do not compute a median MTTR for a category with three incidents and present it as a trend;
flag low-n.

Exit gate: metrics computed with distributions; low-sample categories flagged; the monthly
trend is plotted or tabulated.

## Phase 4: Find the systemic patterns

Turn numbers into findings. Look for:

| Pattern | Signal | Example finding |
|---|---|---|
| Dominant factor | One factor is a large share of incidents or of total downtime | "Config/deploy changes caused 34% of SEV2s this year" |
| Repeat-offender service | One service in many incidents across factors | "payments-api appears in 11 incidents, 3 factors" |
| Slow-to-detect category | High MTTD for a factor | "Capacity incidents took a median 48 min to detect: a monitoring gap" |
| Slow-to-resolve category | High MTTR for a factor | "Dependency failures: median MTTR 2.1h, often waiting on a vendor" |
| Growing trend | Incidents per month rising for a factor | "Data-issue incidents doubled in H2" |
| Recurring exact cause | Same root cause in multiple postmortems | "Expired credentials caused 4 incidents; no rotation automation" |

Rank by impact: total downtime attributable (count x MTTR), customer impact, and trend
direction. A rare but long category can outweigh a frequent short one.

Each finding cites the incident ids behind it so the owner can verify.

Exit gate: a ranked list of systemic patterns, each backed by specific incident ids and a
metric.

## Phase 5: Build the roadmap

For each top pattern, propose a concrete reliability investment and tie it to the incidents it
addresses. Read `references/metrics-and-pitfalls.md` section "Stating expected impact" before
writing any number.

Roadmap item shape:

```
Problem:    Config/deploy changes caused 17 incidents (34% of SEV2), total ~14h downtime.
Investment: Progressive delivery (canary + automated rollback) for the top 3 services.
Prevents/shortens: Would have caught/limited an estimated 10-14 of the 17 (those where the
            bad change was detectable within the canary window). Basis: 10 incidents named a
            deploy as the trigger and were resolved by rollback. Estimate, not a guarantee.
Effort:     <team's sizing>   Owner: <role>   Leading indicator: deploy-related incident count.
```

Sequence by impact-to-effort and by dependency (monitoring gaps often come first, because you
cannot shorten what you cannot see). Include a measurement plan: which metric from Phase 3 to
re-run next quarter to check the item worked.

Expected-impact ranges are estimates derived from how many past incidents shared the
addressed factor and were plausibly preventable/shortenable by the investment. State the count
and the reasoning every time. Never promise a percentage reduction as fact.

Exit gate: each roadmap item names the incidents it targets, an effort and owner, a leading
indicator, and an impact range labeled as an estimate with its basis.

## Phase 6: Proof and report

Fill `templates/report.md`: coverage and method (sources, window, severity filter, how
factors were classified and reviewed), the metrics tables (distributions, by factor/service/
severity, monthly trend), the ranked systemic patterns with incident ids, and the roadmap.
Keep sensitive raw content out; reference ids. Attach the normalized dataset and the
metrics.json so the numbers are reproducible.

For the follow-up on individual recurring causes, hand off to `$root-cause-analysis`; for
improving the postmortem inputs themselves, hand off to `$postmortem-writing`.

## Pitfalls

- Garbage in: mixing alert noise with real incidents, or an inconsistent severity scheme,
  produces confident nonsense. Filter and normalize first.
- Reporting mean MTTR. One marathon incident dominates it; use median and p90.
- Treating auto-classified factors as ground truth without review.
- Small samples: a "trend" from four incidents is noise. Flag low-n and widen the window.
- Counting incidents but not downtime: a few long outages can matter more than many short
  blips. Rank by attributable time too.
- Blaming people. Classify system and process factors; "human error" is a prompt to find the
  missing guardrail, not a category to stop at.
- Presenting estimated impact as guaranteed reduction. Always label and show the basis.
- A roadmap disconnected from the data: every item must cite the incidents it addresses.
- Leaking sensitive incident detail into a widely shared report; reference ids instead.
- Survivorship: incidents without postmortems are invisible; note how many lack them.
