---
name: gcp-iam
description: Designs and audits Google Cloud IAM - predefined and custom roles, resource-level bindings, IAM conditions, one service account per workload, impersonation instead of key files, and Workload Identity Federation for GitHub Actions and other OIDC providers. Use when granting access in a GCP project, replacing JSON service account keys, setting up keyless CI auth to GCP, debugging PERMISSION_DENIED, or reviewing gcloud or Terraform IAM bindings for overly broad roles.
license: MIT
---

# Google Cloud IAM

Done well means: every workload has its own service account, roles are predefined (or
custom) and bound at the smallest resource that works, no long-lived JSON keys exist,
CI authenticates through Workload Identity Federation with an attribute condition, and
every grant has a reason the user can read.

## Model in one paragraph

A policy on a resource (org, folder, project, or a single bucket, secret, service) binds
**roles** to **principals**. Policies inherit downward and are additive: a grant at the
project cannot be removed at a bucket. Deny policies and IAM conditions are the only ways
to subtract or narrow. A service account is both a principal (it acts) and a resource
(others can be allowed to act as it).

## Workflow

```
- [ ] 1. Read AGENTS.md and find where IAM is managed (Terraform, gcloud scripts, console)
- [ ] 2. Export the current policy and audit it (script below)
- [ ] 3. Write down: principal, action needed, smallest resource
- [ ] 4. Pick the narrowest predefined role (or a custom role)
- [ ] 5. Bind at resource level; add a condition if access is time- or prefix-bound
- [ ] 6. Apply through the same tool that owns IAM; confirm with the user first
- [ ] 7. Verify with policy troubleshooter or a real call as the principal
```

Inspect (needs network and gcloud auth):

```bash
gcloud projects get-iam-policy "$PROJECT" --format=json > policy.json
python3 scripts/audit_iam_policy.py policy.json            # flags basic roles, allUsers, escalation roles
gcloud iam service-accounts list --project="$PROJECT"
gcloud iam service-accounts keys list --iam-account="$SA" --managed-by=user   # user-managed keys = debt
```

`scripts/audit_iam_policy.py` exits 1 on any high finding. `allUsers` on
`roles/run.invoker` for an intentionally public service is a legitimate exception; confirm
intent rather than removing it blindly.

## Choosing a role

| Need | Prefer | Avoid |
|---|---|---|
| App reads one secret | `roles/secretmanager.secretAccessor` on that secret | Same role on the project |
| App reads and writes objects in one bucket | `roles/storage.objectUser` on the bucket | `roles/storage.admin` |
| Service A calls private Cloud Run service B | `roles/run.invoker` on service B | `roles/run.admin` |
| CI deploys Cloud Run | `roles/run.developer` + `roles/iam.serviceAccountUser` on the runtime SA only | `roles/editor` |
| App publishes to one topic | `roles/pubsub.publisher` on the topic | Project-level Pub/Sub roles |
| Humans need read access | Group bound to `roles/viewer`-like predefined roles per service | Individual user bindings |

Rules:

- Never grant `roles/owner` or `roles/editor` to a workload. Editor holds thousands of
  permissions and is the usual root cause of blast-radius incidents.
- Grant to groups, not individual users; offboarding then happens in one place.
- Find the role that contains a permission: `gcloud iam roles list --filter=...` is slow;
  use the Roles page or `gcloud iam roles describe roles/run.developer` to check contents.
- Custom roles when predefined ones are far too broad. They do not get new permissions
  automatically when Google adds them, so maintain them in code.

## Service accounts

```bash
gcloud iam service-accounts create api-runtime \
  --display-name="api runtime (Cloud Run)" --project="$PROJECT"

gcloud secrets add-iam-policy-binding db-url --project="$PROJECT" \
  --member="serviceAccount:api-runtime@$PROJECT.iam.gserviceaccount.com" \
  --role=roles/secretmanager.secretAccessor
```

- One SA per workload and environment. Shared SAs make audit logs useless.
- `roles/iam.serviceAccountUser` (actAs) lets a principal attach the SA to a resource;
  `roles/iam.serviceAccountTokenCreator` lets it mint tokens. Both are privilege
  escalation paths: grant them on the specific SA, never project-wide.
- Disable before deleting: `gcloud iam service-accounts disable SA`, watch for errors for a
  few days, then delete only with user confirmation. A deleted SA leaves `deleted:` members
  behind and recreating the same email does not restore old grants.

### No keys

| Where the code runs | How it authenticates |
|---|---|
| Cloud Run, Functions, GCE, GKE | Attached SA via metadata server; ADC picks it up |
| GKE pods | Workload Identity Federation for GKE (see `gcp-gke`) |
| GitHub Actions, GitLab, other OIDC CI | Workload Identity Federation |
| AWS or Azure workloads | Workload Identity Federation with those providers |
| A developer laptop | `gcloud auth application-default login`, impersonating an SA when needed |

