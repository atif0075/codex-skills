---
name: architecture-decision-records
description: Writes and maintains Architecture Decision Records (ADRs) in Markdown using the Nygard or MADR 4 format - one numbered file per decision with context, options considered, the decision, consequences and status - and keeps the index, supersession links and lifecycle correct. Use when a team picks a database, framework, protocol or pattern, when someone asks "why did we choose X", when reversing an earlier decision, or when setting up a docs/adr folder in a repo.
license: MIT
---

# Architecture decision records

A good ADR lets a new engineer, two years from now, understand why the team chose what it
chose, what it gave up, and when the choice should be revisited, in under five minutes.
It records one decision, is written before or at the moment of deciding, and is never
rewritten afterwards; changes arrive as a new ADR that supersedes it.

## When an ADR is warranted

Write one when the decision is **architecturally significant**: hard to reverse, affects
more than one team or module, or constrains future choices.

| Situation | ADR? |
|---|---|
| Choosing a datastore, message broker, auth provider, cloud service | Yes |
| Adopting a pattern repo-wide (outbox, CQRS, monorepo, feature flags) | Yes |
| Public API style, versioning or wire format | Yes |
| Rejecting a popular option the team will keep being asked about | Yes, status `rejected` |
| Library swap behind an existing interface, local refactor | No, a PR description is enough |
| Coding style, lint rules | No, put it in `AGENTS.md` or the linter config |
| Multi-week design with diagrams and rollout plan | Write a design doc ($design-docs-rfcs) and an ADR that links to it |

## Before writing

1. Read `AGENTS.md`, then look for an existing log: `ls docs/adr docs/decisions doc/adr adr 2>/dev/null`
   and `rg -l "^## Status|^status:" docs`. Follow the format already in use; never start a
   second numbering scheme.
2. Read the ADRs that touch the same area. A new decision often supersedes or amends one.
3. Collect the facts the context needs: current constraints, load figures, team skills,
   deadlines, costs. An ADR without numbers is an opinion.
4. Identify who decides and who must be consulted. Codex drafts; humans accept.

## Choose a format

| Format | Use when |
|---|---|
| Nygard (Title, Status, Context, Decision, Consequences) | Small team, fast decisions, existing log uses it |
| MADR 4 (front matter + considered options with pros/cons + confirmation) | Several real options, need an audit trail of trade-offs |
| Y-statement one-liner inside an issue | Lightweight record of a minor but recurring question |

Default to MADR-style for new logs: the considered options section is what readers miss most.

## Template (MADR 4 style)

```markdown
---
status: proposed            # proposed | accepted | rejected | deprecated | superseded by ADR-0012
date: 2026-03-14
decision-makers: [platform team lead, payments tech lead]
consulted: [SRE, security]
informed: [all backend engineers]
---

# 0011. Use PostgreSQL logical replication for read models instead of Kafka Connect

## Context and problem statement

Read models for the reporting UI lag the orders database by 4-9 minutes using the nightly
plus hourly batch. Product needs < 30 s staleness by Q3. Write volume is ~400 rows/s peak.
We run no Kafka today; the team has strong Postgres operational experience.

## Decision drivers

- Staleness under 30 s at p99
- No new stateful infrastructure for a three-person team
- Must survive a primary failover without a full resync

## Considered options

1. Postgres logical replication into a reporting replica
2. Debezium + Kafka Connect into the reporting store
3. Application-level dual writes

## Decision outcome

Chosen: **option 1**, because it meets the staleness target with infrastructure we already
operate, and failover is handled by the managed service's logical slot failover.

### Consequences

- Good: no new cluster to run; lag observable through `pg_stat_replication`.
- Bad: reporting schema is coupled to the orders schema; column renames need coordination.
- Bad: if we later need fan-out to more than two consumers, we revisit (see option 2).

### Confirmation

Replication lag alert at 20 s; load test at 2x peak shows p99 lag < 10 s before acceptance.

## Pros and cons of the options

### Debezium + Kafka Connect
- Good: fan-out to many consumers, replayable.
- Bad: Kafka, Connect and schema registry to operate; estimated 0.5 FTE.

### Dual writes
- Bad: no atomicity across the two stores; lost updates on partial failure.

## More information

Design notes: docs/design/reporting-freshness.md. Revisit if consumers > 2 or write rate > 5k rows/s.
```

