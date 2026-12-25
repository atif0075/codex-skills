---
name: engineering-handbook-generator
description: Generates a living engineering handbook from the repository and the team's real practice - verified local setup, architecture tour, conventions measured from code and git history (not wished for), testing, release and on-call process, glossary - with owners and review dates on every page, and a bundled staleness checker that runs in CI and flags broken paths, missing scripts, unknown env vars and pages whose referenced code changed since the page did. Use when someone says "we need an engineering handbook", "new hires take weeks to get productive", "our docs are out of date", "write down how we work", "document our conventions and release process", or wants onboarding docs that stay true to the code.
license: MIT
---

# Engineering Handbook

Done well means: a new engineer can follow the setup page on a clean machine and run
the app and its tests without asking anyone; every convention page states what the
code actually does, with measured shares and file evidence, and marks aspirations as
aspirations; release and on-call pages match what the team does today; every page has
an owner and a review date; and a check in CI fails when a page references a path,
script or env var that no longer exists, so the handbook cannot silently rot.

## Before you start

Ask the user for:

- Where the handbook lives: in the repo (`docs/handbook/`, the default here, rendered
  by the existing docs tool if any) or a separate docs repo. In-repo is preferred: the
  staleness check needs the code next to it.
- Audience: new hires, all engineers, contractors, other teams. It sets the depth.
- Existing docs to absorb: README, CONTRIBUTING, wiki pages, runbooks, ADRs, onboarding
  checklists. Get exports or links.
- Process owners to interview briefly (15-20 minutes each): whoever runs releases, the
  on-call lead, a recent joiner (best source of setup pain).
- The docs site tool, if one exists (MkDocs, Docusaurus, Starlight, VitePress). Do not
  introduce a new one unless asked.

Hard stops:

- Do not copy secrets, internal hostnames meant to stay private, customer names, or
  personal data into pages. Reference the secret manager path, not the value.
- Do not change process: if the release page reveals the documented process differs
  from reality, document reality and list the gap for the owner to decide.
- Do not delete existing docs. Mark superseded pages with a pointer and let the owner
  remove them.

## Phase 1 - Inventory what exists

```bash
git ls-files '*.md' '*.mdx' '*.rst' | grep -viE 'node_modules|vendor|CHANGELOG' > handbook-work/existing-docs.txt
git log -1 --format='%ad %an' --date=short -- README.md CONTRIBUTING.md
ls docs/ adr/ docs/adr/ docs/decisions/ 2>/dev/null
```

For each existing doc, record: topic, last change date, whether its commands still work
(you will test them in Phase 3), and which handbook page will absorb or link it. Read
`references/handbook-structure.md` for the target page set.

Exit gate: inventory table with a disposition (absorb, link, supersede, keep) for each doc.

## Phase 2 - Extract facts from code and history

```bash
python3 <skill>/scripts/extract_conventions.py --since "6 months ago" --md handbook-work/conventions-facts.md
```

This measures tooling present (formatters, linters, type checkers, hooks), EditorConfig
settings, the share of commits following Conventional Commits with common types and
scopes, branch prefixes, file naming style per extension, test naming and placement,
and the top-level layout.

Then gather the rest by reading code:

| Page | Sources to read |
|---|---|
| Setup | `README`, `.tool-versions`/`.nvmrc`/`.python-version`/`go.mod`, `docker-compose.yml`, `Makefile`/`justfile`/`package.json` scripts, `.env.example`, devcontainer config |
| Architecture tour | Entry points (`main`, server bootstrap), top-level directories, routing, data access layer, message/queue code, deployment manifests |
| Testing | Test configs, CI workflow test jobs, fixtures/factories, how to run one test |
| Release | CI/CD workflows (`.github/workflows/*deploy*`, release tooling), tags (`git tag --sort=-creatordate | head`), changelog tooling |
| On-call | Runbooks, alert definitions in repo (Prometheus rules, Datadog monitors as code), incident templates |
| Glossary | Domain model names (`git grep -hoE "class [A-Z][A-Za-z]+" | sort | uniq -c | sort -rn | head -50`), README terms, ticket labels |

