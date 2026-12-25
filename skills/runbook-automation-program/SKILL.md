---
name: runbook-automation-program
description: Turns wiki runbooks into tested, idempotent automation - inventories every runbook and ranks it by how often it is used and how risky it is, converts the manual steps into scripts with a mandatory dry-run, pre-flight safety checks, confirmation gates for destructive actions and an audit log, links each automation from the alert that triggers it, and tracks the on-call toil hours removed. Produces runnable automations with tests and a toil-reduction ledger. Use when asked to "automate our runbooks", "reduce on-call toil", "turn this wiki page into a script", "we keep doing the same manual fix", "codify our operational procedures", or when a team's pages are dominated by repetitive manual remediation.
license: MIT
---

# Runbook Automation Program

Done well means: there is an inventory of runbooks ranked by page frequency and risk; the
high-value ones are converted into automations that are idempotent, default to a dry-run that
shows exactly what would change, run pre-flight safety checks, gate destructive steps behind
explicit confirmation, and write an audit log; each automation is tested against a fixture or
staging and linked from the alert that fires it; and `templates/report.md` records the
runbooks automated, the manual steps eliminated, and the measured or estimated toil hours
removed (estimates labeled as such, with their basis).

## Before you start

Ask for, or confirm:

- [ ] Where runbooks live (wiki, repo, Confluence, Notion) and read access.
- [ ] Page/incident data to rank by frequency (PagerDuty/Opsgenie export, alert history), or
      the on-call's own sense of which runbooks are run most if no data exists.
- [ ] The environments and systems the automations will touch, and credentials scoped to what
      each needs (least privilege; a read-only role for discovery).
- [ ] Who approves putting an automation into the production path, and the change process.
- [ ] Whether the team wants human-triggered automation (a script on-call runs) or
      auto-remediation (fires from the alert). Start with human-triggered.

Hard stops. Ask before:

- Running any converted automation against production for the first time. The first real run
  is a dry-run, reviewed with the owner; then a supervised live run; then unattended.
- Automating a destructive or irreversible step (delete, scale-to-zero, failover, data
  mutation, restart of a stateful service) without a confirmation gate and a tested rollback.
- Wiring auto-remediation that fires without a human. That needs an explicit decision, a blast
  radius limit, a rate limit, and a kill switch. Default to human-triggered.
- Embedding credentials in a script. Use the environment, a secrets manager, or the
  platform's identity. For secret handling hand off to `$secrets-management`.

A runbook that exists because the system is broken is a candidate for a fix, not automation.
Flag runbooks that automate around a bug; automating a workaround can hide the real problem.

## Phase 1: Inventory and rank

```
- [ ] 1.1 Collect every runbook
- [ ] 1.2 Join to page/incident frequency
- [ ] 1.3 Score by value and risk; pick the first batch
```

Collect the runbooks and get them into a simple table (title, link, the alert/trigger it
responds to, rough step count). Join page frequency from the incident tool. The bundled
scorer ranks them so you automate the ones that pay off first.

```bash
python3 scripts/runbook_rank.py --runbooks .rb/runbooks.csv --pages .rb/page-counts.csv --out .rb/ranked.csv
```

`runbooks.csv`: id,title,trigger,steps,manual_minutes,destructive(yes/no),link.
`page-counts.csv`: trigger,count_30d (or count over whatever window you have).

The scorer computes a value score (frequency x manual minutes) and a risk flag (destructive,
touches stateful systems, or no clear rollback), and sorts so high-value low-risk runbooks
come first. Read `references/toil-and-prioritization.md` for the scoring rationale and what
makes a runbook a good vs bad automation candidate.

Pick a first batch of 3-5. Prefer frequent, well-understood, reversible procedures with a
clear trigger.

Exit gate: a ranked inventory exists and the first batch is chosen with the owner; runbooks
that are really bug workarounds are flagged separately.

## Phase 2: Decompose a runbook into automatable steps

For each runbook in the batch, read it and rewrite the steps as a precise sequence. Classify
every step:

| Step class | Treatment |
|---|---|
| Observe (read a metric, check status) | Automate as a check; its output drives decisions |
| Decide (if X then Y) | Encode as an explicit condition on an observed value |
| Mutate (restart, scale, clear, reroute) | Automate with dry-run + idempotency + (if destructive) confirmation |
| Human judgment (is this the right fix?) | Keep as a gate: the script pauses and asks, or stops and hands back |
| Escalate / notify | Automate the notification; do not automate the decision to escalate out of a human's hands unless agreed |

Find the hidden assumptions: a wiki step like "restart the worker" assumes which host, which
service manager, how to tell it came back healthy. The automation must make those explicit and
verify the end state, not just issue the command.

Exit gate: each runbook has a written step list with every step classified and the
destructive steps and their rollback identified.

## Phase 3: Build the automation

Read `references/automation-patterns.md` before writing. Every automation this program
produces has the same backbone, provided by the bundled library so you do not re-implement it:

```bash
cp scripts/runbook_lib.py .rb/
```

`runbook_lib.py` (stdlib only) gives you: argument parsing with `--dry-run` (default on) and
`--yes`; a `Step` runner that logs each action as structured JSON to an audit log; a
`confirm()` gate that refuses to proceed on a destructive step unless `--yes` or interactive
confirmation; an idempotency helper (`already_done()` check before each mutation); and a
`preflight()` wrapper for safety assertions.

