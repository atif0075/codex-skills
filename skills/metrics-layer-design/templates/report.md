# Metrics Layer Design - Evidence Report

Organization: <name>   Semantic layer: <MetricFlow via dbt Core / dbt Cloud SL / Cube / other> <version>
Date range of work: <start> to <end>
Prepared by: Codex with <user name> reviewing

## 1. Summary

<3-5 sentences: how many metric definitions were found, how many conflicts, which metrics
are now certified in the semantic layer, which dashboards were repointed, what remains.>

## 2. Inventory

Sources scanned: <list of repos / exports> - command: `<metric_inventory.py scan ...>`

| Measure | Count |
|---|---|
| Definitions extracted (after review) | |
| Distinct metrics (normalized) | |
| Metrics with conflicting definitions | |
| Top metrics in scope | |

Inventory file: `metrics-inventory/inventory.csv`

## 3. Conflicts and decisions

| Metric | Variants | Reference period | Values per variant | Decision record | Owner approval (link/date) |
|---|---|---|---|---|---|
| | | | | DR-001 | |

## 4. Implementation

| Metric | Semantic layer name | Type (simple/ratio/derived/cumulative/conversion or Cube measure) | Semantic model / cube | File:line |
|---|---|---|---|---|
| | | | | |

Validation output (`mf validate-configs` / `dbt sl validate` / Cube compile):

```
<paste>
```

CI job that runs validation: <path:line, link to passing run>

## 5. Data tests on underlying marts

| Semantic model | Primary key tests | Filter-dimension tests | Last run result |
|---|---|---|---|
| | | | |

## 6. Reconciliation

Command: `<metric_inventory.py reconcile ...>`

| Metric | Keys | Periods compared | Tolerance | Rows outside tolerance | Only legacy / only new | Result | Explained by |
|---|---|---|---|---|---|---|---|
| | | | | | | | |

## 7. Rollout

| Dashboard / report | Domain | Repointed on | Side-by-side period | Owner OK |
|---|---|---|---|---|
| | | | | |

Announcements of changed definitions: <links>

## 8. Catalog

Location: <link/path>   Generated from: <commit>   Metrics listed: <n> (certified <x>, draft <y>, deprecated <z>)

## 9. Open items

- <unresolved conflicts, dashboards not yet repointed, metrics pending approval>
