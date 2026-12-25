# Normalized incident schema and source mappings

## Target schema (one JSON object per line in incidents.jsonl)

| Field | Type | Meaning | Required for |
|---|---|---|---|
| id | string | Stable unique id (prefix by source to avoid clashes, e.g. `pd:PABC123`) | everything |
| title | string | Short title | reports |
| opened_at | ISO 8601 | When the incident began / was created | frequency, MTTR fallback |
| detected_at | ISO 8601 or null | When it was detected/acknowledged | MTTD |
| resolved_at | ISO 8601 or null | When it was resolved | MTTR |
| severity | string | Normalized: SEV1/SEV2/SEV3/SEV4 (map the source's scheme) | by-severity analysis |
| services | list[string] | Affected services/components | repeat-offender |
| contributing_factors | list[string] | From the taxonomy; may be empty until Phase 2 | factor analysis |
| source | string | pagerduty / opsgenie / jira / csv / docs | audit |
| summary | string | Free text: cause, timeline notes (keep sensitive detail out of the shared report) | classification |

Timestamps: normalize all to UTC ISO 8601. If a source gives only a date, keep it but note
that MTTD/MTTR for that record is coarse.

## Severity normalization

Map the team's scheme to SEV1-4 with SEV1 most severe. Write the mapping down. If the source
uses P1-P5 or Critical/High/Medium/Low, map consistently and record it; do not silently merge
distinct levels.

## Source mappings

### PagerDuty (incidents API export / CSV)

| Target | PagerDuty field |
|---|---|
| id | `id` (prefix `pd:`) |
| title | `title` / `description` |
| opened_at | `created_at` |
| detected_at | first `acknowledged`/`triggered` log entry time, else `created_at` |
| resolved_at | `resolved_at` / last status change to resolved |
| severity | `priority.summary` (map P1->SEV1 ...) |
| services | `service.summary` (+ impacted business services if present) |
| summary | notes / linked postmortem |

### Opsgenie

| Target | Opsgenie field |
|---|---|
| id | `id` (prefix `og:`) |
| opened_at | `createdAt` |
| detected_at | `acknowledged`/ack time |
| resolved_at | `closedAt` / resolved time |
| severity | `priority` (P1-P5) |
| services | `responders`/`tags` naming services |

### Jira / Linear (incident tickets)

| Target | Jira field |
|---|---|
| id | issue key (prefix `jira:`) |
| opened_at | `created` |
| detected_at | custom field if present, else `created` |
| resolved_at | `resolutiondate` |
| severity | severity/priority field |
| services | component(s) / a service label |
| summary | description + postmortem link |

Jira detection time is often absent; MTTD may be unavailable for these. That is fine; the
validator will report it.

### Spreadsheet / CSV

Provide a `--map` JSON that maps target fields to column names, e.g.:

```json
{"id": "Incident ID", "title": "Title", "opened_at": "Started",
 "detected_at": "Detected", "resolved_at": "Resolved", "severity": "Sev",
 "services": "Service", "summary": "Summary", "services_sep": ";"}
```

`services_sep` splits a multi-value cell into the list.

### Postmortem docs (folder)

If incidents live only as documents, extract per-doc: id (filename or a header), dates, a
severity if stated, affected services, and the "contributing factors / root cause" section
into `summary`. This is manual or lightly scripted; the richer the postmortem template, the
better the classification. Improving that template is `$postmortem-writing`.

## Deduplication

The same incident may exist in PagerDuty and Jira. Dedupe by a shared id/link where present,
or by close opened_at + overlapping services + similar title. Prefer the record with better
timestamps and a postmortem. Record how many duplicates were merged.

## What to exclude

- Alert noise and auto-resolved flaps that were never real incidents (apply the agreed
  severity/impact filter).
- Test/drill incidents and game-days, unless the analysis is about response practice.
- Record the exclusion count; it is part of the method.
