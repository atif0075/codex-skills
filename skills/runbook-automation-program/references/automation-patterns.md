# Automation patterns and safety backbone

Every automation this program produces shares a backbone so safety is consistent and not
re-invented per script. `runbook_lib.py` implements it; this file explains the patterns it
enforces and how to use them well.

## Dry-run by default

The script runs in dry-run unless `--yes`/`--execute` is given. In dry-run:

- Observe steps (reads) still run, so the plan reflects real current state.
- Mutations are not executed; instead the exact command/action is printed and logged as
  `would_run`.
- The script exits 0 with a printed plan a human can read and approve.

This means the first thing anyone ever does with a new automation is see what it would do.

## Idempotency

Running the automation twice must be safe. Before each mutation, check whether the desired
state already holds and skip if so (`already_done()`). Examples:

| Action | Idempotency check |
|---|---|
| Restart a service | Is it already healthy and recently started? (may still restart; decide) |
| Scale a deployment to N | Is replica count already N? |
| Clear a cache key | Is the key already absent? |
| Add a firewall rule | Does the rule already exist? |
| Drain a node | Is it already cordoned/drained? |

Idempotency makes retries and partial-failure recovery safe, and it makes auto-remediation
that fires repeatedly harmless.

## Verify end state

Do not trust exit code 0. After a mutation, assert the system reached the intended state,
with a bounded wait (`assert_eventually`). "I ran restart" is not "the worker is serving".

## Confirmation gates for destructive steps

A step marked `destructive=True` calls `confirm()`, which:

- in non-interactive mode, requires `--yes` (so CI or an alert-triggered run must opt in
  explicitly);
- in interactive mode, prompts with the action described and refuses anything but an explicit
  yes;
- always logs the decision.

Mark as destructive anything that deletes, mutates data, restarts a stateful service, changes
capacity, reroutes traffic, or is otherwise hard to undo.

## Rollback

Each destructive step declares a rollback string: the command or procedure to undo it, or an
explicit statement of why none is needed (e.g. systemd will restart the process). If you
cannot state the rollback, you are not ready to automate that step.

## Audit log

Every step logs a JSON line: timestamp, runbook name, step, actor (from env/user), args with
secrets redacted, dry-run flag, and outcome (ok/failed/would_run/skipped). Ship it where other
operational logs go. This is both an audit trail and the evidence for the idempotency test
(the second run shows no mutation).

## Pre-flight checks

Before any step, assert the preconditions: required args present, target exists, you have the
access, the system is in a state where the procedure is valid. Failing pre-flight stops the
run before any mutation. This is where you catch "wrong host", "service not installed",
"already in the target state".

## Structure: stop vs fail

- `rb.stop(reason)`: the automation decides there is nothing to do (condition not met). Exit 0,
  logged. This is normal and common (the decide step).
- raising / `assert_*` failing: something is wrong; exit non-zero so the caller (on-call or
  alert pipeline) knows it did not complete. No mutation should have happened if pre-flight
  did its job.

## Auto-remediation extra guards

Only after a human-triggered automation is proven, and only if the team agreed:

- Blast radius: act on exactly one resource per firing; never "restart all workers".
- Rate limit: a cooldown so a flapping alert cannot loop the remediation.
- Kill switch: a flag/config the team can flip to disable it instantly.
- Loud: alert when it fires, so humans know remediation happened and can investigate the
  cause.
- Still writes the audit log and still respects destructive gates.

## Choosing the language and transport

stdlib Python with `ssh`/`kubectl`/cloud CLIs via subprocess is enough for most runbooks and
keeps the automation dependency-free and reviewable. Use the platform's API client only when
the CLI is insufficient. Whatever the transport, the backbone (dry-run, idempotency, verify,
confirm, audit) is the same.

## Keep the wiki and the script together

After converting a runbook, point the wiki page at the script (path, how to run, the dry-run
command) and keep only the context/why in prose. Two sources of truth drift; the script is the
executable one.
