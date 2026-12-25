---
name: slo-error-budgets
description: Defines service level indicators and objectives from user journeys, computes error budgets, and implements multiwindow multi-burn-rate alerts and budget policies in Prometheus (or Sloth, Pyrra, OpenSLO, Datadog and Grafana SLOs), with a bundled script that prints budget arithmetic and generates recording and alerting rules. Use when asked to set SLOs, choose SLIs, replace threshold alerts with burn-rate alerts, report error budget status, or decide whether to freeze releases.
license: MIT
---

# SLOs and error budgets

Done well means: each SLO measures something a user would notice, the target is one
the team has agreed to defend (not 100%), budget consumption is visible, and alerts fire
on burn rate so fast outages page within minutes while slow leaks open tickets.

## Inspect first

1. Read `AGENTS.md` and existing alert rules, dashboards and any SLO definitions
   (`rg -n "slo|error_budget|burn" --glob '*.{yml,yaml,json,jsonnet}'`).
2. Identify the critical user journeys: log in, search, checkout, API write. Two to five
   per service is plenty.
3. Find which data can express good/total events: load balancer or gateway metrics,
   service histograms, synthetic checks, queue processing metrics.
4. Ask for or estimate current performance over the last 30 days before choosing a target.

## Choose SLIs

| Journey type | SLI (good events / valid events) | Source |
|---|---|---|
| Request/response API | Non-5xx responses / all responses (exclude 4xx caused by clients) | Gateway or service counters |
| Latency-sensitive | Requests faster than threshold / all requests | Histogram bucket at the threshold |
| Pipeline / batch | Records processed within freshness target / all records | Job metrics, watermark timestamps |
| Async jobs | Jobs completed successfully within N minutes / jobs enqueued | Queue and worker counters |
| Browser experience | Page loads with LCP <= 2.5 s / all page loads | RUM |

Rules:

- Measure as close to the user as possible (edge > service > database).
- Use ratios of events, not "minutes the dashboard was green"; event-based SLIs weigh
  busy hours correctly.
- Latency SLIs need a histogram bucket exactly at the threshold (`le="0.3"` for 300 ms).
- Decide and document what is excluded: health checks, internal synthetic traffic,
  client errors, rate-limited abusive traffic.

## Choose targets

| Target | Budget per 30 days | Implication |
|---|---|---|
| 99% | 7.2 h | Manual recovery is fine |
| 99.5% | 3.6 h | On-call within an hour |
| 99.9% | 43.2 min | Paging, fast rollback, no single points of failure |
| 99.95% | 21.6 min | Automated rollback and multi-zone |
| 99.99% | 4.3 min | Multi-region, automated failover; expensive |

Start slightly below current measured performance, never above what dependencies can
deliver (a service cannot be more available than its database without redundancy).
Use a rolling 28 or 30-day window. Calculate exact numbers:

```bash
python3 scripts/burn_rate.py --target 99.9 --window-days 30
```

## Burn-rate alerts

Burn rate = observed error ratio / allowed error ratio. A burn rate of 1 spends exactly
the whole budget over the window. Use the multiwindow, multi-burn-rate policy:

| Severity | Long window | Short window | Burn rate | Budget spent when it fires |
|---|---|---|---|---|
| page | 1 h | 5 m | 14.4 | 2% |
| page | 6 h | 30 m | 6 | 5% |
| ticket | 3 d | 6 h | 1 | 10% |

The long window proves the burn is significant; the short window makes the alert reset
quickly once the problem is fixed. Generate recording and alerting rules:

```bash
python3 scripts/burn_rate.py --target 99.9 --name checkout_availability \
  --errors 'sum(rate(http_requests_total{service="checkout",code=~"5.."}[{w}]))' \
  --total  'sum(rate(http_requests_total{service="checkout"}[{w}]))' > rules/slo-checkout.yml
```

For a latency SLI, express bad events as total minus fast:

```text
--errors 'sum(rate(http_request_duration_seconds_count{service="checkout"}[{w}])) - sum(rate(http_request_duration_seconds_bucket{service="checkout",le="0.3"}[{w}]))'
--total  'sum(rate(http_request_duration_seconds_count{service="checkout"}[{w}]))'
```

Then fill in `runbook_url` and lint with `promtool check rules`. Recording 3-day rate
windows over raw counters is expensive at high cardinality; aggregate away instance
labels first or record a 5 m ratio and average it (Sloth and Pyrra do this for you).

## Tool choice

| Situation | Use |
|---|---|
| Plain Prometheus, few SLOs | The script above, rules in the repo |
| Many SLOs, Prometheus | Sloth (generates rules from a spec) or Pyrra (Kubernetes CRDs plus UI) |
| Vendor-neutral spec needed | OpenSLO YAML, converted by a tool that supports it |
| Datadog | Metric-based SLOs plus burn-rate monitors (Terraform `datadog_service_level_objective`) |
| Grafana Cloud | Grafana SLO, which generates recording rules and alerts |

## Error budget policy

An SLO without a policy is a dashboard. Write a short policy and get the service owner
and product owner to agree to it:

```markdown
## Error budget policy: <service>
- SLOs: <list with SLI definition, target, window>
- Budget remaining > 0: ship normally.
- Budget exhausted in the current window: freeze non-critical feature releases; next
  sprint priority goes to the top reliability items from recent postmortems.
- A single incident consumed > 20% of budget: mandatory postmortem with action items.
- Exceptions: security fixes and changes that improve reliability always ship.
- Review: SLO targets revisited every quarter against user feedback and cost.
- Owners: <service owner>, <product owner>. Escalation: <director>.
```

Codex can draft this, but release freezes are an organisational decision; present it
for the humans to adopt rather than enforcing it in CI unilaterally.

## Workflow

- [ ] List journeys and pick one SLI each
- [ ] Measure the last 30 days of the SLI
- [ ] Propose targets with budget minutes, agree with owners
- [ ] Generate recording and burn-rate rules; add runbooks
- [ ] Add a budget panel: remaining budget %, burn rate, SLI over window
- [ ] Remove threshold alerts the burn-rate alerts make redundant
- [ ] Draft the error budget policy

## Verification

- `promtool check rules` and a `promtool test rules` case where errors at 2% for an hour
  trigger the 1 h page and 0.05% for a day does not.
- Backtest: run the long-window expressions over the last 90 days and check they would
  have fired for known incidents.
- Budget panel query: `1 - (avg_over_time(slo:<name>:error_ratio_rate5m[30d]) / <allowed ratio>)`
  (an unweighted average; fine at steady traffic, use summed counters if traffic is very
  uneven). Check it against the script's arithmetic for a known bad day.

## Output

A table per service: journey, SLI definition (good/valid query), target, window, budget
in minutes, current 30-day performance, alert rules file, dashboard link, policy link.

## Gotchas

- Low-traffic services make ratios noisy; a handful of errors burns a day of budget.
  Add synthetic traffic or use longer windows, and require a minimum event count.
- Excluding too much (all 4xx, all timeouts "caused by clients") makes the SLO look
  great while users suffer.
- A 100% target leaves no budget and no room to deploy; nobody will defend it.
- Counter resets and missing scrapes make long-window rates drift; prefer recording
  rules and check `up` for the source.
