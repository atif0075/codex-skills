---
name: feature-flag-cleanup-program
description: Finds and removes stale feature flags safely - builds an inventory from code references and the flag provider's export (LaunchDarkly, Unleash, GrowthBook, PostHog, Statsig, Split, Flagsmith, OpenFeature or in-house), scores staleness from age, served variation, last evaluation and code usage, removes dead branches with tests in small PRs, cleans up the provider in the safe order (code first, archive, then delete), and installs a guardrail so every new flag has an owner, a type and an expiry checked in CI. Use when someone says "we have too many feature flags", "clean up old LaunchDarkly flags", "flag debt", "which flags can we delete", or wants a policy that stops flags from piling up again.
license: MIT
---

# Feature Flag Cleanup

Done well means: every flag is in an inventory with an owner and a classification; each
flag removed had its dead branch deleted in code with tests proving the kept behaviour, was
deployed to every service and client that evaluated it, and was then archived (and later
deleted) in the provider; nothing was removed from the provider while code still asked for it;
and a CI guardrail now fails builds that add a flag without owner, type and expiry, or keep a
temporary flag past its expiry. The report shows flag counts before and after, per-flag
evidence (PR, deploy, archive date), and the guardrail run.

## Before you start

| Input | How |
|---|---|
| Flag provider(s) and SDKs in each codebase | `package.json`/`requirements`/`go.mod`; ask about in-house flag tables or config files |
| All codebases that evaluate flags: web, mobile, backend services, workers, edge | ask; flags are shared across repos more often than people remember |
| Provider export with metadata: created, last modified, last evaluated, served variation, type, owner, archived | provider UI export or API (see `references/provider-exports.md`) |
| Environments that matter (usually production) | ask |
| Mobile app versions still in use, and their minimum supported version | ask; old app builds keep evaluating flags you removed from code |
| Who can approve removal per team | `CODEOWNERS`, flag maintainers |

Hard stops, confirm explicitly in chat before:

- Changing any flag's targeting or default in the provider (that changes production behaviour).
- Archiving or deleting a flag in the provider, each flag or each batch.
- Merging a removal PR for a flag whose owner has not confirmed which branch is the kept behaviour.
- Removing a flag still evaluated by old mobile app versions in use.
- Making the guardrail a required CI check.

The provider API token is the user's secret: ask them to run the export or to provide a
read-only token via an environment variable; never paste tokens into files or commands that get
committed or logged.

## Phase 1: Inventory

1. Export flags from the provider for the production environment. Read
   `references/provider-exports.md` for how to get created/modified/evaluated dates and the
   served variation from each provider, and how to map columns.
2. Scan every codebase:
   ```bash
   python3 scripts/flag_inventory.py scan --root . --out flag-refs.json
   # in-house helper? add its call shape:
   python3 scripts/flag_inventory.py scan --root . --out flag-refs.json \
     --pattern "isFeatureOn\(\s*['\"]([\w.-]+)['\"]"
   ```
   Built-in patterns cover common SDK calls (LaunchDarkly `variation`/`boolVariation`, Unleash
   `isEnabled`/`useFlag`, OpenFeature `getBooleanValue`, GrowthBook `isOn`/`useFeatureIsOn`,
   PostHog, Statsig `checkGate`, Split `getTreatment`, Flagsmith). Keys referenced through
   constants or generated enums need a `--pattern` for the constant definition, or the
   provider's own code-reference tooling (LaunchDarkly publishes `ld-find-code-refs`).
   Run the scan in each repository and merge by running `score` per repo or concatenating refs.
3. Cross-check a sample: pick five flags from the provider and search for them by hand
   (`git grep -n "<key>"`), including camelCased forms used by some client SDKs (React SDKs
   often expose `newCheckout` for `new-checkout`). If the scan missed one, add a pattern and rescan.

Exit gate: refs JSON for every codebase and the provider export saved with the export date.

## Phase 2: Score and classify

```bash
python3 scripts/flag_inventory.py score --refs flag-refs.json --provider flags-prod.json \
  --map creationDate=created --map _maintainer=owner --out flag-inventory.csv
```

