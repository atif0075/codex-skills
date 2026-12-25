---
name: adr-backfill
description: Recovers the architecture decisions a codebase already embodies and writes them down as ADRs - mines git history, manifests, PRs and code for decision points (framework and datastore choices, replacements, infrastructure and tooling adoptions, big restructures), confirms each with evidence and the people involved, writes MADR-format records marked as retroactive with context, options and consequences, and sets up a lightweight ADR process (template, numbering script, index, PR checklist) for new decisions. Use when someone says "nobody knows why we chose X", "document our architecture decisions", "we have no ADRs", "backfill ADRs", "new engineers keep re-arguing old decisions", or wants to start an ADR practice on an existing codebase.
license: MIT
---

# ADR Backfill

Done well means: the 10-25 decisions that most shape how the system works today each
have an ADR in `docs/decisions/` in MADR format; every backfilled ADR says it was
recorded retroactively, cites the commits, PRs or documents it was reconstructed from,
and separates what the evidence shows from what people remembered; nothing is invented
to fill a template section; superseded decisions are linked to their replacements; and
the team has a working process (template, script, index, PR prompt) so the next
decision is recorded when it is made. The report lists every candidate found, which
became ADRs, and why the rest did not.

## Before you start

Ask the user for:

- Repositories in scope and how far back to look (default: full history).
- Access to the forge (GitHub/GitLab) for PR descriptions and discussions, and to any
  design docs, RFCs, wiki pages or old tickets that explain choices.
- Two or three long-tenured engineers (or recent leavers, if the user can reach them)
  for 20-minute conversations to confirm context.
