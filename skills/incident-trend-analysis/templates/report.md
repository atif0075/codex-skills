# Incident trend analysis: <org / team>

| Field | Value |
|---|---|
| Window | <start> to <end> |
| Sources | PagerDuty / Opsgenie / Jira / spreadsheet / docs |
| Included severities | <e.g. SEV1-3, customer-impacting> |
| Incidents included / excluded | <n> / <n> (noise, drills) |
| Duplicates merged | <n> |
| Roadmap owner | <name> |

> Numbers are computed from the team's own incident data. Contributing-factor classification
> is a reviewed judgment. Expected-impact figures on roadmap items are estimates with their
> basis stated, not guarantees.

## 1. Method and coverage

- How each source was exported and normalized (`incident_normalize.py`).
- Classification: human-labeled vs auto (reviewed) vs unknown; who reviewed.
- Coverage gaps: sources starting mid-window, months undercounted.
- Data completeness: % usable for MTTD, % for MTTR, % with factors (from `--validate`).

## 2. Metrics

Paste `metrics.md`. Key points to call out:

| Metric | Value |
|---|---|
| Total incidents | |
| Overall MTTR (median / p90) | |
| Overall MTTD (median / p90) | |
| Missing MTTR / MTTD records | |

Distributions are used throughout; mean shown only for contrast. Low-n categories are flagged.

## 3. Systemic patterns (ranked)

| # | Pattern | Metric | Incident ids | Why it matters |
|---|---|---|---|---|
| 1 | | 34% of SEV2 / median MTTR Xh / rising | P1,P2,INC-6,... | |

## 4. Reliability roadmap

For each item:

```
Problem:    <pattern + the metric and incident ids>
Investment: <concrete change>
Prevents/shortens: <which past incidents, count, and reasoning> - estimate, not a guarantee.
Effort:     <sizing>   Owner: <role>   Leading indicator: <metric to re-run next quarter>
```

| # | Investment | Targets incidents | Impact (estimate + basis) | Effort | Owner | Leading indicator |
|---|---|---|---|---|---|---|
| 1 | | | | | | |

## 5. Measurement plan

Which Phase 3 metrics to re-run next quarter to check each roadmap item worked, using the same
definitions (`incident_analyze.py metrics` on the refreshed dataset).

## 6. Limitations

- Incidents without postmortems (invisible causes): <n>.
- Estimates vs measured: which roadmap numbers are estimates and their basis.
- Classification uncertainty and low-n categories.
