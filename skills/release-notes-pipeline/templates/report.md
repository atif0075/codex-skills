# Release Notes Pipeline - Evidence Report

- Repository: <!-- org/repo, default branch, merge strategy (squash / merge / rebase) -->
- Existing tooling kept: <!-- release-please / semantic-release / changesets / git-cliff / none -->
- Audiences and channels: <!-- developer: CHANGELOG.md; customer: GitHub Release + docs; json: in-app -->
- Run by: <!-- Codex session --> Reviewed by: <!-- release owner --> Date: <!-- YYYY-MM-DD -->

## Input quality

| Measure | Before | After | Evidence |
|---|---|---|---|
| Conventional subjects in last release range | | n/a (enforced going forward) | Phase 1 command output |
| PRs with a release-note block (last 50 merged) | | | `gh pr list` query |
| PR title lint in CI | no | yes / proposed | `.github/workflows/pr-title.yml` |
| Release-note presence check in CI | no | yes / proposed | `.github/workflows/release-note.yml` |
| Required checks enabled by user | | | branch protection / ruleset name |

## Replay of past releases

| Release range | Items in published notes | Generated (customer) | Missed | Noise | Flags | Rules changed |
|---|---|---|---|---|---|---|
| vA..vB | | | | | | |
| vB..vC | | | | | | |

Misses and how each was fixed:

| Release | Item | Cause | Fix (label map / release-note block / category) |
|---|---|---|---|
| | | | |

## Current release

- Range: <!-- vX..vY --> Suggested version: <!-- from --current-version --> Chosen: <!-- release owner -->

| Category | Developer | Customer | JSON |
|---|---|---|---|
| Breaking changes | | | |
| Security | | | |
| New features | | | |
| Bug fixes | | | |
| Performance | | | |
| Deprecations | | | |
| Internal / docs | | n/a | n/a |

Breaking changes and migration notes:

| Change | Who is affected | What to do | Source (PR / footer) |
|---|---|---|---|
| | | | |

Flagged customer lines and resolution:

| SHA / PR | Original | Rewritten (approved by) |
|---|---|---|
| | | |

## Publishing

| Channel | Command / job | Exercised (dry run / real) | By | Link |
|---|---|---|---|---|
| CHANGELOG.md | | | | |
| GitHub Release (draft) | | | | |
| Docs changelog | | | | |
| In-app JSON | | | | |

## Commands used

```
<!-- exact commands with refs, so the release owner can rerun them -->
```

## Open items

<!-- e.g. docs repo PR automation needs a token with repo scope; commitlint not added because repo squash-merges -->