Impersonation for humans testing as a workload:

```bash
gcloud run services list --impersonate-service-account="deployer@$PROJECT.iam.gserviceaccount.com"
gcloud auth application-default login --impersonate-service-account="deployer@$PROJECT.iam.gserviceaccount.com"
```

Org policy `iam.disableServiceAccountKeyCreation` (or its managed-constraint equivalent)
blocks new keys; recommend it once no workload depends on keys.

## Workload Identity Federation for GitHub Actions

```bash
gcloud iam workload-identity-pools create github --location=global --project="$PROJECT"
gcloud iam workload-identity-pools providers create-oidc github-oidc \
  --location=global --workload-identity-pool=github --project="$PROJECT" \
  --issuer-uri="https://token.actions.githubusercontent.com" \
  --attribute-mapping="google.subject=assertion.sub,attribute.repository=assertion.repository,attribute.ref=assertion.ref" \
  --attribute-condition="assertion.repository_owner == 'my-org'"

# Let only one repo impersonate the deployer SA
gcloud iam service-accounts add-iam-policy-binding "deployer@$PROJECT.iam.gserviceaccount.com" \
  --role=roles/iam.workloadIdentityUser \
  --member="principalSet://iam.googleapis.com/projects/$PROJECT_NUMBER/locations/global/workloadIdentityPools/github/attribute.repository/my-org/my-repo"
```

```yaml
permissions:
  contents: read
  id-token: write
steps:
  - uses: google-github-actions/auth@v2
    with:
      workload_identity_provider: projects/123456789/locations/global/workloadIdentityPools/github/providers/github-oidc
      service_account: deployer@my-project.iam.gserviceaccount.com
```

- The attribute condition is mandatory in practice: without it, any GitHub repository could
  present a valid token to your pool. Restrict by owner, and by repository or ref for prod.
- Members use the project **number**, not the project ID.
- For production, also restrict to protected branches or environments
  (`attribute.ref == 'refs/heads/main'`, or map `assertion.environment`).

## Conditions and temporary access

```bash
gcloud projects add-iam-policy-binding "$PROJECT" \
  --member="group:oncall@example.com" --role=roles/run.developer \
  --condition='expression=request.time < timestamp("2026-11-01T00:00:00Z"),title=incident-4711,description=break-glass'
```

Conditions work only on roles and resource types that support them; basic roles cannot be
conditioned. Bucket-prefix conditions use `resource.name.startsWith("projects/_/buckets/b/objects/tenant-a/")`.

## Terraform

| Resource | Behaviour |
|---|---|
| `google_project_iam_policy` | Authoritative for the whole project policy; can lock everyone out. Avoid. |
| `google_project_iam_binding` | Authoritative for one role; removes members added elsewhere |
| `google_project_iam_member` | Additive, one member; safest default |

Never mix `_binding` and `_member` for the same role. Review plans for IAM removals before
applying, and get user confirmation for any change that removes access.

## Debugging PERMISSION_DENIED

1. Read the error: it names the permission (`run.services.get`) and often the principal.
2. Confirm which identity is actually calling (`gcloud auth list`, ADC file, attached SA).
3. `gcloud policy-intelligence troubleshoot-policy iam RESOURCE --principal-email=EMAIL --permission=PERMISSION`
4. Check deny policies, org policies and VPC Service Controls if IAM looks correct.
5. IAM changes propagate within seconds to a few minutes; retry before adding broader roles.

## Gotchas

- `gcloud projects set-iam-policy` replaces the entire policy; a stale file drops recent
  grants. Use `add-iam-policy-binding` / `remove-iam-policy-binding`.
- Google-managed service agents (`service-PROJECT_NUMBER@...`) need their roles; deleting
  them breaks the product silently.
- The default compute SA often has Editor. Remove that grant only after workloads move to
  dedicated SAs, or deployments break.
- Use the IAM recommender (`gcloud recommender recommendations list --recommender=google.iam.policy.Recommender --project=$PROJECT --location=global`) to find unused permissions after 90 days of data.

## Verification

- Audit script passes, or every remaining finding has a written justification.
- A real call as the principal (impersonation or the workload itself) succeeds for the
  intended action and fails for a neighbouring one (another bucket, another secret).
- `gcloud iam service-accounts keys list --managed-by=user` is empty for migrated SAs.

## Output template

```markdown
| Principal | Role | Resource | Condition | Reason |
|---|---|---|---|---|
| api-runtime@ | secretmanager.secretAccessor | secret/db-url | - | read DB URL at start |
| github deploy (my-org/my-repo, main) | run.developer | project | - | CI deploys |
**Removed:** roles/editor from 123-compute@ (no workload uses it since revision api-00042)
**Keys deleted:** 2 user-managed keys on deployer@ after WIF cutover (user confirmed)
```
