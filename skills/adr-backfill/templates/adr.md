---
status: {proposed | accepted | rejected | deprecated | superseded by ADR-NNNN}
date: {YYYY-MM-DD of the decision; original date for backfilled ADRs}
decision-makers: {roles or teams}
consulted: {optional}
informed: {optional}
---

# {Short title stating the decision, e.g. "Use PostgreSQL as the primary datastore"}

> {Backfilled ADRs only:} Recorded retroactively on {today}. The decision was made around {date}; context and options are reconstructed from the evidence listed under More Information and from interviews, and may be incomplete.

## Context and Problem Statement

{The situation at the time and the problem being solved. Label sources: [evidence], [recollection: role, YYYY-MM], [inferred].}

## Decision Drivers

* {driver, with source}

## Considered Options

* {chosen option}
* {alternative, with source; or "Alternatives considered at the time are not recorded."}

## Decision Outcome

Chosen option: "{option}", because {recorded reason, or "reason not recorded; the evidence suggests ... [inferred]"}.

### Consequences

* Good, because {consequence, with code reference where visible today}
* Bad, because {consequence}

### Confirmation

{How the decision is enforced or checked today, or "not enforced".}

## Pros and Cons of the Options

### {option}

* Good, because {argument}
* Bad, because {argument}

## More Information

* Evidence: {commit sha and what it shows}
* Evidence: {PR / issue / document link}
* Interview: {role, YYYY-MM}
* Related: {ADR-NNNN}; Supersedes / superseded by: {ADR-NNNN}
