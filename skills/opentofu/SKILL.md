---
name: opentofu
description: Migrates Terraform configurations to OpenTofu and uses its own features - the tofu CLI, registry.opentofu.org providers, client-side state and plan encryption with PBKDF2 or KMS key providers, early variable evaluation in backends and module sources, .tofu override files, provider for_each, the -exclude flag, OCI registries, ephemeral resources and the enabled meta-argument. Use when switching a repo or CI pipeline from terraform to tofu, encrypting state, deciding whether to adopt OpenTofu-only syntax, or debugging differences between the two tools.
license: MIT
---

# OpenTofu

A migration is done when `tofu plan` shows no changes against the same state Terraform
managed, CI runs `tofu` with a committed lock file, and the team knows which OpenTofu-only
features they adopted (each one removes the option of going back to Terraform without
edits). New features are adopted on purpose, one at a time, with a plan check after each.

## Inspect first

1. Read `AGENTS.md`, then find every place `terraform` is invoked: Makefiles, CI
   workflows, pre-commit, Terragrunt (`terraform_binary`), Atlantis, wrapper scripts.
2. Record the current Terraform version (`terraform version`) and `required_version`
   constraints. Migration from Terraform 1.5.x and earlier is direct; from 1.6 and later,
   follow the OpenTofu docs' migration guide for that exact version because the two
   tools diverged after 1.5 (some Terraform-only features must be removed first).
3. List features in use that may not exist in OpenTofu, or behave differently: HCP
   Terraform `cloud` blocks and workspaces, Terraform Stacks, Sentinel policies,
   provider-specific features only published to the HashiCorp registry. Check each one.
4. Confirm state backups exist (versioned bucket or a `terraform state pull` copy).

`tofu init` downloads providers from registry.opentofu.org (network). In a sandbox with
network off, ask for approval or use a configured provider mirror. Plans against real
backends need cloud credentials: hand those steps to the user if unavailable.

## Migration workflow

```
- [ ] 1. With Terraform: terraform plan shows no changes (fix drift first)
- [ ] 2. Back up state for every workspace / root module
- [ ] 3. Install tofu at a pinned version; tofu version
- [ ] 4. tofu init -upgrade in one root module (refreshes .terraform.lock.hcl hashes)
- [ ] 5. tofu plan: must show no changes
- [ ] 6. With user confirmation: tofu apply (a no-op apply that writes state with tofu)
- [ ] 7. Switch CI and wrappers to tofu; commit the lock file
- [ ] 8. Repeat per root module; only then adopt OpenTofu-only features
```

```bash
terraform plan -detailed-exitcode              # before: expect exit 0
terraform state pull > pre-tofu-$(date +%F).tfstate
tofu init -upgrade
tofu plan -detailed-exitcode                   # after: expect exit 0
```

If `tofu plan` shows changes, stop. Typical causes: a provider version resolved
differently (pin it in `required_providers`), a Terraform-only language feature, or
pre-existing drift that step 1 missed.

CI change for GitHub Actions:

```yaml
- uses: opentofu/setup-opentofu@v1
  with:
    tofu_version: 1.11.0       # pin; bump deliberately
- run: tofu init -input=false
- run: tofu plan -input=false -out=tfplan
```

The lock file keeps its name (`.terraform.lock.hcl`). Generate hashes for every platform
CI and developers use: `tofu providers lock -platform=linux_amd64 -platform=darwin_arm64`.

## Choosing what to adopt

