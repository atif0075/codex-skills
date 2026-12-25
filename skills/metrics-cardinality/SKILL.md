---
name: metrics-cardinality
description: Finds and fixes metric cardinality explosions and their cost - measuring active series with the Prometheus TSDB status API and a bundled report script, tracing the offending labels back to code, then dropping, aggregating or relabeling them with metric_relabel_configs, OpenTelemetry views, scrape limits, recording rules or vendor controls such as Datadog Metrics without Limits. Use when Prometheus memory or Mimir/Grafana Cloud/Datadog metric bills grow, when queries time out on high-series metrics, or when reviewing new metrics for unbounded labels.
license: MIT
---

# Metrics cardinality and cost

Done well means: you know how many active series each metric and label contributes,
every label has a bounded value set with a reason to exist, the worst offenders are
fixed at the source, and guardrails stop the next explosion before it reaches storage
or the bill.

## Why it matters

Series count = product of distinct values of each label on a metric, per target. A
histogram with 12 buckets, 50 routes, 5 methods, 6 status codes on 40 pods is
12 x 50 x 5 x 6 x 40 = 720,000 series for one metric. Each active series costs memory
(a few KB in the Prometheus head block), index space, query time, and in hosted
products, money per series or per sample.

## Measure first

```bash
# server-wide view (needs network to Prometheus)
curl -s 'http://prometheus:9090/api/v1/status/tsdb?limit=30' > tsdb.json
python3 scripts/cardinality_report.py tsdb.json --max-series 50000

# one target's exposition, to see label values
curl -s http://checkout:8080/metrics > metrics.txt
python3 scripts/cardinality_report.py metrics.txt --max-series 2000
```

The script (standard library) ranks metrics by series, shows distinct values per label,
and flags labels whose values look unbounded: UUIDs, long hex IDs, IP addresses, emails,
numeric IDs in paths. It exits 1 when something is over budget or suspicious.

PromQL equivalents (expensive; run in off-peak or against a narrow job):

```promql
topk(20, count by (__name__) ({job="checkout"}))
count(count by (route) (http_requests_total{job="checkout"}))
sum(scrape_series_added) by (job)          # churn: new series per scrape
prometheus_tsdb_head_series                 # total active series
```

High churn (many new series per scrape, from pod names, build IDs or short-lived
label values) is as damaging as high steady-state count; check `scrape_series_added`.

For Mimir or Grafana Cloud, use the cardinality management dashboards or the
`/api/v1/cardinality/label_names` endpoint; for Datadog, the Metrics Summary sorted by
distinct tag values.

## Trace offenders to code

```bash
rg -n '"user_id"|"request_id"|"path"|"url"|"email"|"tenant"' --type-add 'src:*.{go,py,js,ts,java,kt,rb}' -t src | rg -i 'label|tag|attribute|metric'
rg -n "http_requests_total|<metric_name>" -g '!**/node_modules/**'
```

Common sources: raw URL path instead of route template, user or tenant ID as a label,
error message strings, full SQL as a label, pod or container IDs on application metrics
that the scraper already adds, histogram buckets multiplied by every other label, and
auto-instrumentation attributes (`http.url`, `net.peer.port`) exported as metric labels.

## Fix decision table

| Finding | Fix | Where |
|---|---|---|
| Raw path / URL label | Use the route template; bucket unknown routes to `other` | App code |
| User, request, trace, session IDs | Remove the label; use logs or traces (exemplars) for per-request detail | App code |
| Tenant ID needed for billing or SLOs | Keep only for top-N tenants, rest as `other`; or move to a dedicated low-frequency metric | App code |
| Error message label | Map to a small `error_type` enum | App code |
| Histogram too wide | Fewer buckets, fewer labels on the histogram than on the counter, or native histograms | App code / client config |
| Label nobody queries | `labeldrop` at scrape, then remove in code | Scrape config |
| Whole metric unused | `drop` by `__name__` at scrape | Scrape config |
| OTel SDK attributes on metrics | Views with an attribute allow-list | SDK or Collector |
| Only aggregated form is queried | Recording rule for the aggregate; drop the raw series if downstream allows | Prometheus / Mimir |
| Datadog custom metric tags | Metrics without Limits: keep queried tags only | Datadog |

Fix at the source when you own the code; scrape-time drops are guardrails and quick
mitigations, and they still cost the target CPU to expose.

## Scrape-time controls

```yaml
- job_name: checkout
  sample_limit: 20000              # scrape fails (target down) if exceeded: a hard guardrail
  label_limit: 30
  label_value_length_limit: 200
  metric_relabel_configs:
    - source_labels: [__name__]
      regex: "go_gc_.*|process_.*_bytes_debug"
      action: drop
    - regex: "user_id|session_id"
      action: labeldrop
    - source_labels: [__name__, route]
      regex: "http_requests_total;/api/v1/orders/[0-9]+"
      target_label: route
      replacement: "/api/v1/orders/:id"
```

`labeldrop` can make two series identical, which causes duplicate-sample errors; only
drop labels that do not distinguish otherwise-identical series, or aggregate instead.
Setting `sample_limit` makes the whole scrape fail when exceeded, so alert on
`prometheus_target_scrapes_exceeded_sample_limit_total` and size it with headroom.

## OpenTelemetry views

Keep only bounded attributes on an instrument (Python SDK example):

```python
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.view import View

provider = MeterProvider(views=[
    View(instrument_name="http.server.request.duration",
         attribute_keys={"http.request.method", "http.route", "http.response.status_code"}),
])
```

In a Collector, the `transform` or `attributes` processor can delete attributes on
metrics before export, and the `filter` processor can drop whole metrics.

## Guardrails

- [ ] Per-job `sample_limit` and `label_value_length_limit`
- [ ] Alert on total head series growth (> 20% week over week) and on churn
- [ ] Code review rule: every new metric lists its labels and expected value counts
- [ ] Lint in CI: run `cardinality_report.py` against the service's `/metrics` in an integration test and fail on suspicious labels
- [ ] Per-tenant limits in Mimir/Cortex (`max_global_series_per_user`) if multi-tenant

## Verification

- Re-run the TSDB status report after the change; the target metric's series count
  drops by the expected factor and `prometheus_tsdb_head_series` falls after head
  compaction (up to a few hours).
- Every dashboard and alert using the metric still returns data: search them for the
  metric name and the dropped labels before deploying the drop.
- For hosted vendors, check the usage page a day later; billing lags.

## Output

A table: metric, series before, offending labels and value counts, fix applied, series
after, dashboards or alerts touched. Include the guardrails added.

## Gotchas

- Dropping a label that a dashboard groups by silently breaks that panel; grep
  dashboards and rules first.
- Exemplars are the right place for trace IDs; labels are not.
- Short-lived pods multiply series through `pod` and `instance` labels over time even if
  the count at any moment looks fine; look at series created per day, not just active.
- Kubernetes `kube-state-metrics` with all labels and annotations allow-listed is a
  frequent hidden explosion; restrict `--metric-labels-allowlist`.
