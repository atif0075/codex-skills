# Engineering Handbook report - <repo>

- Prepared: <date> by <name / Codex>
- Handbook location: <docs/handbook/ at commit SHA>. Docs site: <tool / none>
- Audience: <new hires / all engineers / ...>

## Pages

| Page | Owner | Sources cited | Owner reviewed (date) |
|---|---|---|---|
| index.md | | | |
| setup.md | | | |
| architecture.md | | | |
| conventions.md | | | |
| testing.md | | | |
| workflow.md | | | |
| release.md | | | |
| on-call.md | | | |
| glossary.md | | | |

## Setup verification

- Environment: <container image / fresh clone on macOS 15 / ...>
- Clone to green tests: <minutes> (run log: handbook-work/setup-run.log)

| Step | Result on first run | Fix (page or PR) |
|---|---|---|

## Conventions: measured, not assumed

Command: `python3 scripts/extract_conventions.py --since "<window>"`

| Convention | Practice or aspiration | Measured share | Evidence |
|---|---|---|---|

## Staleness check

- Final run: `python3 scripts/handbook_check.py docs/handbook` -> exit <0>; broken <0>, possibly stale <n>, review metadata <n>
- Deliberate break test: <what was renamed> -> exit 1, output: <line naming page and reference>
- CI job: <link>; weekly drift run: <link>

## Process gaps handed to owners

| Area | Documented / expected | Actual practice | Owner | Decision |
|---|---|---|---|---|

## Existing docs

| Doc | Disposition (absorbed / linked / superseded / kept) | Pointer |
|---|---|---|
