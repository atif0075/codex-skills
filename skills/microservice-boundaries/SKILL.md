---
name: microservice-boundaries
description: Decides whether and where to split a system into microservices - finds candidate boundaries from business capabilities, bounded contexts, team ownership and git change coupling, assigns each dataset a single owning service, and flags distributed-monolith anti-patterns such as shared databases, entity services and chatty synchronous chains. Use when planning to break up a monolith, reviewing an existing service map, merging services that always change together, or deciding which service owns a table or API.
license: MIT
---

# Microservice boundaries

A good boundary lets one team change, test, deploy and scale its service without
coordinating with another team for the common case, and each piece of data has exactly one
service allowed to write it. If most features still touch three services, the boundaries
are wrong, no matter how clean the diagrams look.

## First question: should this be split at all?

| Signal | Split helps | Split hurts |
|---|---|---|
| Teams | 3+ teams blocked on each other's releases | One team, or under ~15 engineers |
| Scaling | One part needs very different scale or hardware | Uniform load |
| Isolation | Failure or security domain must be separated (payments, PII) | No such need |
| Release cadence | Parts need different release rhythms | Everything ships together anyway |
| Operations maturity | CI/CD per service, tracing, on-call exist | No observability, manual deploys |

If the drivers are code tidiness or "modern architecture", recommend a modular monolith
with enforced boundaries ($modular-monolith) and revisit when a real driver appears.
Extracting services out of a well-modularised monolith later is cheap; merging
badly-cut services is expensive.

## Finding candidate boundaries

Use several lenses and look for where they agree:

1. **Business capabilities.** What the business does, as verbs and nouns: Catalogue,
   Pricing, Ordering, Fulfilment, Billing, Identity. Stable over years, unlike org charts.
2. **Bounded contexts.** Where terms change meaning ($domain-driven-design): "Product" in
   Catalogue vs "Item" in Fulfilment.
3. **Team ownership.** Conway's law: one service, one owning team. A service owned by two
   teams has no owner.
4. **Change coupling.** Modules that change in the same commits belong together:

```bash
python3 scripts/change_coupling.py --repo . --prefix src/ --depth 1 --since "12 months ago"
python3 scripts/change_coupling.py --repo . --prefix app/domains/ --min-commits 10 --top 40
```

The script reads `git log` (offline, standard library only) and prints module pairs with
how often they change together. Above roughly 30% co-change in both directions, treat the
pair as one unit or redesign the interface between them before splitting.

5. **Data affinity.** Tables joined in the same queries and updated in the same
   transactions should usually stay together:

```bash
rg -n "JOIN\s+\w+" --glob '*.{sql,py,rb,ts,java,go}' | head -50
```

## Rules for a boundary

- **Single writer per dataset.** One service owns each table/collection and is the only
  writer. Others get data through its API, its events, or a replicated read model.
- **No shared database schemas** across services. A shared database server with separate
  schemas and credentials per service is acceptable as an interim step.
- **Autonomy on the hot path.** A user request should be served by one service plus data
  it already holds. Count synchronous hops on the top journeys; more than two is a smell.
- **Consistency inside, eventual across.** Invariants that need a single transaction must
  live in one service. Cross-service consistency goes through sagas ($saga-pattern) and
  reliable events ($outbox-pattern).
- **Capability, not entity.** "Customer service" that every other service calls for CRUD
  is an entity service and becomes a bottleneck. Split by what is done with customers
  (Identity, Loyalty, Credit), each holding the attributes it needs.

## Anti-patterns to flag

| Anti-pattern | How to spot it | Fix |
|---|---|---|
| Distributed monolith | Services must deploy together; lockstep version bumps | Merge, or move the shared logic to one owner |
| Shared database | Two services write the same table; migrations need cross-team sign-off | Assign an owner; others migrate to its API/events |
| Entity (CRUD) services | `UserService`, `ProductService` with getters, called by everything | Re-cut by capability; replicate needed attributes |
| Chatty synchronous chain | One request fans through 4+ services serially | Move data closer (event-carried state), merge, or aggregate at a BFF |
| Nano-services | One endpoint or function per service, one team runs 30 | Merge into capability-sized services |
| Shared domain library | A `common-models` package all services pin | Contracts as schemas (OpenAPI, Avro), not shared code |
| Two-team ownership | Pager rotation spans teams; nobody can say no | Pick one owner |

## Splitting procedure (from a monolith)

```
- [ ] 1. Confirm a real driver (table above) and record an ADR
- [ ] 2. Choose the first candidate: clear capability, low change coupling, few inbound calls
- [ ] 3. Make it a module inside the monolith first; enforce its boundary
- [ ] 4. Give the module its own schema/tables; remove foreign keys and joins from outside
- [ ] 5. Put an interface (in-process API) in front of it; route all callers through it
- [ ] 6. Extract to a service behind the same interface; strangle callers over (strangler fig)
- [ ] 7. Migrate data ownership; other parts read via API/events, never the tables
- [ ] 8. Measure: deploys per week, cross-service changes per feature, p99 latency
```

Steps 3-5 deliver most of the value and are reversible. Step 6 onwards is where network,
deployment and consistency costs arrive. For incremental routing patterns during step 6,
see $strangler-fig-migration.

Data migration needs care: cutovers, backfills and dual-read periods can lose or
duplicate data. Show the plan and get explicit user confirmation before any step that
moves or deletes production data.

## Sizing guidance

- A service should be ownable by one team and understandable by one engineer in a few days.
- Prefer fewer, larger services at first. Splitting later along a seam that proved itself
  is easier than merging.
- Count the operational overhead per service: CI pipeline, dashboards, alerts, on-call
  runbook, dependency updates. If the team cannot afford that per service, there are too many.

## Gotchas

- Splitting by technical layer (frontend service, backend service, database service) is
  not a service boundary; every feature then touches all of them.
- Reporting and search need data from everywhere. Feed them from events or CDC into a
  dedicated read store instead of letting them query every service.
- Moving a foreign key across a service boundary moves referential integrity into
  application code. Decide what happens when the referenced entity is deleted.
- Authorisation logic duplicated across services drifts. Centralise policy decisions
  (a policy service or library with a single source) even if enforcement is distributed.
- Latency budget: every hop adds network time and failure probability; check the top
  journey's p99 against the SLO before and after.

## Verification

- For the last 20 features (or the planned ones), count how many services each touches.
  Most should touch one.
- Every table has exactly one writing service (grep connection strings and migrations).
- Change-coupling report after the split shows low co-change across service boundaries.
- Each service deploys independently in CI without coordinated releases.

## Output contract

```markdown
**Recommendation:** split now | modular monolith first | merge services X and Y
**Drivers:** <the real reasons>
**Proposed services:** | Service | Capability | Owning team | Data it owns | Sync deps |
**Evidence:** change-coupling top pairs, shared tables found, hop count on top journeys
**Anti-patterns found:** <list with fix>
**First extraction:** <candidate>, steps, rollback point, data migration needing sign-off
```