Score (0 to 100) adds weight for: older than `--max-age-days` (90), a single variation served
to everyone, unchanged for `--idle-days` (30), not evaluated for `--unseen-days` (30) or never,
and no non-test code references. Long-lived types (kill switch, operational, permission) are
capped and classified KEEP for owner review. Actions:

| Action | Meaning | Next step |
|---|---|---|
| REMOVE CODE (keep X branch) | Fully rolled out or fully off, stable | Phase 4 removal PR keeping branch X |
| REMOVE FROM PROVIDER | No code references anywhere | Confirm across all repos and old clients, then Phase 5 |
| INVESTIGATE: in code, not in provider | Code asks for a key the provider does not know; the SDK silently serves the in-code default | Find out which value production actually gets; often a bug |
| INVESTIGATE (likely stale) | High score, but mixed targeting | Ask the owner; usually an abandoned experiment |
| KEEP (active / permanent type) | In use or long-lived by design | Make sure it has an owner and is registered |
| DONE | Archived and gone from code | Nothing |

The served variation decides which branch survives. "Fully on" in the provider is not enough:
check targeting rules and individual targets in each environment, because a flag can be on with
a rule that serves `false` to a segment. Record the kept branch per flag and get the owner's
confirmation in the tracker.

Calibrate before trusting the score. Pick ten flags whose status the owners know (a few
obviously dead, a few active, a couple of kill switches) and compare their classification with
reality. Adjust thresholds to the team's release cadence:

| Team pattern | Suggested thresholds |
|---|---|
| Weekly releases, short-lived release flags | `--max-age-days 45 --idle-days 14 --unseen-days 14` |
| Monthly releases or long beta periods | defaults (90 / 30 / 30) |
| Regulated or seasonal features (flags flipped yearly) | raise `--idle-days` and `--unseen-days` to 120+, review by hand |

If evaluation data is missing from the export, "not evaluated" signals never fire; say so and
lean on age, served variation and code references.

Exit gate: inventory CSV reviewed with the user; each REMOVE flag has a confirmed kept branch and owner.

## Phase 3: Plan batches

Order removals by risk, lowest first:

1. Provider-only flags (no code anywhere) - after confirming no old clients evaluate them.
2. Fully-on release flags with few references in one service.
3. Flags with references in several services or in both client and server.
4. Flags that gate data migrations, permissions or billing (need owner sign-off and extra tests).
5. Experiments: confirm the decision was made and recorded before deleting the losing branch.

One PR per flag (or a few trivial flags with the same owner). Big multi-flag PRs hide mistakes.

Owner confirmation: draft one short message per owner listing their flags, the proposed kept
branch and the evidence, and give it to the user to send (do not send it yourself):

```text
Flags owned by team-payments proposed for removal (production export 2026-10-20):
- new-checkout: serving true to everyone since 2026-03-02, unchanged 230 days -> keep the "true" path
- pay-later-banner: serving false to everyone, not evaluated in 60 days -> remove the banner code
Reply with OK or with what we are missing (old app versions, upcoming re-use, compliance hold).
```

Tracker columns (extend `flag-inventory.csv`): kept branch, owner confirmed (date, link),
batch, PR, deployed to, evaluations after deploy, archived, deleted. The report is built from it.

Multi-repo flags: remove from the consumers (clients, downstream services) before the producer
if the flag also changes an API contract; otherwise order does not matter, but every repo must be
deployed before Phase 5 starts for that flag.

## Phase 4: Remove dead branches with tests

Read `references/removal-patterns.md` for language-specific patterns (conditionals, early returns,
JSX, hooks, config objects, server and client both evaluating). Per flag:

1. Find every reference, including tests, mocks, fixtures, storybook stories, analytics events,
   and docs: `git grep -n -e "new-checkout" -e "newCheckout" -e "NEW_CHECKOUT"`.
2. Characterize first: make sure a test exercises the kept behaviour with the flag in the kept
   state. If none exists, add it and see it pass before removing anything.
3. Remove the flag evaluation and the dead branch. Inline the kept branch; delete code that only
   the dead branch used (components, endpoints, CSS, translations), checking each with a search.
