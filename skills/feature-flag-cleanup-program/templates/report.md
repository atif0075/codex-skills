# Feature flag cleanup: evidence report

| Field | Value |
|---|---|
| Provider(s) and environment | |
| Repositories scanned | |
| Provider export date (start / end) | |
| Period | |

## 1. Inventory before and after

From `flag_inventory.py score` at the start and end:

| Action | Start | End |
|---|---|---|
| Flags total (code + provider) | | |
| REMOVE CODE | | |
| REMOVE FROM PROVIDER | | |
| INVESTIGATE: in code, not in provider | | |
| INVESTIGATE (likely stale) | | |
| KEEP (active) | | |
| KEEP (permanent type) | | |
| DONE (archived, no code) | | |

Flags with no owner at start / end:

Scan coverage check (five flags searched by hand, results):

## 2. Removed flags

| Flag | Kept branch | Served on export date | Owner confirmation | PR | References removed | Exclusive code removed | Deployed to (services, date) | Evaluations after deploy | Archived | Deleted |
|---|---|---|---|---|---|---|---|---|---|---|
| | | | | | | | | | | |

Lines removed (`git diff --shortstat` per PR, summed):

## 3. Flags in code but not in the provider

| Key | Where | Default in code | What production actually got | Resolution |
|---|---|---|---|---|
| | | | | |

## 4. Kept flags reviewed

| Flag | Type | Owner | Reason kept | Registered |
|---|---|---|---|---|
| | | | | |

## 5. Guardrail

| Item | Evidence |
|---|---|
| Registry file and number of entries | |
| CI job (file:line) | |
| Run that failed on an unregistered flag (link) | |
| Required check (yes/no, approved by) | |
| Provider-side policy changes (required maintainer, temporary flags, tags) | |

## 6. Post-removal monitoring

| Flag | Dashboard / metric checked | Before | After | Note |
|---|---|---|---|---|
| | | | | |

All counts come from `flag_inventory.py`, the provider exports dated above, and git, in this
environment. Items not measured are marked "not measured" with the reason.
