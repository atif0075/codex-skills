---
name: cloud-finops
description: Sets up cloud cost management across AWS, Google Cloud and Azure - billing exports in the FOCUS format, a tagging and labeling policy with enforcement, showback by team and environment, budgets and anomaly alerts, unit cost metrics, commitment planning for Savings Plans, reservations and committed use discounts, and Infracost checks on infrastructure PRs. Use when nobody knows who owns the cloud bill, spend jumped unexpectedly, tags are missing, finance asks for cost per customer, or someone proposes buying commitments.
license: MIT
---

# Cloud FinOps

Cost work is done when every dollar has an owner, spend surprises are caught within a day
instead of at the month-end invoice, teams see a unit cost they can act on, and
commitments are bought from measured baselines, not hopes. Visibility comes first;
cutting without allocation just moves the argument.

This skill covers the operating model across providers. For hands-on AWS savings (rightsizing,
storage classes, NAT and egress fixes) hand off to aws-cost-optimization.

## Inspect first

1. Read `AGENTS.md` and the IaC (Terraform, Pulumi, CDK, Bicep) to see whether tags or
   labels are applied centrally (`default_tags`, stack tags) or per resource.
2. Find what billing data exists: AWS Data Exports (CUR 2.0 or FOCUS), GCP billing export
   to BigQuery, Azure Cost Management exports. Most queries need network and billing
   read permissions; ask the user for an exported CSV if you cannot reach the console.
3. Ask for the account or project structure (AWS Organizations OUs, GCP folders, Azure
   management groups) since it is the cheapest allocation dimension.
4. Never purchase commitments, change budgets that trigger automated actions, or delete
   resources on your own. Those require explicit user approval.

## Maturity checklist

- [ ] Billing export enabled to a queryable store, ideally in FOCUS columns
- [ ] Account/project structure maps to teams or products
- [ ] Tag policy written, applied by IaC defaults, enforced in CI and by provider policy
- [ ] Untagged spend under 10% of total, tracked weekly
- [ ] Budgets per account/team with alerts at 50/80/100% of forecast
- [ ] Anomaly detection on, routed to the owning team's channel
- [ ] Monthly showback report per team with trend and top movers
- [ ] One unit metric per product (cost per active customer, per 1k requests, per GB processed)
- [ ] Commitment coverage and utilization reviewed monthly
- [ ] Infracost (or similar) comments cost deltas on infrastructure PRs

## Tagging policy

Keep it small. Four required keys beat twelve that nobody fills in.

| Key | Example | Purpose |
|---|---|---|
| `owner` | `team-payments` | Who gets the alert and the bill |
| `env` | `prod`, `staging`, `dev` | Separate production from waste candidates |
| `service` | `checkout-api` | Product or component |
| `cost-center` | `cc-1042` | Finance mapping |

Rules:

- Lowercase keys and values with hyphens. GCP labels allow only lowercase, digits, `-`
  and `_`, so a cross-cloud policy should follow GCP's stricter rules.
- Apply tags centrally: Terraform AWS provider `default_tags`, Pulumi stack
  transformations, Bicep parameters passed to every module.
- AWS user-defined cost allocation tags must be activated in the Billing console before
  they appear in cost data, and they are not retroactive. Activate them on day one.
- Some costs can never be tagged (support plans, some data transfer, marketplace fees).
  Allocate them by a documented rule (proportional to tagged spend) instead of chasing them.

```hcl
provider "aws" {
  region = "us-east-1"
  default_tags {
    tags = { owner = var.owner, env = var.env, service = var.service, "cost-center" = var.cost_center }
  }
}
```

Enforce in layers: CI lint on IaC (tflint rules, OPA or Checkov policies), AWS Tag
Policies or Azure Policy `require tag` for creation-time checks, and the coverage report
below for anything that slipped through.

## Measuring tag coverage

```bash
python3 scripts/tag_coverage.py focus_export.csv --required owner,env,service --max-untagged 10
```

