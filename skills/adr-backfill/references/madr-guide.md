# MADR for backfilled decisions

MADR (Markdown Architectural Decision Records, https://adr.github.io/madr/) version 4
uses YAML front matter and a fixed section order. `scripts/new_adr.py` and
`templates/adr.md` follow it. Optional sections may be removed when there is nothing
true to put in them; that is better than filler.

## Front matter

```yaml
---
status: accepted            # proposed | accepted | rejected | deprecated | superseded by ADR-0012
date: 2019-03-14            # when the decision was made (original date for backfills)
decision-makers: backend team
consulted: ops team         # optional
informed: all engineering   # optional
---
```

## Sections

| Section | Required | Backfill guidance |
|---|---|---|
| Title (`# ...`) | yes | Short, states the decision: "Use PostgreSQL as the primary datastore", not "Database" |
| Retroactive note | backfill only | Blockquote under the title: recorded on <today>, decision around <date>, reconstructed from listed evidence |
| Context and Problem Statement | yes | The situation then: scale, team, constraints, the problem being solved. Two to five sentences |
| Decision Drivers | optional | Only drivers with a source: PR text, issue, doc, recollection |
| Considered Options | yes | Options with evidence or recollection. If unknown, say so |
| Decision Outcome | yes | "Chosen option: X, because ..." with the recorded reason, or "Reason not recorded; the evidence suggests ..." marked inferred |
| Consequences | yes | Good/bad, including consequences visible today with code references |
| Confirmation | optional | How the decision is enforced or checked today |
| Pros and Cons of the Options | optional | Only when sources discuss them |
| More Information | yes for backfills | Evidence list: commits, PRs, issues, docs, interviews (role and date); related and superseding ADRs |

## Source labels

Inside sections, label claims so readers can weigh them:

- **[evidence]** commit, PR, issue, document, or code reference.
- **[recollection: role, YYYY-MM]** what a person involved remembers.
- **[inferred]** your reasoning from the evidence, not stated by anyone.

## Example (backfilled)

```markdown
---
status: accepted
date: 2019-03-14
decision-makers: backend team
---

# Use PostgreSQL as the primary datastore

> Recorded retroactively on 2026-10-28. The decision was made around 2019-03-14;
> context and options are reconstructed from the evidence below and one interview,
> and may be incomplete.

## Context and Problem Statement

The first version stored orders in JSON files on the application server [evidence:
`git show 4f2e1a9:app/store.py`]. Concurrent writes corrupted files under load
[evidence: issue #38]. The team needed transactional storage that the two developers
already knew [recollection: backend lead, 2026-10].

## Considered Options

* PostgreSQL
* MongoDB [evidence: spike branch `spike/mongo`, deleted 2019-03-10, visible in PR #205 comments]

## Decision Outcome

Chosen option: "PostgreSQL", because orders need multi-row transactions and the team
had operated it before [evidence: PR #212 description].

### Consequences

* Good, because transactional guarantees removed the file-corruption class of bugs
  (no issues of that kind after April 2019) [evidence: issue tracker query].
* Bad, because reporting queries run on the primary today and compete with checkout
  traffic (`reports/sql/*.sql`) [inferred].

### Confirmation

All persistence goes through `app/db/session.py`; there is no automated check that
prevents another datastore from being added.

## More Information

* Evidence: a1b2c3d4 first migration `migrations/0001_init.sql`
* Evidence: PR #212 "Add Postgres and SQLAlchemy"
* Evidence: issue #38 "orders.json corrupted"
* Interview: backend lead, 2026-10
* Related: ADR-0007 (read replica for reporting, proposed)
```

## Writing tips

- One decision per ADR. If the PR made three choices, write the one that matters most
  and mention the others under More Information, or split.
- Prefer quoting the PR's own reasoning (shortly) over paraphrasing it.
- Keep it under a page or two. Link out for details.
- Use the same title style everywhere: imperative "Use X for Y", "Deploy as Z".
