# Toil and prioritization

## What toil is

Toil (as defined in Google's SRE practice) is operational work that is manual, repetitive,
automatable, tactical (not strategic), devoid of enduring value, and that scales linearly with
service size. Answering the same page and running the same five commands at 3am is toil.
Designing a new capacity model is not.

Not all manual work is toil. Overhead (email, meetings, expense reports) is separate. Novel
investigation is not toil. Automate toil; do not try to automate judgment.

## What makes a runbook a good automation candidate

| Good candidate | Poor candidate |
|---|---|
| Frequent (fires often) | Rare (automation rots before it is needed again) |
| Deterministic steps | Heavy human judgment at each step |
| Clear trigger (a specific alert) | "When things feel slow" |
| Reversible or low-impact | Irreversible with no rollback and high blast radius |
| Well understood by the team | Nobody is sure why the steps work |
| Stable target system | System being rewritten next quarter |

A rare but catastrophic procedure (regional failover) may still be worth automating for
correctness and speed under pressure, but treat it as high-risk: extensive testing, game-days,
and a human at the controls.

## Scoring

`runbook_rank.py` computes:

- value = page_frequency (over the window) x manual_minutes_per_occurrence. This is the toil
  the automation could remove.
- risk flags: destructive step present, touches a stateful system, or no clear rollback.
- rank: high value first, but a risk flag pushes an item down within its value tier so you
  build confidence on safe automations before risky ones.

The numbers are only as good as the inputs. Page frequency should come from the incident
tool; manual minutes from the on-call's experience (an estimate, label it so).

## Prioritize the first batch

Pick 3-5 that are frequent, reversible and well understood. Early wins:

- build the team's trust in the dry-run/confirmation pattern,
- exercise the shared library so later automations are quick,
- produce a clear toil number that justifies continuing.

Leave the scary irreversible ones until the pattern is proven.

## The deeper question

For the highest-frequency runbooks, ask whether the page should exist at all. A runbook run 40
times a month is 40 signals that something upstream is wrong. Automating the remediation
removes the toil but not the cause. Record these as "automated, but recommend a root-cause
fix" so the frequency itself becomes a backlog item, not a permanently automated symptom. The
free `$root-cause-analysis` and `$postmortem-writing` skills cover the follow-up.

## Measuring toil removed honestly

- Measured: occurrences from real page data x the automation's elimination of the manual
  minutes (the human now runs one command, or nothing for auto-remediation).
- Estimated: when frequency or duration is the on-call's recollection. State the basis.
- Do not count toil removed for an automation that is not yet in the path; count it when it is
  live and being used, or label it projected.
- Re-measure after a quarter; projected savings and realized savings differ.