For the short Nygard form, keep the five headings and put options in Context.

## Workflow

```
- [ ] 1. Find the existing ADR folder and numbering (or agree on docs/adr/ with the user)
- [ ] 2. Read related ADRs; decide if this supersedes one
- [ ] 3. Draft with status "proposed", next free number, today's date
- [ ] 4. Fill context with facts and numbers; list at least two real options
- [ ] 5. State the decision in one sentence, then consequences (good AND bad)
- [ ] 6. Add a confirmation step: how we will know the decision held
- [ ] 7. Update the index; add supersession links both ways if applicable
- [ ] 8. Open as a PR; status changes to "accepted" only when the decision-makers approve
```

To create a numbered file and update the index deterministically:

```bash
python3 scripts/new_adr.py docs/adr "Use PostgreSQL logical replication for read models"
python3 scripts/new_adr.py docs/adr "Move reporting to ClickHouse" --supersedes 11
python3 scripts/new_adr.py docs/adr --index-only        # rebuild README.md index
```

The script picks the next number, writes a MADR-style skeleton with `status: proposed`,
marks a superseded ADR's status line, and regenerates `README.md` in the folder. It never
deletes files. If the repo uses adr-tools (`.adr-dir` file present), use `adr new "Title"`
and `adr new -s 11 "Title"` instead so the existing tooling stays consistent.

## Lifecycle rules

| From | To | How |
|---|---|---|
| proposed | accepted | PR approved by the named decision-makers; set the date of acceptance |
| proposed | rejected | Keep the file; record why. Rejected ADRs stop the same debate recurring |
| accepted | superseded | New ADR states `Supersedes ADR-0011`; old one gets `superseded by ADR-0015` |
| accepted | deprecated | The context no longer exists (feature removed); no replacement |

- After acceptance, only fix typos and add links. Never edit the decision or consequences
  of an accepted ADR to match what later happened; write a new one.
- Numbers are permanent and never reused, including for rejected ADRs.
- Filenames: `NNNN-kebab-title.md`, four digits, matching the heading number.

## Writing rules

- Title states the decision, not the topic: "Use PostgreSQL logical replication for read
  models", not "Read model sync".
- Context is neutral: describe forces and constraints so a reader who disagrees with the
  outcome still recognises the situation as fair.
- List options you actually considered, including "do nothing" when it was viable.
  Strawman options make the record worthless.
- Consequences must include costs. An ADR with only positive consequences was not
  thought through.
- Record the revisit trigger: the measurable condition under which this should be reopened.
- Keep it to one or two screens. Link to design docs, benchmarks and spikes rather than
  pasting them.

## Gotchas

- Writing the ADR months after the fact produces rationalisation, not history. If
  backfilling, say so in Context ("Recorded retroactively in 2026-03; original reasoning
  reconstructed from #412 and Slack thread").
- Two ADRs that contradict each other with both `accepted` is the most common log rot.
  When superseding, update both files in the same PR.
- ADRs in a wiki drift from the code. Keep them in the repo next to what they govern so
  they are reviewed in PRs and searchable by Codex.
- Do not mark an ADR accepted on the user's behalf. Draft it, and let the PR approval or
  the user's explicit instruction change the status.
- Monorepos: one log per independently deployed system, or a root log with a `scope:`
  field. Mention the location in `AGENTS.md` so future sessions find it.

## Verification

- `python3 scripts/new_adr.py docs/adr --index-only` then `git diff docs/adr/README.md`:
  every file appears once, numbers are contiguous, statuses match each file.
- `rg -n "superseded by" docs/adr` and confirm each target ADR exists and links back.
- Read the draft as a newcomer: can you state the decision, the main trade-off and the
  revisit trigger after one read? If not, tighten Context and Consequences.

## Output contract

When reporting back:

```markdown
**ADR:** docs/adr/0011-use-postgresql-logical-replication-for-read-models.md (status: proposed)
**Supersedes:** none | ADR-0007 (status updated)
**Decision:** <one sentence>
**Key trade-off:** <what we give up>
**Open questions for decision-makers:** <list, or none>
**Index:** docs/adr/README.md regenerated
```
