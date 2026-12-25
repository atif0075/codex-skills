# Step Functions data flow reference

Read this when writing or converting the input/output mapping of states. Pick one query
language per state; JSONata is the better default for new work because one `Output` field
replaces four JSONPath filters and it has real expressions.

## JSONata states

Expressions are strings wrapped in `{% ... %}`. Anything else is a literal.

| Field | Purpose | Replaces (JSONPath) |
|---|---|---|
| `Arguments` | Build the request sent to the task or the input of a Parallel/Map branch | `InputPath` + `Parameters` |
| `Output` | Shape what the state passes on; default is the task result | `ResultSelector` + `ResultPath` + `OutputPath` |
| `Assign` | Store variables for later states | (variables also work in JSONPath) |
| `Condition` | Boolean expression in a Choice rule | `Variable` + comparison operators |
| `Items` | Array for a Map state | `ItemsPath` |

Reserved variable `$states`:

| Expression | Value |
|---|---|
| `$states.input` | The state's raw input |
| `$states.result` | Task, Parallel or Map result (only in `Output` and `Assign`) |
| `$states.errorOutput` | Error and cause (only in `Catch` `Output`/`Assign`) |
| `$states.context` | Context object: `Execution.Id`, `Execution.StartTime`, `State.EnteredTime`, `State.RetryCount`, `Task.Token`, `Map.Item.Value` |

Examples:

```json
"Assign": { "orderId": "{% $states.input.order.id %}", "total": "{% $sum($states.input.order.lines.price) %}" },
"Output": "{% { 'orderId': $orderId, 'chargeId': $states.result.Payload.id } %}"
```

```json
{
  "Type": "Choice",
  "Choices": [
    { "Condition": "{% $total >= 1000 %}", "Next": "ManualReview" },
    { "Condition": "{% $states.input.country in ['US','CA'] %}", "Next": "DomesticShipping" }
  ],
  "Default": "InternationalShipping"
}
```

Useful built-ins beyond standard JSONata: `$partition`, `$range`, `$hash`, `$random`,
`$uuid`, `$parse` (string to JSON). `$now()` and other non-deterministic functions are
evaluated when the state runs.

## JSONPath states

Processing order for a Task: `InputPath` selects part of the input, `Parameters` builds
the request (keys ending in `.$` take a path or intrinsic), the task runs,
`ResultSelector` reshapes the raw result, `ResultPath` places it into the original input,
`OutputPath` filters what is passed on.

```json
{
  "Type": "Task",
  "Resource": "arn:aws:states:::lambda:invoke",
  "Parameters": { "FunctionName": "charge-card", "Payload.$": "$.order" },
  "ResultSelector": { "chargeId.$": "$.Payload.id" },
  "ResultPath": "$.charge",
  "OutputPath": "$",
  "Catch": [{ "ErrorEquals": ["States.ALL"], "ResultPath": "$.error", "Next": "Compensate" }],
  "Next": "Ship"
}
```

- `"ResultPath": null` discards the result and passes the input through unchanged.
- `"ResultPath": "$"` (the default) replaces the whole input with the result; the common
  cause of "where did my order data go".
- Context object: `$$.Execution.Id`, `$$.Task.Token`, `$$.Map.Item.Value`.

Intrinsic functions (JSONPath only): `States.Format('order-{}', $.id)`,
`States.StringToJson($.body)`, `States.JsonToString($)`, `States.Array(...)`,
`States.ArrayPartition($.items, 50)`, `States.ArrayLength($.items)`,
`States.MathAdd($.n, 1)`, `States.UUID()`, `States.Hash($.x, 'SHA-256')`,
`States.Base64Encode(...)`.

## Converting JSONPath to JSONata

| JSONPath | JSONata |
|---|---|
| `"Parameters": { "Payload.$": "$.order" }` | `"Arguments": { "Payload": "{% $states.input.order %}" }` |
| `"ResultSelector": { "id.$": "$.Payload.id" }` plus `"ResultPath": "$.charge"` | `"Output": "{% $merge([$states.input, {'charge': {'id': $states.result.Payload.id}}]) %}"` |
| `"ResultPath": null` | `"Output": "{% $states.input %}"` |
| `"Variable": "$.total", "NumericGreaterThanEquals": 1000` | `"Condition": "{% $states.input.total >= 1000 %}"` |
| `"ItemsPath": "$.lines"` | `"Items": "{% $states.input.lines %}"` |
| `States.Format('order-{}', $.id)` | `"{% 'order-' & $states.input.id %}"` |
| `$$.Task.Token` | `$states.context.Task.Token` |

Convert a whole state at a time, then run TestState with `--inspection-level DEBUG` on it
to compare the output with the old version.
