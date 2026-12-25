---
name: infrastructure-drift
description: Detects and reconciles drift between infrastructure as code and real cloud resources - Terraform and OpenTofu refresh-only plans with detailed exit codes, a bundled JSON plan drift report, Pulumi refresh previews, CloudFormation drift detection, Argo CD OutOfSync - and decides per change whether to revert, adopt into code, import, or ignore. Use when a plan shows unexpected changes nobody made in code, someone hot-fixed production in the console, a scheduled drift check is needed in CI, resources exist that no state file knows about, or before a risky apply on long-untouched stacks.
license: MIT
---

# Infrastructure drift

Done well means: drift is detected on a schedule rather than discovered during an
unrelated apply, every drifted attribute gets an explicit decision (revert, adopt, or
ignore with a reason), reconciliation never destroys something a person deliberately
created without asking, and the code and the cloud agree afterwards.

## Kinds of drift

| Kind | Example | Detected by |
|---|---|---|
| Attribute drift | Security group rule added in the console; instance resized | Refresh-only plan, `pulumi refresh --preview-only`, CloudFormation drift detection |
| Deleted outside IaC | Bucket removed by hand; resource in state no longer exists | Refresh shows it gone; normal plan wants to create it |
| Unmanaged resources | Resources created by hand that no state knows about | Cloud inventory compared with state (not by plan) |
| Code drift | Merged code never applied | Normal plan shows changes with no `resource_drift` |
| Cluster drift | `kubectl edit` on a GitOps-managed object | Argo CD / Flux OutOfSync status |

## Detect (Terraform / OpenTofu)

```bash
terraform init -input=false
terraform plan -refresh-only -detailed-exitcode -out=drift.tfplan -input=false -lock=false
echo "exit=$?"            # 0 no drift, 1 error, 2 drift found
terraform show -json drift.tfplan > drift.json
python3 scripts/drift_report.py drift.json            # or --markdown for a PR/issue comment
```

`tofu` takes the same flags. Running plans needs cloud credentials and network; in a
Codex sandbox, use read-only credentials and ask for approval. `-lock=false` is acceptable
only for read-only refresh-only plans that are never applied; drop it for anything else.

`scripts/drift_report.py` (standard library) reads `terraform show -json` output, lists each
drifted resource with the attributes that differ between state and reality (sensitive
values masked), then lists what a normal apply would do, flagging replacements and
deletions. Exit code 2 means drift or changes, 0 means clean, 1 means bad input.

Run a normal plan too: `terraform plan -detailed-exitcode -out=plan.tfplan`. Its
`resource_drift` shows the same outside changes, and `resource_changes` shows what apply
would do about them, usually reverting them.

## Decide per drifted attribute

| Situation | Decision | Action |
|---|---|---|
| Unauthorised or accidental change (port 22 opened, encryption turned off) | Revert | Normal apply restores code values, after user confirmation |
| Emergency hot-fix that should stay (instance resized during incident) | Adopt | Change the code to match, plan shows no changes, merge |
| Attribute legitimately managed elsewhere (ASG desired count by autoscaler, tags added by a security tool, ECS task definition revision by deploy pipeline) | Ignore | `lifecycle { ignore_changes = [desired_count] }` with a comment explaining who owns it |
| Resource deleted outside IaC and still needed | Recreate | Apply recreates it; check data loss implications first |
| Resource deleted outside IaC and not needed | Remove from code | Delete the block (or `removed` block); plan shows no create |
| Resource exists but is unmanaged | Import or document | `import` block plus code, or record it as intentionally unmanaged |

Never decide "revert" for a change you cannot explain. Find who made it first: CloudTrail
(`aws cloudtrail lookup-events --lookup-attributes AttributeKey=ResourceName,AttributeValue=<id>`),
GCP Cloud Audit Logs, or Azure Activity Log. A console change at 3 a.m. during an incident
is probably load-bearing.

`terraform apply -refresh-only` updates state to match reality without changing
infrastructure. It records the drift as accepted but leaves code disagreeing, so the next
normal plan reverts it anyway. Use it only together with a code change, or to clear
deleted-resource noise.

## Reconcile safely

```
- [ ] 1. Run refresh-only plan; generate drift report
- [ ] 2. For each drifted resource, find the actor in audit logs
- [ ] 3. Record a decision per attribute (table above) and share it with the user
- [ ] 4. Adopt: edit code; Ignore: add ignore_changes with a comment; Import: add import blocks
- [ ] 5. Normal plan: only the intended reverts remain; no replace/delete surprises
- [ ] 6. Get explicit confirmation, then apply through the usual pipeline
- [ ] 7. Re-run refresh-only plan: exit code 0
```