- Where ADRs should live: default `docs/decisions/` (MADR's convention). If the repo
  already has `doc/adr/` (adr-tools) or another folder, keep it.

Hard stops:

- Never invent rationale. If the reason for a decision cannot be found in evidence or
  confirmed by someone involved, write "Not recorded; reconstructed rationale below is
  inferred from ..." or leave the section stating it is unknown.
- Do not attribute decisions to named individuals without their agreement; use roles or
  teams in `decision-makers` unless the user says otherwise.
- ADRs are documentation. Do not change code, configuration or dependencies here.

## Phase 1 - Mine candidates

```bash
python3 <skill>/scripts/mine_decisions.py --csv adr-work/candidates.csv > adr-work/candidates.md
```

The script reports four kinds of candidates, oldest first:

| Kind | What it finds | Typical decision behind it |
|---|---|---|
| tooling | First appearance of Dockerfile, Terraform, Kubernetes, CI systems, monorepo tools, TypeScript, migrations, API schemas, linters | "Deploy as containers on Kubernetes", "Infrastructure as code with Terraform" |
| dependency | Net additions/removals in manifests; add+remove in one commit as "possible replacement" | "Use PostgreSQL via SQLAlchemy", "Replace moment with date-fns" |
| restructure | Commits moving many files at once | "Adopt a modular layout by domain", "Move to a monorepo" |
| message | Subjects with decision language (migrate, replace, adopt, deprecate...) | Migrations and replacements the team named explicitly |

Add sources the script cannot see:

```bash
# PR titles and bodies with decision language (GitHub)
gh pr list --state merged --limit 1000 --search "migrate OR replace OR adopt OR deprecate in:title,body" \
  --json number,title,mergedAt,url > adr-work/prs.json
# the PR that introduced a candidate commit
gh api repos/<owner>/<repo>/commits/<sha>/pulls --jq '.[].html_url'
# when a technology first appeared anywhere in the code (pickaxe)
git log --reverse -S'redis' --format='%h %ad %s' --date=short | head -5
# design docs and RFCs already in the repo
git ls-files | grep -iE '(rfc|design|architecture|decision|adr)[^/]*\.(md|rst|txt)$'
```

Also read the code for decisions that left no single commit: the auth approach, the
error-handling and logging pattern, multi-tenancy model, API style (REST/GraphQL/gRPC),
sync vs async processing, how configuration and secrets are loaded.

Reading the output: expect noise, and know its usual shapes.

| Looks like | Usually is | Check |
|---|---|---|
| `added: a, b, c ...` in the initial commit | Project bootstrap, many decisions at once | Split by technology; date them all at the first commit |
| `possible replacement: x -> y` where x and y are unrelated | Two independent changes in one commit | Read the diff and commit message |
| Dependency added then removed weeks later | A spike or a reverted attempt | Good material for "Considered Options" of the decision that won |
| Restructure with hundreds of moves | Monorepo import, framework migration, or directory rename | `git show --stat <sha> | tail -5`, then the PR |
| Message hit on "replace" in a bug fix | Wording, not a decision | Drop |

Squash-merged repositories put a whole PR in one commit, which helps (one decision, one
commit). Merge-commit repositories may spread it over many; the script skips merge
commits, so look at the PR via `gh api repos/<owner>/<repo>/commits/<sha>/pulls`.

Exit gate: `adr-work/candidates.csv` plus a hand-added list of code-level decisions.

## Phase 2 - Select what deserves an ADR

Most candidates are not architecture decisions. Keep a candidate if at least two hold:

- It constrains many future changes (a datastore, a framework, a deployment model).
- Reversing it would take weeks or more.
- People have asked "why do we do it this way?" (ask the team) or re-proposed alternatives.
- It has non-obvious consequences a newcomer would trip over.

Group related candidates into one decision (adding `pg`, the first migration directory
and a `docker-compose` Postgres service are one decision: "PostgreSQL as primary
datastore"). Drop library additions that are incidental.

Grouping example (illustrative):

```
Decision: Process background work with Celery on Redis
  dependency  2020-02-11 3c9e01a  added: celery, redis
  tooling     2020-02-11 3c9e01a  first docker-compose file (redis service)
  message     2020-02-14 7d1f2b0  "Move email sending to background tasks"
  code        app/tasks/__init__.py, app/celery.py (task registry, retry policy)
Dropped: 2021-06-02 "added: tenacity" (retry helper used in two places; incidental)
```

Write `adr-work/selection.md`: each kept decision with its candidate rows, and each
dropped group with a one-line reason. Aim for 10-25 ADRs on a typical product codebase;
fewer well-evidenced records are better than many thin ones. Prioritize by how often the
question comes up and how expensive the decision is to reverse.

Exit gate: the user agrees with the selected list and its order.

## Phase 3 - Reconstruct each decision

For each selected decision, collect evidence in `adr-work/evidence/<slug>.md`:

1. The introducing commit(s) and PR: description, review comments, linked issues.
   `gh pr view <n> --json title,body,comments,reviews --jq '.title, .body'`
2. What existed before (the replaced option): `git show <sha>^:<path>` and the diff.
3. Alternatives that were tried: branches, reverted commits
   (`git log --grep='Revert' --oneline`), spikes in history, mentions in issues.
4. Consequences visible today: code that exists because of the decision, workarounds,
   incidents linked to it, later decisions that depend on it or superseded it.
5. People: a short conversation with someone involved. Questions: what problem were you
   solving, what else did you consider, what would you choose today, what surprised you
   afterwards? Mark these as recollections.

Label every statement by source: **[evidence]** (commit, PR, doc, code) or
**[recollection: role, date]** or **[inferred]**. The ADR will carry these distinctions.

Evidence file shape:

```markdown
# Evidence: background work with Celery on Redis
- [evidence] 3c9e01a 2020-02-11 adds celery, redis; PR #144 body: "emails block requests for 2-4 s"
- [evidence] issue #131 "Signup times out when SMTP is slow"
- [evidence] spike branch deleted; PR #139 (closed) tried RQ, comment: "no scheduled tasks"
- [recollection: backend lead, 2026-10] "we already ran Redis for sessions, so no new infra"
- [inferred] retry policy in app/celery.py:22 suggests SMTP flakiness was a driver
- Today: 14 task types (git grep -c "@shared_task"), beat schedule in app/celery.py:40
```

Interview etiquette: send the evidence summary beforehand, ask open questions, accept
"I don't remember" as an answer, and never put words in someone's mouth. A recollection
that contradicts the commit history is recorded as a recollection next to the evidence,
not used to overwrite it.

Exit gate: each decision has an evidence file with at least one primary source (commit,
PR or document) and its date.

## Phase 4 - Write the ADRs

Read `references/madr-guide.md` before writing the first one. Create each ADR with the
script so numbering, front matter and the index stay consistent:

```bash
python3 <skill>/scripts/new_adr.py "Use PostgreSQL as the primary datastore" \
  --dir docs/decisions --status accepted --date 2019-03-14 --backfilled \
  --decision-makers "backend team" \
  --evidence "a1b2c3d4: first migration (migrations/0001_init.sql)" \
  --evidence "PR #212: Add Postgres and SQLAlchemy" --dry-run
```

Drop `--dry-run` to write it. Then fill the sections from the evidence file:

- Number ADRs in chronological order of the original decision where practical, so the
  log reads as history. Create them oldest first.
- `date` is the date of the original decision (introducing commit or PR merge), not today.
  The retroactive note records today's date.
- Context: the situation at the time, not today's opinion of it.
- Considered options: only options there is evidence or recollection for. If none are
  known, write "Alternatives considered at the time are not recorded." and optionally a
  separate "Alternatives a team would weigh today" list, clearly labeled.
- Consequences: include the ones visible now, with code references.
- Confirmation: how the decision is enforced today (lint rule, test, CODEOWNERS,
  review), or "not enforced".
- A later decision that replaced it: write both ADRs, run `new_adr.py --supersedes <n>`
  for the newer one so the older is marked `superseded by ADR-NNNN`.

Quality check per ADR before review:

- [ ] Title states the decision, not the topic.
- [ ] Retroactive note present; `date` is the original decision date.
- [ ] Every sentence in Context, Options and Outcome has a source label or is plainly
      structural.
- [ ] No `{placeholder}` text left from the template (`grep -n '{' docs/decisions/*.md`).
- [ ] More Information lists at least one commit or PR.
- [ ] Consequences mention at least one thing visible in today's code, with a path.

Have someone involved (or the current owner of the area) review each ADR before merge.

Exit gate: all selected ADRs written, reviewed, and `docs/decisions/README.md` index
regenerated (`new_adr.py --reindex --dir docs/decisions`).

## Phase 5 - Set up the process for new decisions

Read `references/adr-process.md` and install:

- [ ] `docs/decisions/README.md` index (generated) with a one-paragraph "when to write an
      ADR" rule and the command to create one.
- [ ] `scripts/new_adr.py` copied into the repo (or adr-tools / log4brains if the team
      prefers; keep MADR format either way).
- [ ] PR template checkbox: "This PR makes or changes an architectural decision ->
      ADR linked: ..." (`.github/pull_request_template.md`).
- [ ] CODEOWNERS entry for `docs/decisions/` so architecture owners review ADRs.
- [ ] Optional CI check that every ADR has `status` and `date` front matter and that
      the index is current (`new_adr.py --reindex --dry-run` output matches the file).
- [ ] Link the ADR log from the README or the engineering handbook.
- [ ] Announce the log to the team with the three ADRs that answer the most-asked "why"
      questions, and ask for corrections: people who were there will add context the
      evidence missed, and each correction goes in as an edit labeled with its source.
- [ ] Schedule one check-in a month after the backfill: count new ADRs created through
      the process; if zero while architectural PRs merged, revisit the PR prompt.

Exit gate: process documented in `docs/decisions/README.md`; first new (non-backfilled)
ADR created by the team using the process, or scheduled with an owner.

## Phase 6 - Proof

Fill `templates/report.md`:

- Mining run: command, history range, candidate counts by kind.
- Selection: kept decisions with candidate rows; dropped groups with reasons.
- ADRs written: number, title, original date, evidence count, reviewer, sources split
  (evidence / recollection / inferred).
- Supersession chains.
- Process pieces installed with links.
- Open questions: decisions whose rationale could not be recovered, and who might know.

## Pitfalls

- **Inventing rationale.** A plausible-sounding reason written today becomes "history"
  tomorrow. Mark inferred content as inferred, or leave it unknown.
- **ADR per dependency.** Libraries are rarely architecture decisions. Group by decision.
- **Today's date as the decision date.** Readers lose the timeline. Use the original date
  and add the retroactive note.
- **Judging old decisions by today's context.** A choice that looks wrong now may have
  been right then. Context describes then; consequences describe what followed.
- **Missing the supersession chain.** If X was replaced by Y, both need records and links,
  or the log contradicts the code.
- **A process nobody triggers.** Without a PR prompt and an owner, the ADR log stops at
  the backfill. Install the prompts and get the first new ADR written.
- **Naming individuals.** Decisions are team history; use roles unless people agree.
- **Backfilling everything.** Thirty thin records bury the ten that matter. Select hard.
