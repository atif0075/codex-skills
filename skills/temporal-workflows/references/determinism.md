# Determinism and versioning by SDK

Read this when writing or changing workflow code, when a replay test fails with a
non-determinism error, or when patching a workflow that has running executions.

## Why it matters

A worker rebuilds workflow state by re-running the workflow function against the stored
event history. Each command the code issues (schedule activity, start timer, start child)
must match the history in type and order. Anything that can differ between the original
run and a replay breaks that match.

## Forbidden in workflow code, and the replacement

| Do not use | TypeScript | Python | Go |
|---|---|---|---|
| Wall clock | `Date.now()` is patched to workflow time; still prefer `workflowInfo()` or values passed in | `workflow.now()` | `workflow.Now(ctx)` |
| Sleep / timers | `sleep('5m')` from `@temporalio/workflow` | `await asyncio.sleep()` is intercepted; `workflow.sleep()` also works | `workflow.Sleep(ctx, d)`, `workflow.NewTimer` |
| Random, UUIDs | `Math.random()` is seeded per workflow; `uuid4()` from `@temporalio/workflow` | `workflow.random()`, `workflow.uuid4()` | `workflow.SideEffect` or pass values in |
| Network, DB, filesystem, env | Activities only | Activities only | Activities only |
| Threads / goroutines | Not available (sandboxed V8 isolate) | Do not create threads; asyncio tasks are fine | `workflow.Go`, `workflow.NewChannel`, `workflow.NewSelector`, never `go` / native channels / `select` |
| Iterating maps | Insertion-ordered, fine | Dicts ordered, fine | Go map iteration is random: sort keys first |
| Global mutable state | Isolate per workflow run, but do not rely on module state | Sandbox reloads modules; do not mutate globals | Avoid package-level vars |
| Logging | `log` from `@temporalio/workflow` (replay-aware) | `workflow.logger` | `workflow.GetLogger(ctx)` |

Python sandbox: import activity modules and third-party libraries through
`with workflow.unsafe.imports_passed_through():` so they are not re-imported per run.

TypeScript bundling: workflow code is bundled separately (`workflowsPath`). Importing a
Node module (`fs`, an HTTP client) into workflow files fails the bundle; keep activities in
separate files and import only their types (`import type * as activities`).

## Changes that are safe without versioning

- Activity implementation changes (activities are not replayed).
- Changing activity options such as timeouts or retry policy (applies to new schedules).
- Adding a signal, query or update handler.
- Changing code that runs after the point every open execution has reached is still risky;
  assume it is unsafe unless replay tests say otherwise.

## Changes that need versioning

Adding, removing or reordering activities, timers, child workflows or `condition` waits;
changing which branch issues commands; changing activity types or names.

### Patching

TypeScript:

```ts
import { patched, deprecatePatch } from '@temporalio/workflow';

if (patched('send-sms-before-email')) {
  await sendSms(order);
}
await sendEmail(order);
// Later, once no execution started before the patch is still open:
// deprecatePatch('send-sms-before-email'); then remove the old branch in a further deploy.
```

Python:

```python
if workflow.patched("send-sms-before-email"):
    await workflow.execute_activity(send_sms, order, start_to_close_timeout=timedelta(seconds=30))
await workflow.execute_activity(send_email, order, start_to_close_timeout=timedelta(seconds=30))
# later: workflow.deprecate_patch("send-sms-before-email")
```

Go:

```go
v := workflow.GetVersion(ctx, "send-sms-before-email", workflow.DefaultVersion, 1)
if v == 1 {
    if err := workflow.ExecuteActivity(ctx, SendSMS, order).Get(ctx, nil); err != nil {
        return err
    }
}
```

Patch lifecycle: (1) deploy with `patched`/`GetVersion` branch, (2) wait until all
executions that started on old code have closed (check with a visibility query), (3)
deprecate the patch, (4) remove the old branch. Skipping step 2 breaks those executions.

### Alternatives

- Short-lived workflows: drain the old task queue with old workers while new starts go to
  a new task queue or workflow type name (`OrderWorkflowV2`).
- Worker Versioning (deployment-based, pinned vs auto-upgrade behaviour) lets executions
  stay on the build they started with. Check your server and SDK versions support it before
  adopting; the API has changed across releases.

## Replay testing

Download real histories and replay them against the new code in CI:

```bash
temporal workflow show --workflow-id order-123 --output json > histories/order-123.json
```

- TypeScript: `await Worker.runReplayHistory({ workflowsPath: require.resolve('./workflows') }, history)`
- Python: `await Replayer(workflows=[OrderWorkflow]).replay_workflow(WorkflowHistory.from_json(wf_id, json_str))`
- Go: `replayer := worker.NewWorkflowReplayer(); replayer.RegisterWorkflow(OrderWorkflow); replayer.ReplayWorkflowHistoryFromJSONFile(logger, "histories/order-123.json")`

Keep a few histories per workflow type covering each branch, refresh them after each
intentional change, and fail the build on any non-determinism error.
