# Contributing-factor taxonomy

Classify how the system or process failed, not who. An incident may have several factors;
record all that apply. Keep the taxonomy stable across the window so trends are comparable.
Blameless: there is no "human error" bucket that stops at a person; a mistake that reached
production points at a missing guardrail, which is the factor.

## Categories

| Factor key | Covers | Typical signal in a postmortem |
|---|---|---|
| config_deploy | A change (code deploy, config, feature flag, infra change) triggered it | "rolled back the deploy", "flag flip", "config pushed" |
| capacity_scaling | Ran out of a resource; failed to scale | "OOM", "connection pool exhausted", "disk full", "throttled" |
| dependency_failure | An internal dependency (DB, cache, queue, another service) failed | "DB failover", "cache down", "upstream service 5xx" |
| external_provider | A third-party/cloud provider outage or change | "cloud region", "SaaS vendor outage", "DNS provider" |
| code_defect | A latent bug surfaced (not newly deployed) | "edge case", "race condition", "null handling" |
| data_issue | Bad, missing, corrupt, or unexpected data; migration | "bad migration", "poisoned record", "schema mismatch" |
| infrastructure | Host/network/cloud infra fault below the app | "node failure", "network partition", "LB misconfig" |
| expired_cred_cert | Expired certificate, token, key, or license | "cert expired", "credential rotation", "token lapsed" |
| security | Attack, abuse, or vulnerability exploitation | "DDoS", "credential stuffing", "exploit" |
| monitoring_gap | Missing/inadequate detection or alerting (usually a secondary factor raising MTTD) | "no alert fired", "found by a customer" |
| process | Runbook missing/wrong, unclear ownership, slow escalation, change not reviewed | "no runbook", "unclear who owned it", "change skipped review" |
| unknown | Genuinely undetermined after review | postmortem inconclusive or absent |

## Using factors well

- Primary vs secondary: the trigger (e.g. config_deploy) plus what made it worse or slow
  (e.g. monitoring_gap raised MTTD; process slowed MTTR). Recording both reveals that the fix
  is sometimes detection/response, not just prevention.
- monitoring_gap and process are often the highest-leverage secondary factors: they appear
  across many primary categories and point at cross-cutting investments.
- unknown is honest and useful: a high unknown rate is itself a finding (postmortems are too
  thin to learn from) and an argument for better postmortems.

## Auto-classification rules

`incident_analyze.py classify` applies keyword rules from a JSON file to propose factors from
the summary, marking them `auto` for review. Starter rules (edit per your vocabulary):

```json
{
  "config_deploy": ["deploy", "rollback", "rolled back", "feature flag", "config push", "release"],
  "capacity_scaling": ["oom", "out of memory", "disk full", "pool exhausted", "throttl", "autoscal", "cpu", "rate limit"],
  "dependency_failure": ["database", "db failover", "cache", "redis", "kafka", "queue", "upstream", "downstream service"],
  "external_provider": ["aws", "gcp", "azure", "cloudflare", "vendor", "third party", "provider outage", "dns"],
  "code_defect": ["bug", "race condition", "null", "regression", "edge case", "exception"],
  "data_issue": ["migration", "corrupt", "bad data", "schema", "backfill", "duplicate record"],
  "infrastructure": ["node", "network", "partition", "load balancer", "kernel", "hardware"],
  "expired_cred_cert": ["certificate", "cert expired", "tls expired", "token expired", "credential", "secret rotation"],
  "security": ["ddos", "attack", "exploit", "breach", "credential stuffing", "abuse"],
  "monitoring_gap": ["no alert", "not alerted", "found by customer", "no monitoring", "missed", "silent"],
  "process": ["no runbook", "unclear owner", "escalation", "not reviewed", "manual mistake", "wrong command"]
}
```

Keyword matching is a first pass only. Always review `to-review.csv`; a word like "cache" in a
summary does not prove the cache was the factor. The point of `auto` marking is that a human
confirms before any number depends on it.

## Consistency checks

- Spot-check 10-15 classified incidents against their postmortems.
- If two reviewers would disagree on a category, tighten its definition here.
- Re-run classification after editing rules; diff the factor counts to see the effect.
