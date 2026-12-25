---
name: terraform-state
description: Manages Terraform state safely - remote backends with locking (S3 use_lockfile, GCS, azurerm, HCP Terraform), backend migration, config-driven import blocks with generated config, moved and removed blocks, refresh-only plans for drift, stuck lock recovery, and state surgery with state mv, rm, pull and push behind a verified backup. Use when bringing existing cloud resources under Terraform, moving resources between modules or state files, splitting a large state, fixing a stuck lock, recovering from a bad apply, or migrating backends.
license: MIT
---

# Terraform state

State is the only record mapping your code to real infrastructure. Every operation here
must end with a plan that shows exactly the intended changes (usually none), with a
backup taken before anything touched state. Prefer declarative blocks (`import`,
`moved`, `removed`) that go through plan and review over imperative `terraform state`
commands.

## Ground rules

- Back up before any state change: `terraform state pull > backup-$(date +%Y%m%d%H%M%S).tfstate`.
  Check the file is non-empty JSON with the expected `serial` and resource count. Store it
  outside the repo: state contains secrets in plain text.
- Never commit `.tfstate` files or paste state contents into chat or tickets.
- Every `apply`, `state rm`, `state mv`, `state push`, `force-unlock` and backend migration
  needs the user's explicit confirmation, after they have seen the plan or the exact command.
- One operator at a time. Tell the user to pause CI pipelines that apply this
  configuration during surgery.
- Read `AGENTS.md` for wrapper scripts (Terragrunt, Atlantis, Spacelift, Makefiles); if
  state is managed through one, use it rather than raw commands.

All of this needs backend credentials and network. Codex should prepare commands and
blocks, run read-only ones when access exists, and leave mutating steps to confirmation.

## Remote backend with locking

```hcl
terraform {
  backend "s3" {
    bucket       = "acme-tfstate-prod"
    key          = "network/terraform.tfstate"
    region       = "eu-west-1"
    encrypt      = true
    use_lockfile = true      # S3-native lock file, Terraform 1.10+; dynamodb_table is deprecated
  }
}
```

| Backend | Locking | Notes |
|---|---|---|
| S3 | `use_lockfile = true` (1.10+), or legacy DynamoDB table | Enable bucket versioning; block public access; restrict IAM to the CI role |
| GCS | Built in | Enable object versioning |
| azurerm | Blob lease, built in | Use Entra ID auth instead of storage keys where possible |
| HCP Terraform / Terraform Enterprise | Built in, plus run history | `cloud {}` block instead of `backend` |
| local | File lock only | Never for shared infrastructure |

Backend blocks cannot reference variables; pass per-environment values with
`terraform init -backend-config=env/prod.s3.tfbackend`.

## Decision table

| Goal | Use | Minimum version |
|---|---|---|
| Bring an existing resource under management | `import` block, plus `-generate-config-out` for a draft | 1.5 (for_each in import: 1.7) |
| Rename a resource or move it into or out of a module (same state) | `moved` block | 1.1 |
| Stop managing a resource without destroying it | `removed` block with `lifecycle { destroy = false }` | 1.7 |
| Move resources to a different state file | `removed` in the source plus `import` in the destination | 1.7 |
| Recreate one broken resource | `terraform apply -replace=ADDR` | 0.15.2 |
| See drift without changing anything | `terraform plan -refresh-only` | 0.15.4 |
| Accept drift into state | `terraform apply -refresh-only` (confirm) | 0.15.4 |
| Swap provider source (fork, registry move) | `terraform state replace-provider` | 0.13 |
| Anything the blocks cannot express | `terraform state mv/rm` with backup | any |

## Importing

```hcl
import {
  to = aws_s3_bucket.logs
  id = "acme-prod-logs"
}

import {
  for_each = { a = "subnet-0a1b", b = "subnet-0c2d" }
  to       = aws_subnet.private[each.key]
  id       = each.value
}
```

```bash
terraform plan -generate-config-out=generated.tf     # drafts HCL for imports that have no resource block
```

Generated config is a starting point: it hard-codes every attribute, includes computed
and default values, and sometimes conflicting arguments. Clean it into the project's
style, move values into variables, and re-plan until the plan shows `N to import, 0 to
add, 0 to change, 0 to destroy`. A change in that plan means the code does not yet match
reality; fix the code, not the resource. Delete the `import` blocks after the apply (or keep
them; they are no-ops once imported).

## Removing from management

```hcl
removed {
  from = aws_instance.legacy_bastion
  lifecycle {
    destroy = false
  }
}
```

Plan shows the resource will be forgotten, not destroyed. Deleting the resource block
without a `removed` block plans a destroy.

## Moving between state files

Example: split `network` out of a monolithic `platform` state.

1. Back up both states.
2. In the destination config, add the resource blocks and `import` blocks with the real IDs.
3. In the source config, delete the resource blocks and add `removed` blocks with `destroy = false`.
4. Plan both. Source: only removals. Destination: only imports.
5. With confirmation, apply the destination first (now managed twice, briefly), then the source.
6. Plan both again: no changes.

Outputs consumed by other stacks via `terraform_remote_state` must move too; update the
consumers before removing outputs from the source.

For the imperative path (`state mv` with `-state-out`, `state rm`, `state push`), stuck
locks, corrupted or lost state, and backend migration step by step, read
[references/state-surgery.md](references/state-surgery.md) before running any of those commands.

## Drift

```bash
terraform plan -refresh-only           # what changed outside Terraform
terraform plan -detailed-exitcode      # 0 = no changes, 2 = changes, 1 = error (CI drift check)
```

For each drifted attribute decide: revert reality (normal plan/apply), accept it into code
(edit HCL to match), or ignore it (`lifecycle { ignore_changes = [tags["LastScanned"]] }`
for fields another system owns). Do not blanket `ignore_changes = all`. Ongoing drift
detection and reconciliation policy belongs to `$infrastructure-drift`.

## Workflow

```
- [ ] 1. Identify backend, workspace and state address(es) involved
- [ ] 2. terraform plan: start from a clean, no-change plan if at all possible
- [ ] 3. Back up state (state pull) and pause applying pipelines
- [ ] 4. Write import / moved / removed blocks (or prepare state commands)
- [ ] 5. Plan and show the user the exact result; get confirmation
- [ ] 6. Apply (or run the command)
- [ ] 7. Plan again: must show no changes; keep the backup until confirmed
```

If step 2 already shows unrelated changes, stop and resolve them first; surgery on top of
pending drift makes the final plan impossible to interpret.

## Verification

```bash
terraform state list | wc -l                       # compare with the backup count +/- intended
terraform state show 'module.network.aws_vpc.this'
terraform plan -detailed-exitcode; echo "exit=$?"  # expect 0
jq '.serial, (.resources | length)' backup-*.tfstate
```

## Output

```markdown
**Operation:** split network resources from platform state into network state
**Backups:** platform serial 412, network serial 3 (stored in s3://acme-tfstate-backups/2026-10-28/)
**Method:** 14 import blocks (destination), 14 removed blocks with destroy = false (source)
**Plans before apply:** destination 14 to import, 0 change; source 14 to forget, 0 destroy
**After:** both plans exit 0; 2 terraform_remote_state consumers updated to the new key
**Pending:** user to unpause the Atlantis workflow
```