Skeleton of a converted runbook (restart-stuck-worker example):

```python
#!/usr/bin/env python3
import sys
from runbook_lib import Runbook, sh

rb = Runbook("restart-stuck-worker", description="Restart a worker whose queue age exceeds threshold")

@rb.preflight
def checks(ctx):
    rb.assert_true(ctx.args.host, "host is required")
    rb.assert_true(sh(f"ssh {ctx.args.host} systemctl is-enabled worker", check=False).ok,
                   "worker service not found on host")

@rb.step(observe=True)
def queue_age(ctx):
    out = sh(f"ssh {ctx.args.host} curl -s localhost:9100/queue_age").stdout
    ctx.state["age"] = int(out or 0)
    return f"queue age = {ctx.state['age']}s"

@rb.step()
def decide(ctx):
    if ctx.state["age"] < ctx.args.threshold:
        rb.stop(f"queue age {ctx.state['age']}s below threshold {ctx.args.threshold}s; nothing to do")

@rb.step(destructive=True, rollback="worker restarts on its own via systemd; no manual rollback needed")
def restart(ctx):
    rb.confirm(f"restart worker on {ctx.args.host}")
    sh(f"ssh {ctx.args.host} sudo systemctl restart worker")  # skipped automatically in dry-run

@rb.step(observe=True)
def verify(ctx):
    rb.assert_eventually(lambda: sh(f"ssh {ctx.args.host} systemctl is-active worker").stdout.strip() == "active",
                         timeout=60, desc="worker active")

if __name__ == "__main__":
    rb.add_arg("--host"); rb.add_arg("--threshold", type=int, default=300)
    sys.exit(rb.main())
```

Rules the library enforces or you must follow:

- Dry-run is the default. In dry-run, mutations are logged with exactly what would run and
  skipped; observes still run (reads are safe) so the plan is realistic.
- Idempotent: running twice is safe and the second run is a no-op where the state is already
  correct. Check before you change.
- Verify the end state, not just that the command exited 0.
- Every action goes to the audit log with timestamp, actor, args (secrets redacted), and
  outcome.
- Destructive steps declare a rollback (or state why none is needed) and require confirmation.

Exit gate: the automation runs clean in dry-run and prints a readable plan; the code review
has checked idempotency and the confirmation gates.

## Phase 4: Test

- [ ] Dry-run against a realistic fixture or staging; the printed plan matches the runbook.
- [ ] Idempotency test: run twice; the second run is a no-op (assert the audit log shows no
      mutation the second time). The library's test helper supports this.
- [ ] Failure injection: make a pre-flight assertion fail and confirm the automation stops
      before any mutation.
- [ ] A supervised live run in a safe environment (staging, or a single production instance
      with the owner watching), reviewed against the audit log.

```bash
python3 .rb/restart-stuck-worker.py --host staging-1 --dry-run          # prints the plan, changes nothing
python3 scripts/runbook_lib.py --selftest                                # exercises the library's gates
```

Exit gate: dry-run, idempotency and failure-injection tests pass; the owner approved the live
behavior from the supervised run.

## Phase 5: Link from the alert and (optionally) stage auto-remediation

- Put the automation command in the alert's runbook field / annotation so on-call can run it
  directly from the page. Replace the wiki prose link with the command (and keep the prose for
  context).
- If the team agreed to auto-remediation for a specific, low-risk, well-tested automation:
  stage it with a blast-radius cap (acts on one resource), a rate limit (won't loop), a kill
  switch (a flag that disables it), and alerting when it fires. It still writes the audit log.
  Keep a human in the loop for anything destructive.

Exit gate: each automation is reachable from its trigger; any auto-remediation has its guards
in place and the owner signed off.

## Phase 6: Measure toil removed and report

Toil is manual, repetitive, automatable operational work that scales with service size. For
each automated runbook:

- toil removed per occurrence = manual minutes it took a human.
- occurrences = page frequency over the window.
- toil hours removed (period) = minutes x occurrences / 60.

Measure occurrences from real page data where you have it. Where you only have the on-call's
estimate of frequency or duration, label the result an estimate and state the basis (e.g.
"on-call estimate of ~8 pages/month at ~20 min each"). Never present an estimate as measured.

```bash
python3 scripts/runbook_rank.py --toil-ledger .rb/ranked.csv --automated .rb/automated.csv --out .rb/ledger.md
```

Fill `templates/report.md`: the ranked inventory, each automated runbook with its step
classification and safety gates, the test evidence (dry-run plan, idempotency proof), the
alert links, and the toil ledger separating measured from estimated numbers.

## Pitfalls

- Automating a runbook that is really a workaround for a bug; fix the bug instead, or at least
  flag it.
- No dry-run, so the first production run is also the first test.
- Not idempotent: a retry doubles the action (two restarts, two scale-ups).
- Checking exit code 0 instead of verifying the system reached the intended state.
- Destructive steps with no confirmation and no rollback.
- Auto-remediation with no rate limit that loops and amplifies an incident.
- Secrets hard-coded in the script.
- Claiming toil hours as measured when they are the on-call's rough estimate.
- Automating a procedure nobody understands; if the runbook is unclear, clarify it with the
  owner before encoding it, or you automate a mistake.
- Leaving the wiki runbook and the script to drift apart; point the wiki at the script.