4. Update tests: delete tests of the dead branch; tests of the kept branch stop toggling the flag.
5. Run the suite and the linters (unused imports and variables reveal leftover dead code).
6. PR description: flag key, kept branch, provider state and served variation on the export date,
   owner confirmation, references removed (count), tests run.

Exit gate per flag: PR merged and deployed to every service and client that referenced the flag;
scan shows zero references in all repos.

## Phase 5: Provider cleanup in the safe order

The order matters because SDKs return the in-code default value when a flag no longer exists.
If the default in some still-deployed code is the old behaviour, deleting the flag first flips
production back.

1. Code removal deployed everywhere (Phase 4). For mobile, wait until the oldest supported app
   version no longer contains the flag, or confirm its in-code default equals the kept behaviour.
2. Check the provider's evaluation data: the flag should show no evaluations since the deploy
   (allow a few days for long-running processes, cron jobs, cached clients).
3. Archive the flag (with confirmation). Archived flags can be restored if something still needed it.
4. Delete after the team's retention period, if the provider and policy allow it.

Record archive and delete dates per flag in the tracker.

## Phase 6: Guardrail

Add a registry file to each repository (or a shared one) and a CI check:

```json
{
  "flags": {
    "new-checkout": { "owner": "team-payments", "type": "release", "created": "2026-09-01",
                       "expires": "2026-12-01", "ticket": "PAY-123" },
    "kill-payments": { "owner": "team-sre", "type": "kill-switch" }
  }
}
```

```bash
python3 tools/flag_inventory.py scan --root . --out /tmp/flag-refs.json
python3 tools/flag_inventory.py guard --refs /tmp/flag-refs.json --registry flags.registry.json --grace-days 14
```

The guard fails when code references a key that is not registered, an entry lacks `owner` or
`type`, or a `release`/`experiment` flag is more than `--grace-days` past `expires`. It warns
ahead of expiry and for registry entries no longer in code. Put `flags.registry.json` in
`CODEOWNERS`. Extending an expiry is a reviewed change with a reason, which is the point.

Mirror the policy in the provider where it supports it (required maintainer, temporary vs
permanent flag kinds, tags, stale-flag reports). Hand provider-side setup details to `$feature-flags`
if the team needs a refresher on flag types and lifecycle.

Exit gate: guard runs in CI on every PR; a test branch adding an unregistered flag fails (record
the run link); the user decided whether the check is required.

## Phase 7: Verify

- Re-export from the provider and re-run `scan` and `score`. Compare counts by action with Phase 2.
- For each removed flag: zero code refs in all repos, archived in the provider, no evaluations
  after archive.
- Error rates and key business metrics for the affected areas unchanged after each removal deploy
  (the user's dashboards; record the link or "not measured").

## Phase 8: Proof

Fill `templates/report.md`: inventory counts before and after by action and by type; per-flag
table (key, kept branch, owner confirmation, PR, deploy date, references removed, archive date,
delete date); flags found in code but missing from the provider and what they turned out to be;
lines of code removed (`git diff --shortstat` per PR); and guardrail evidence. All numbers come
from the scripts, the provider export and git, run in the user's environment.

## Pitfalls

- **Deleting in the provider first.** SDK defaults take over; if a default is the old behaviour,
  production silently reverts. Code first, then archive, then delete.
- **Trusting "on" in the UI.** Targeting rules, segments and individual targets can serve the
  other variation to some users. Check the served variation per environment.
- **Missing a repository or client.** Shared flag keys are evaluated by web, mobile, backend and
  workers. Scan them all; check provider evaluation data after the deploy.
- **Old mobile app versions** keep evaluating removed flags for months. Their in-code default must
  match the kept behaviour, or the flag stays in the provider until they age out.
- **Removing the branch but not its exclusive code.** Components, endpoints, translations and
  CSS only used by the dead branch stay forever unless removed in the same PR.
- **Experiments removed without a recorded decision.** Confirm the winning variant before deleting
  the other.
- **Kill switches and permission flags treated as stale.** They are long-lived on purpose; they need
  owners, not removal.
- **Guardrail without expiry review.** Expiries get extended forever; report extensions in the
  team's regular review.
