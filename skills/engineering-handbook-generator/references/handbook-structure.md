# Handbook structure and page templates

Organize by what the reader is trying to do. The page set below covers most product
teams; drop pages that do not apply and say so in the index.

```
docs/handbook/
  index.md                 what is here, who owns what, how to change it
  setup.md                 clone to running app and green tests
  architecture.md          system tour: one request end to end, component map, data stores
  conventions.md           code, naming, commits, branches, reviews (measured)
  testing.md               test layers, how to run one test, fixtures, flaky-test policy
  workflow.md              ticket -> branch -> PR -> review -> merge
  release.md               how code reaches production today, rollback
  on-call.md               rotation, alerts, first 15 minutes, escalation, runbook index
  glossary.md              domain terms with code names
  decisions.md             link to the ADR log and how to propose a decision
```

The structure follows the Diataxis idea of separating tutorials (setup), how-to guides
(testing, release), reference (conventions, glossary) and explanation (architecture);
see `$diataxis-docs` for the full model.

## index.md

```markdown
---
title: Engineering handbook
owner: "@acme/eng-leads"
last_reviewed: 2026-10-28
---
# Engineering handbook

Start here: [setup](setup.md) (about 40 minutes on a clean machine, measured 2026-10-28).

| Page | Owner | Last reviewed |
|---|---|---|
| [Setup](setup.md) | @acme/platform | 2026-10-28 |

Found something wrong? Fix it in a PR; the handbook check runs in CI (`scripts/handbook_check.py`).
```

## setup.md

Sections: prerequisites (exact versions and how to install them, from version files),
clone, install, configure environment (copy `.env.example`, where to get secrets),
start dependencies (`docker compose up -d db redis`), migrate and seed, run the app
(URL and a smoke check), run tests (all, and one), common failures with fixes
(each from the Phase 3 run log), measured time.

## architecture.md

Sections: what the system does in three sentences; component map (Mermaid); one request
traced end to end with file links (`src/http/routes.ts` -> `src/orders/service.ts` ->
`src/orders/repo.ts` -> `orders` table); background jobs and schedules; data stores and
who owns which tables; external services; deployment shape; where to read next (ADRs).

```mermaid
flowchart LR
  user[Browser] --> web[web app]
  web --> api[API service]
  api --> db[(Postgres)]
  api --> q[[Queue]]
  q --> worker[Worker]
```

## conventions.md

Every statement is either **Practice** (measured, with evidence) or **Aspiration**
(agreed goal, with who agreed and when). Template line:

```markdown
- **Practice:** test files are co-located as `*.test.ts` (87% of 312 test files; Vitest
  config `vitest.config.ts` includes `src/**/*.test.ts`).
- **Aspiration:** new modules expose a single `index.ts` entry point (agreed by
  @acme/web-team, 2026-09 retro).
```

Cover: formatting and linting (tools and how they are enforced), naming (files,
directories, types, functions, database objects), error handling and logging patterns
(with a code example lifted from the repo), commits and branches, PR size and review
expectations, dependency additions.

## testing.md

Sections: test layers and where each lives; run all / one file / one test (commands per
runner); test data and fixtures; services needed and how to start them; CI behaviour
(what blocks merge); flaky-test policy (quarantine and ownership, link to it).

## workflow.md

From ticket to merge: ticket states, branch naming (measured), PR template, review
rules (CODEOWNERS, approvals required, from branch protection: ask the admin or read
`gh api repos/<o>/<r>/branches/main/protection` if permitted), merge method, who merges.

## release.md

Step-by-step from merge to production as it happens today: pipelines and their files,
environments, approvals, feature flags, migrations, verification, rollback (with the
exact command or button), release notes and versioning. "Known gaps" box at the end.

## on-call.md

Rotation and handoff, where alerts come from (link alert definitions in the repo), the
first 15 minutes checklist, severity levels, escalation contacts (roles, not personal
phone numbers), runbook index (link each runbook), post-incident process.

## glossary.md

Table: term, meaning in the business, name in code, where it lives, related terms.
Seed it from domain class names and ticket labels; have a product person review it.
