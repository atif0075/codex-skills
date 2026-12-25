# A lightweight ADR process that keeps going

The backfill is a one-off; the process is what makes the log stay true. Keep it small
enough that writing an ADR takes under an hour.

## When to write one

Write an ADR when a change:

- introduces or removes a datastore, framework, language, runtime, or major library
  family;
- changes how the system is deployed, scaled, secured, or observed;
- sets a pattern other code must follow (API style, error handling, module boundaries,
  multi-tenancy, event schema rules);
- is expensive to reverse, or has been debated more than once.

Not for: routine library upgrades, bug fixes, refactors within one module.

## Lifecycle

```
proposed --(review, PR merged)--> accepted
proposed --(review, PR closed)--> rejected     (keep the file: the "no" is valuable)
accepted --(new ADR replaces it)--> superseded by ADR-NNNN
accepted --(no longer applies, nothing replaces it)--> deprecated
```

Rules:

- Accepted ADRs are not rewritten. Corrections of fact are fine; changes of decision
  need a new ADR that supersedes the old one (`new_adr.py --supersedes N`).
- The PR that implements a decision links its ADR; the ADR links back in More Information.
- An ADR can be proposed in its own PR before implementation starts; review happens
  there, with the people listed in `consulted`.

## Files and tooling

```
docs/decisions/
  README.md                       index (generated: new_adr.py --reindex)
  0001-use-postgresql-as-the-primary-datastore.md
  0002-...
scripts/new_adr.py                copied from this skill
```

Alternatives teams already use, all compatible with MADR files:

- adr-tools (`adr new "Title"`; default folder `doc/adr`, Nygard format; you can keep
  MADR by editing its template).
- log4brains (`npx log4brains adr new`; MADR-based, can publish a static site).

Pick one; do not mix numbering schemes.

## PR template prompt

```markdown
### Architecture
- [ ] This PR does not make an architectural decision
- [ ] This PR implements ADR-____ (link)
- [ ] This PR makes a decision that needs an ADR: ____ (create with `python3 scripts/new_adr.py "Title"`)
```

## Optional CI check

```yaml
name: adr
on:
  pull_request:
    paths: ["docs/decisions/**"]
jobs:
  adr:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: front matter present
        run: |
          fail=0
          for f in docs/decisions/[0-9][0-9][0-9][0-9]-*.md; do
            head -6 "$f" | grep -q '^status: ' || { echo "$f: missing status"; fail=1; }
            head -6 "$f" | grep -q '^date: ' || { echo "$f: missing date"; fail=1; }
          done
          exit $fail
      - name: index current
        run: |
          cp docs/decisions/README.md /tmp/index.before
          python3 scripts/new_adr.py --reindex --dir docs/decisions
          diff -u /tmp/index.before docs/decisions/README.md
```

## Review and ownership

- CODEOWNERS: `/docs/decisions/ @org/architecture` (or the tech leads group).
- A monthly 15-minute look at proposed ADRs older than 30 days: accept, reject or close.
- New engineers read the ADR index in their first week; it answers most "why" questions.