Short interviews fill what the code cannot show. Ask each owner the same questions and
keep notes in `handbook-work/interviews.md` (roles, not names, if the notes are shared):

| Person | Questions |
|---|---|
| Release owner | Walk me through the last release from merge to production. What was manual? How do you roll back, and when did you last? |
| On-call lead | What pages most often? Where do you look first? Which runbooks are out of date? Who do you escalate to? |
| Most recent joiner | What blocked you in week one? What did you have to ask someone? What did you find out was wrong in the README? |
| Tech lead | Which conventions are enforced by tools, which by review only, and which are aspirations? Where should a newcomer not start? |

Compare each answer with the code facts. Where they disagree (for example "we always
squash-merge" but `git log --merges` shows merge commits on main), document the code
reality and add the disagreement to the gaps list for the owner.

Exit gate: facts file saved; interviews done; for each page, a list of source files you
will cite.

## Phase 3 - Verify setup on a clean environment

Setup instructions are only true if they were run. Use a fresh container or devcontainer
matching the team's OS where possible:

```bash
docker run --rm -it -v "$PWD":/src -w /src node:22-bookworm bash     # pick the base for the stack
# then run each documented step exactly as written, recording failures
```

If a clean container cannot represent the real setup (macOS-only tooling, licensed
software), run the steps in a fresh clone and a fresh shell on the user's machine and
note the limitation on the page.

Log format, one block per step, so the report can quote it:

```
## step 4: start dependencies
$ docker compose up -d db redis
expected: both healthy within 60 s
actual: db healthy 12 s; redis failed (port 6379 in use on host)
fix: page now says to stop local redis or set REDIS_PORT=6380 (.env.example updated in PR #412)
time: 3 min
```

For each step record: command, expected result, actual result, time taken. Fix the
page (not the code) until a clean run passes: `install -> configure env -> start
dependencies -> migrate/seed -> run app -> run tests`. Code or script fixes found along
the way become separate PRs that the owner approves.

Exit gate: a clean run log (`handbook-work/setup-run.log`) where every step passed, and
the total time from clone to green tests.

## Phase 4 - Write the pages

Create `docs/handbook/` with the page set from `references/handbook-structure.md`.
Every page starts with front matter the checker reads:

```markdown
---
title: Local setup
owner: "@acme/platform"
last_reviewed: 2026-10-28
sources: [package.json, docker-compose.yml, .env.example]
---
```

Writing rules:

- Commands in fenced blocks, exactly as they run, from the repo root unless stated.
- Paths in backticks, relative to the repo root, so the checker can verify them.
- Conventions page: state the measured fact and the evidence. "Commit subjects follow
  Conventional Commits (94% of 412 commits since 2026-04; enforced by commitlint in
  `.husky/commit-msg`)". If something is a goal rather than a practice, label it
  **Aspiration** and say who decided it.
- Architecture tour: follow one real request or job through the code with file links,
  then show the component map. Diagrams in Mermaid so they live in git
  (`$c4-architecture-diagrams` for the C4 style).
- Release and on-call: write what happens today, step by step, including manual steps.
  Gaps between written policy and practice go in a "Known gaps" box for the owner.
- Glossary: domain terms with the code name next to the business name
  (`Invoice` = `BillingDocument` in `billing/models.py`).
- Link to ADRs for "why" questions instead of re-arguing decisions.

Publishing: if the repo already has a docs site, add the handbook to its navigation
rather than creating a second site. MkDocs: add a `nav:` section in `mkdocs.yml` pointing
at `handbook/*.md` (docs_dir is usually `docs/`). Docusaurus: the pages can live in
`docs/handbook/` with a `_category_.json` for the sidebar label. Starlight/VitePress:
add the directory to the sidebar config. Front matter keys the site does not know
(`owner`, `last_reviewed`, `sources`) are ignored by these tools but keep them: the
checker reads them. With no docs site, GitHub renders the Markdown directly; make
`docs/handbook/index.md` the entry point and link it from the README.

Exit gate: all pages drafted with front matter; each owner has reviewed their page.

## Phase 5 - Wire the staleness check

```bash
python3 <skill>/scripts/handbook_check.py docs/handbook --max-age-days 180 --drift-days 30
```

It verifies relative links and backticked paths exist, `npm run`/`pnpm`/`yarn`/`bun run`
scripts exist in some `package.json`, `make` targets and `just` recipes exist, backticked
`ENV_VAR_NAMES` appear in config or code, front matter has an owner and a recent
`last_reviewed`, and flags pages whose referenced files changed more than `--drift-days`
after the page last changed. Exit 1 on broken references.

Copy the script into the repo (`scripts/handbook_check.py`) and add CI:

```yaml
# .github/workflows/handbook.yml
name: handbook
on:
  pull_request:
    paths: ["docs/handbook/**", "package.json", "Makefile", ".env.example", "src/**"]
  schedule: [{ cron: "0 7 * * 1" }]       # weekly drift report
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with: { fetch-depth: 0 }           # drift detection needs history
      - run: python3 scripts/handbook_check.py docs/handbook
```

Handling checker findings:

| Finding | Usual cause | Fix |
|---|---|---|
| `path` not found | File moved or renamed | Update the page; if the move was in the same PR, the PR author fixes it |
| `script` not found | Script renamed in `package.json`, or the page uses a global tool | Update the page; write global tools as `npx <tool>` so they are not read as scripts |
| `env var` not found | Variable removed, or only defined in deployment config outside the repo | Remove from page, or add it to `.env.example` with a comment |
| `make target` not found | Target renamed or Makefile removed | Update page or restore target |
| Possibly stale | Referenced code changed after the page | Owner re-reads the page section; bump `last_reviewed` only after checking |
| Placeholder paths flagged | Example paths like `src/<module>/x.ts` | Placeholders containing `<`, `>`, `*`, `{` or `$` are skipped; use that form for examples |

The PR run blocks broken references; the weekly run surfaces drift and overdue reviews
(add `--strict` there if the team wants it to fail). Add the handbook directory to
CODEOWNERS so page owners review changes.

Exit gate: CI job merged and green; a deliberate break (rename a referenced file in a
scratch branch) makes it fail, and the failure output names the page and reference.

## Phase 6 - Keep it alive

- [ ] PR template line: "Docs: updated handbook page / not needed because ..."
- [ ] Onboarding: each new hire follows the setup page and fixes what was wrong in their
      first week (the cheapest continuous verification there is).
- [ ] Review cadence: owners refresh `last_reviewed` after actually re-reading; the
      weekly job lists overdue pages.
- [ ] Glossary and conventions facts regenerated quarterly with `extract_conventions.py`;
      diff against the page.

## Phase 7 - Proof

Fill `templates/report.md`:

- Pages created, owners, sources cited per page.
- Setup verification: environment used, steps, time from clone to green tests, issues
  found and fixed (with PR links).
- Conventions: each stated convention with its measured share and evidence.
- Checker output on the final handbook (exit 0), and the deliberate-break test output.
- Gaps between documented and actual process, handed to owners.
- Existing docs dispositions.

## Pitfalls

- **Writing the handbook you wish you had.** Aspirational conventions presented as facts
  teach new hires the wrong thing and erode trust. Measure, then label aspirations.
- **Unverified setup.** A setup page nobody ran on a clean machine is the most common
  onboarding failure. Run it.
- **Wiki drift.** Docs outside the repo cannot be checked against the code. Keep the
  handbook in the repo or check it out next to the code in CI.
- **No owners.** Pages without an owner are never updated. The checker flags them.
- **Copying secrets or hostnames.** Reference where to get access, not the values.
- **Giant pages.** Split by task ("run one test", "add a migration") so links can point at
  the exact answer.
- **Duplicating ADRs or READMEs.** Link the source of truth; duplicates diverge.
