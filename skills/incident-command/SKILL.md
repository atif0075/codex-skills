---
name: incident-command
description: Runs an operational incident from declaration to stand-down - severity levels, the incident commander, operations, communications and scribe roles, a fixed update cadence, mitigation-first decision making, a live timeline, handovers between commanders, and the hand-off into a blameless review - with ready-to-use internal and customer update templates. Use when an outage or major degradation is happening now, when asked to act as or support the incident commander, to draft status updates, to set up severity definitions and an incident process, or to run a game day.
license: MIT
---

# Incident command

Done well means: an incident is declared early, one person is clearly in charge, the
people fixing are shielded from the people asking, users and stakeholders get updates
on a promised cadence, mitigation beats root-cause hunting, and a complete timeline
exists when the incident closes.

## Severity levels

Agree these before an incident; adapt the numbers to the business:

| Sev | Definition | Response | Update cadence |
|---|---|---|---|
| SEV1 | Critical journey down or data loss/exposure for many customers | Page IC and on-call immediately, all hands as needed, exec notified | Internal every 15-30 min, status page every 30 min |
| SEV2 | Major degradation, a key feature down, or a subset of customers fully blocked | Page on-call, IC assigned | Internal every 30 min, status page if customer-visible |
| SEV3 | Minor impact with a workaround, or risk of escalation | Owning team during working hours | Ticket updates |

Rules: declare at the higher severity when unsure and downgrade later; declaring costs
little, late declaration costs a lot. Security incidents (suspected breach, data
exposure) follow the security process in parallel; see `$incident-response`.

## Roles

| Role | Does | Does not |
|---|---|---|
| Incident commander (IC) | Owns decisions, priorities, roles, cadence; asks "what is the current mitigation plan?" | Debug or type commands |
| Operations lead | Directs the technical investigation and mitigation, assigns workstreams | Talk to stakeholders |
| Communications lead | Drafts and sends internal updates and status page posts after IC approval | Make technical decisions |
| Scribe | Keeps the timeline: time (UTC), who, what, decision | Filter or editorialise |
| Subject matter experts | Investigate assigned questions, report back to ops lead | Make silent production changes |

In a small team one person may hold IC plus comms, but the IC should never also be the
main hands-on debugger for SEV1. Codex can act as scribe and comms drafter; any
production action or outward message still needs the human IC's approval.

## First 15 minutes

- [ ] Declare: open the incident channel (`#inc-<date>-<short-name>`), set severity, name the IC
- [ ] State known impact in one sentence: who, what, since when, how measured
- [ ] Assign ops lead, comms lead and scribe (or note who doubles)
- [ ] Ask: what changed recently (deploys, flags, config, provider status)?
- [ ] Choose the first mitigation to try, with a time box
- [ ] Post the first internal update; decide whether to post on the status page
- [ ] Set a timer for the next update

## Running the incident

The IC loop, every 10-15 minutes:

1. **Status**: what do we know, what changed since the last check?
2. **Plan**: what is each workstream doing, and by when do they report back?
3. **Decision**: continue, try the next mitigation, escalate, or bring in more people?
4. **Comms**: is an update due? Approve the draft.

Decision principles:

- Mitigate first: rollback, failover, feature flag off, scale up, rate limit, block bad
  traffic. Understanding why can wait until users are fine.
- Prefer reversible actions. Before an irreversible one (data deletion, restoring a
  backup over live data, mass customer messaging), the IC states it, hears objections,
  and records the decision and who approved it.
- One change at a time per system, announced in the channel before it is made.
- Time-box hypotheses: "If this has not shown results by 14:40 we try the rollback."
- Bring in help early; escalation is cheap compared to a long outage.
- Watch for fatigue: SEV1s longer than about 3-4 hours need planned handovers.

## Communication

Internal updates go to the incident channel and a broader announcements channel;
customer updates go to the status page and, for SEV1, possibly account managers. Every
update states impact, what is being done, and when the next update comes. Templates for
internal updates, status page phases, executive summaries and handovers are in
[references/comms-templates.md](references/comms-templates.md); read it when drafting
any update.

Status page posts, emails to customers and messages to executives are outward-facing.
Draft them, show them to the IC (the user), and send or publish only after explicit
approval of the exact text. Never speculate about root cause or blame a vendor in
customer-facing text.

## Timeline

Scribe format, UTC, appended live:

```text
14:02 Alert CheckoutHighErrorRate fired (5xx 12%)
14:05 @maria declared SEV2, IC @maria, ops @dev, comms @li, scribe @sam
14:09 Deploy 2026.03.14-2 at 13:55 identified as candidate
14:12 DECISION: roll back checkout to 2026.03.14-1 (approved by IC)
14:19 Rollback complete; 5xx falling
14:31 5xx at baseline for 10 min; status page moved to Monitoring
15:01 Resolved; postmortem owner @dev, due 2026-03-21
```

Record decisions, hypotheses ruled out, commands run against production, and customer
communications. These become the postmortem's backbone.

## Handover

When the IC changes (shift end, fatigue, escalation), do it explicitly in the channel:
current impact, current hypothesis and mitigation, open workstreams with owners, next
update time, pending decisions. The incoming IC states "I am IC now". Use the handover
template in the references file.

## Stand-down

Resolve when the user impact has ended and stayed ended for a period you agreed on
(often 30-60 minutes), not when the fix is merged. Then:

- [ ] Final internal update and status page resolution (approved text)
- [ ] Revert temporary mitigations or ticket them with owners
- [ ] Assign a postmortem owner and date (within 5 business days for SEV1/SEV2)
- [ ] Preserve evidence: dashboards links with fixed time ranges, logs, timeline
- [ ] Thank people; check whether anyone needs time off after a night incident

Write the review blameless and focused on systems; see `$postmortem-writing`.

## Game days

Practise with a planned scenario in staging (or a controlled production fault with
approval): rotate the IC role, time the first 15-minute checklist, and fix what slowed
the team. See `$chaos-engineering` for fault injection.

## Verification

An incident was run well if: the severity, roles and timeline are recorded; every
update went out within the promised cadence; mitigation came before root-cause work;
each production change has an approver in the timeline; and the postmortem has an owner
and date.

## Gotchas

- Twenty people in one channel all debugging: the IC must assign workstreams and move
  side discussions to threads or breakout channels.
- Status page silence is worse than "still investigating"; customers assume nobody knows.
- Executives joining the main channel pull responders into explanations; give them a
  separate stakeholder channel and regular summaries.
- Declaring "resolved" the moment graphs improve leads to reopened incidents; wait out
  the agreed quiet period.