It reads FOCUS exports (JSON `Tags` column, `EffectiveCost`, `ServiceName`) by default;
for legacy exports map tag columns with `--tag-column owner=resource_tags_user_owner`
and `--cost-col`. It prints the untagged share per key and the services contributing most
untagged cost, and exits 1 when the share exceeds `--max-untagged`, so it can gate a
weekly job.

## Budgets and anomalies

| Provider | Budgets | Anomalies |
|---|---|---|
| AWS | AWS Budgets (cost, usage, coverage, utilization), alerts by email or SNS | Cost Anomaly Detection monitors per service, account or tag |
| Google Cloud | Billing budgets with threshold rules and Pub/Sub notifications | Cost anomaly detection in Billing |
| Azure | Cost Management budgets with action groups | Cost Management anomaly alerts |

Budgets alert; they do not cap spend. A hard stop requires automation (for example a
Pub/Sub-triggered function that disables billing on a sandbox project), which is
destructive and must be scoped to non-production with explicit approval.

Alert on forecasted spend as well as actual so you get warned mid-month.

## Unit economics

Pick one metric per product that engineering can influence:

```text
cost per 1k API requests = (allocated service cost for the month) / (requests / 1000)
cost per active customer = (product cost incl. shared allocation) / (monthly active customers)
```

Report the trend, not the absolute. A rising total with falling unit cost is healthy
growth; a flat total with rising unit cost is a regression.

## Commitments

| Instrument | Flexibility | Use for |
|---|---|---|
| AWS Compute Savings Plans | Any region, instance family, Fargate, Lambda | Default for steady compute |
| AWS EC2 Instance Savings Plans / RIs | Locked to family and region | Very stable, known fleets |
| AWS RDS / ElastiCache / OpenSearch RIs | Engine and family specific | Databases that will not change soon |
| GCP committed use discounts (resource-based or spend-based) | Region and resource type, or service spend | Steady Compute Engine, Cloud SQL, Cloud Run |
| Azure reservations / Azure savings plan for compute | Specific SKU vs flexible compute | Same split as AWS |

Procedure:

1. Measure the baseline: the lowest hourly on-demand spend over the last 30 to 90 days,
   after rightsizing. Commit to cover the floor, not the average.
2. Target roughly 70 to 85% coverage of steady compute; leave the rest on-demand for
   change.
3. Prefer 1-year no-upfront terms unless the workload is certain for 3 years.
4. Track utilization monthly; under 95% means you over-committed.
5. Present the purchase as a recommendation with numbers. The user or finance buys it.
   Never execute a purchase.

## PR-time cost checks

```bash
infracost breakdown --path . --format json --out-file /tmp/base.json
infracost diff --path . --compare-to /tmp/base.json
```

Infracost needs an API key and network for pricing data. Post the diff as a PR comment so
reviewers see "+$410/month" next to the change that causes it.

## Verification

- [ ] Coverage script run on the latest export; untagged share and top offenders recorded.
- [ ] Budget and anomaly alerts fire to a real channel (send a test notification).
- [ ] Showback totals reconcile with the invoice within a small tolerance after
      allocating untaggable costs.
- [ ] Commitment recommendations cite baseline, coverage and break-even.

## Output: monthly cost report

```markdown
## Cloud cost report: <month>
- Total: $X (vs last month +/-Y%, vs budget Z%)
- Untagged share: N% (target < 10%); top untagged: <service, $>
- By team: table of owner, cost, change, top driver
- Unit cost: <metric> = $A (trend)
- Anomalies: <date, service, $ impact, cause, owner, status>
- Commitments: coverage C%, utilization U%, expiring in next 90 days
- Actions: <owner, action, expected monthly saving>
```

## Gotchas

- Comparing unblended cost month to month hides commitment effects; use amortized or
  FOCUS `EffectiveCost` for allocation and showback.
- Shared clusters (Kubernetes) need in-cluster allocation (OpenCost or Kubecost) by
  namespace or label; cloud tags stop at the node.
- Data transfer is usually the least visible line and the hardest to tag; break it down
  by usage type before blaming a team.
- Deleting "idle" resources found in cost data needs owner confirmation; a zero-traffic
  resource may be a disaster recovery standby.