| Feature | Version | Adopt when | Lock-in cost |
|---|---|---|---|
| State and plan encryption | 1.7 | State holds secrets and backend encryption alone is not enough (shared buckets, compliance) | High: Terraform cannot read encrypted state |
| Variables and locals in backend and module source/version (early evaluation) | 1.8 | Per-environment backends without `-backend-config` files or wrapper tools | Medium |
| `.tofu` files (override same-named `.tf`) | 1.8 | A shared module must support both tools with tool-specific code | Low, by design |
| Provider `for_each` (multi-region, multi-account) | 1.9 | Same resources across many regions or accounts | Medium |
| `-exclude` flag | 1.9 | Applying everything except a broken or slow resource during an incident | None (CLI only) |
| OCI registries for providers and modules | 1.10 | Air-gapped or internal artifact registries | Low |
| S3 native locking (`use_lockfile`) | 1.10 | New S3 backends; drop the DynamoDB table | Low |
| Ephemeral resources, write-only attributes | 1.11 | Short-lived credentials or secrets that must never land in state | Medium |
| `enabled` meta-argument | 1.11 | Zero-or-one resources or modules instead of `count = var.x ? 1 : 0` | Medium |

Default: migrate first with zero syntax changes, run on OpenTofu for a release cycle,
then adopt features individually.

## State encryption

```hcl
terraform {
  encryption {
    key_provider "aws_kms" "state" {
      kms_key_id = "alias/tofu-state"
      region     = "eu-west-1"
      key_spec   = "AES_256"
    }
    method "aes_gcm" "kms" {
      keys = key_provider.aws_kms.state
    }
    method "unencrypted" "migrate" {}

    state {
      method = method.aes_gcm.kms
      fallback {
        method = method.unencrypted.migrate   # read existing plaintext state once
      }
    }
    plan {
      method = method.aes_gcm.kms
    }
  }
}
```

Rollout:

1. Back up state. Add the block with the `unencrypted` fallback.
2. With confirmation, `tofu apply` (any apply rewrites state encrypted). Inspect the state
   object: it should no longer be readable JSON with resource attributes.
3. Remove the `unencrypted` method and fallback, then set `enforced = true` in the
   `state` block so plaintext writes fail.
4. Store the key outside the state's blast radius. Losing a PBKDF2 passphrase or KMS key
   means losing the state. Key rotation uses `fallback` with the old key the same way.

`terraform_remote_state` consumers need the same encryption config (under
`remote_state_data_sources`) to read encrypted state.

## Early evaluation and enabled

```hcl
variable "env" { type = string }

terraform {
  backend "s3" {
    bucket       = "acme-tfstate-${var.env}"
    key          = "app/terraform.tfstate"
    region       = "eu-west-1"
    use_lockfile = true
  }
}

resource "aws_cloudwatch_log_group" "debug" {
  name = "/app/${var.env}/debug"
  lifecycle {
    enabled = var.env != "production"
  }
}
```

Only variables, locals and literals are allowed in early-evaluated places; resource
attributes and data sources are not. Pass `-var env=prod` (or `TF_VAR_env`) to `init` as
well as `plan`.

## Hard rules

- Never run Terraform and OpenTofu against the same state concurrently or alternately
  after OpenTofu-only features are in use; Terraform may fail to read it or drop what it
  does not understand.
- Every migration apply, encryption rollout and backend change requires the user's
  explicit confirmation after seeing a no-change plan.
- Keep the Terraform binary and the pre-migration state backup until every root module has
  been migrated and verified.
- Registry module sources (`hashicorp/consul/aws`) resolve against registry.opentofu.org;
  if a module or provider is missing there, use a fully qualified Git source or report it.
- Provider bugs are the same in both tools; do not migrate to fix a provider issue.

## Verification

```bash
tofu version
tofu validate
tofu plan -detailed-exitcode; echo "exit=$?"     # 0 = no changes
tofu providers                                    # sources resolve to registry.opentofu.org
grep -rn "terraform " .github/ Makefile 2>/dev/null   # leftover terraform invocations
```

## Output

```markdown
**Scope:** 6 root modules (envs/*), Terraform 1.5.7 -> OpenTofu 1.11.0
**Per module:** tofu plan exit 0 before the confirmation apply; state serials recorded
**CI:** setup-opentofu pinned to 1.11.0; lock files regenerated for linux_amd64 and darwin_arm64
**Adopted features:** none yet (proposed next: S3 use_lockfile, then state encryption with KMS)
**Rollback path:** Terraform 1.5.7 + pre-migration backups (valid until encryption is enabled)
```
