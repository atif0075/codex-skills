# Python upgrade program: evidence report

| Field | Value |
|---|---|
| Service / repository | |
| Package manager and lockfile | uv / Poetry / pip-tools / pip |
| Interpreter at start -> end (production) | |
| Frameworks at start -> end | |
| Start commit / end commit | |
| Period | |

## 1. Audit

| Package | Start version | Target | Latest at audit | Blocks interpreter? | Upgrade tool | Final version |
|---|---|---|---|---|---|---|
| | | | | | | |

Resolution check for the target interpreter (`uv pip compile ... --python-version X.Y`): result and blockers.

`pip-audit` findings at start and end:

| Package | Advisory | Start | End |
|---|---|---|---|
| | | | |

## 2. Baseline

| Metric | Value | Source |
|---|---|---|
| Tests passed / total | | pytest summary on commit |
| Suite duration | | |
| Distinct warnings (harvest) | | `harvest_warnings.py report wave0.jsonl` |
| Project-origin warnings | | |
| Third-party-origin warnings | | |
| Baseline CI run | | link |

## 3. Wave plan

| Wave | Change | Tool | Shim | Rollback | Owner |
|---|---|---|---|---|---|
| | | | | | |

## 4. Evidence log

| Wave | Commit | CI run(s) | Tests (pass/total) | Warnings distinct before -> after | New warnings (diff) | Deployed (date, by) | After deploy: errors / p95 |
|---|---|---|---|---|---|---|---|
| | | | | | | | |

Notes per wave (breakages found, generated migrations reviewed, shims added):

- Wave 1:

## 5. Warnings as errors

Final `filterwarnings` block:

```toml
```

| Remaining ignore | Origin package | Reason / upstream issue | Remove in |
|---|---|---|---|
| | | | |

Run with warnings as errors: CI run link, result.

## 6. Shims and cleanup

| Shim | Added in wave | Removed in wave | `git grep` result at end |
|---|---|---|---|
| | | | |

Old interpreter removed from: CI matrix / requires-python / Dockerfile / tool configs (list file:line).

## 7. Rollback record

| Wave | Previous lockfile commit | Previous image tag | Rollback used? |
|---|---|---|---|
| | | | |

All numbers above come from commands run in this repository and CI on the commits listed.
Items not measured are marked "not measured" with the reason.