Applying to shared or production infrastructure is a production change: show the final
plan and wait for a clear yes. Never apply with `-auto-approve` from Codex, and never
apply a plan that replaces or deletes resources the user has not specifically approved.

Adopting unmanaged resources (Terraform 1.5+ / OpenTofu):

```hcl
import {
  to = aws_s3_bucket.reports
  id = "acme-reports-prod"
}
```

```bash
terraform plan -generate-config-out=generated.tf   # draft HCL for import blocks without resources
```

Clean up generated config (remove computed and default attributes, use variables) before
merging. State surgery beyond imports, such as `moved` blocks and `state rm`, belongs to
`$terraform-state`.

## Scheduled detection in CI

```yaml
# .github/workflows/drift.yml (excerpt)
on:
  schedule: [{ cron: "0 6 * * 1-5" }]
  workflow_dispatch: {}
permissions: { contents: read, id-token: write, issues: write }
jobs:
  drift:
    strategy:
      matrix: { stack: [network, data, app] }
    steps:
      # checkout, setup-terraform, OIDC login with a read-only role ...
      - run: terraform -chdir=stacks/${{ matrix.stack }} init -input=false
      - id: plan
        run: |
          set +e
          terraform -chdir=stacks/${{ matrix.stack }} plan -refresh-only -detailed-exitcode -out=drift.tfplan -input=false -lock=false
          echo "code=$?" >> "$GITHUB_OUTPUT"
      - if: steps.plan.outputs.code == '2'
        run: |
          terraform -chdir=stacks/${{ matrix.stack }} show -json drift.tfplan > drift.json
          # drift_report.py vendored into the repo from this skill's scripts/ folder
          python3 tools/drift_report.py drift.json --markdown > drift.md || true
          # open or update an issue with drift.md (gh issue create/edit)
      - if: steps.plan.outputs.code == '1'
        run: exit 1
```

- Use a read-only role for detection; drift jobs never apply.
- Report drift as an issue or chat alert per stack, deduplicated, with the owner.
- Managed alternatives: HCP Terraform health assessments, Spacelift, env0 and Scalr run
  scheduled drift detection. The older open-source driftctl is no longer maintained.

## Other tools

```bash
# Pulumi
pulumi refresh --preview-only --stack prod          # what changed outside Pulumi
pulumi preview --refresh --diff --stack prod         # what an update would do after refresh

# CloudFormation
aws cloudformation detect-stack-drift --stack-name app-prod
aws cloudformation describe-stack-drift-detection-status --stack-drift-detection-id <id>
aws cloudformation describe-stack-resource-drifts --stack-name app-prod \
  --stack-resource-drift-status-filters MODIFIED DELETED

# Argo CD
argocd app list -o wide | grep -v Synced
argocd app diff shop-prod
```

For GitOps, decide per app whether `selfHeal: true` (revert cluster edits automatically) is
appropriate; see `$argocd-gitops`.

## Finding unmanaged resources

Plans cannot see what state does not know. Compare an inventory with state:

```bash
terraform state list > managed.txt
terraform show -json | jq -r '.values.root_module | .. | .resources? // empty | .[] | .values.arn? // empty' | sort > managed_arns.txt
aws resourcegroupstaggingapi get-resources --query 'ResourceTagMappingList[].ResourceARN' --output text | tr '\t' '\n' | sort > cloud_arns.txt
comm -13 managed_arns.txt cloud_arns.txt      # in cloud, not in this state
```

Repeat across every state file for the account. The tagging API covers only taggable
resources; AWS Config, GCP Cloud Asset Inventory and Azure Resource Graph give fuller lists.
Tag everything IaC creates (`managed-by = terraform`, `stack = network`) via provider
`default_tags` so unmanaged resources stand out.

## Prevent drift

- Console write access limited to break-glass roles, with alerts when they are used.
- Every break-glass change gets a follow-up PR to adopt or revert it.
- `ignore_changes` only with a comment naming the external owner; review them quarterly.
- Scheduled detection on every stack, including ones nobody has touched in months.

## Report template

```markdown
**Stacks checked:** network, data, app (prod) on 2025-06-03
| Resource | Drift | Actor (audit log) | Decision |
|---|---|---|---|
| aws_security_group.web | +ingress 22/tcp from 0.0.0.0/0 | jdoe console, 05-28 | Revert (confirmed) |
| aws_db_instance.main | t3.medium -> r6g.large | incident INC-412 | Adopt in code |
| aws_ecs_service.api | desired_count 4 -> 9 | autoscaling | ignore_changes (owner: autoscaler) |
**Unmanaged:** 3 buckets (data team), import planned in PR #214
**After:** refresh-only plan exit 0; normal plan no changes
```
