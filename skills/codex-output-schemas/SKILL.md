---
name: codex-output-schemas
description: Produces machine-readable results from Codex with codex exec --output-schema, -o/--output-last-message, --json event streams and the SDK outputSchema option, designing strict-mode JSON Schemas (all fields required, additionalProperties false, nullable optionals), linting them and validating outputs with a bundled script before CI, bots or dashboards consume them. Use when the user needs JSON from Codex for downstream tooling, a schema for codex exec, a parser for Codex results in CI, or when structured output comes back malformed or rejected.
license: MIT
---

# Structured output from Codex

Structured output is done well when the schema is valid under strict structured-output
rules, encodes the decisions downstream code makes (enums, not prose), the result file
is validated before anything acts on it, and failure paths (no output, invalid JSON,
failed turn) are handled explicitly.

## Choose the channel

| Need | Use |
|---|---|
| Final answer as JSON in a file | `codex exec --output-schema schema.json -o result.json "<prompt>"` |
| Final answer as plain text in a file | `-o result.md` without a schema |
| Every event: commands, file changes, usage | `--json` (JSONL on stdout) |
| Both JSON answer and event log | `--output-schema` + `-o result.json` + `--json > events.jsonl` |
| From TypeScript | `thread.run(prompt, { outputSchema })`, then `JSON.parse(turn.finalResponse)` |

`codex exec` streams progress to stderr and prints only the final message to stdout;
`-o` writes the final message to a file and still prints it. The prompt can be an
argument or come from stdin (`codex exec - < prompt.md`).

## Workflow

```
- [ ] 1. Write down what the consumer decides from the output
- [ ] 2. Design the schema (strict rules below)
- [ ] 3. Lint it: python3 scripts/check_schema.py schema.json
- [ ] 4. Prompt for the content, not the format
- [ ] 5. Run, then validate the result before use
- [ ] 6. Handle every failure path in the consumer
```

### 1. Start from the consumer

List the branches downstream code takes ("fail the build if any finding is high",
"label the PR with the area") and give each one a field with a closed set of values.
Free text is for humans; enums and booleans are for code.

### 2. Strict schema rules

Codex sends the schema as a strict JSON-schema response format, so follow strict
structured-output rules:

- Root is `"type": "object"` (not an array, not `anyOf`).
- Every object sets `"additionalProperties": false`.
- Every property is listed in `required`. Express "optional" as nullable:
  `"type": ["string", "null"]`.
- Use `enum` for categories, `integer` for counts and line numbers, arrays with `items`.
- Supported composition: `anyOf`, and `$defs` with `$ref` for reuse. Avoid `allOf`,
  `oneOf`, `not`, `if`/`then`/`else`, `patternProperties`.
- No free-form objects (`{"type": "object"}` without `properties`); model maps as
  arrays of `{key, value}` objects.
- Keep nesting shallow (the script warns beyond 10 levels).

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["verdict", "summary", "findings"],
  "properties": {
    "verdict": { "type": "string", "enum": ["pass", "fail", "needs_human"] },
    "summary": { "type": "string" },
    "findings": {
      "type": "array",
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["severity", "file", "line", "title", "suggestion"],
        "properties": {
          "severity": { "type": "string", "enum": ["high", "medium", "low"] },
          "file": { "type": "string" },
          "line": { "type": ["integer", "null"] },
          "title": { "type": "string" },
          "suggestion": { "type": ["string", "null"] }
        }
      }
    }
  }
}
```

### 3. Lint

```bash
python3 scripts/check_schema.py schema.json
```

Errors (exit 1) for a non-object root, missing `additionalProperties: false`,
properties absent from `required`, free-form objects, arrays without `items` and
unsupported composition keywords. Warnings for keywords strict mode may ignore and
deep nesting. Fix every error before running Codex.

### 4. Prompt for content

The schema fixes the shape; the prompt still has to define the meaning:

```text
Review the diff between origin/main and HEAD for correctness and security issues.
verdict: "fail" if any high-severity finding, "needs_human" if you could not run
the tests, otherwise "pass". line: the first changed line of the issue, or null
for file-level findings. Do not report style issues.
```

### 5. Run and validate

```bash
codex exec --sandbox read-only --output-schema schema.json -o result.json \
  --json "$(cat review-prompt.md)" > events.jsonl
python3 scripts/check_schema.py schema.json --validate result.json || exit 1
jq -e '.verdict != "fail"' result.json > /dev/null   # gate on a field
```

`--validate` checks types (including nullable unions), required fields, enums,
`const`, `anyOf`, nested objects and arrays, unexpected properties, and local `$ref`s.

In TypeScript:

```ts
const turn = await thread.run(prompt, { outputSchema: schema });
const result = JSON.parse(turn.finalResponse);       // throws on non-JSON
if (!isReviewResult(result)) throw new Error("schema mismatch");   // your validator, e.g. zod
```

A zod schema can be converted with `zod-to-json-schema` using `target: "openAi"`.

### 6. Failure paths the consumer must handle

| Failure | Detect | Do |
|---|---|---|
| Turn failed | non-zero exit; `turn.failed` in `events.jsonl`; SDK `run()` throws | Fail the job with the error message |
| No result file or empty file | `test -s result.json` | Fail; never treat missing as "pass" |
| Not JSON | `jq -e . result.json` fails | Fail; keep the raw file as an artifact |
| Valid JSON, wrong shape | `check_schema.py --validate` | Fail; log the validation errors |
| Semantically wrong (e.g. line numbers off) | Spot checks against the diff | Tighten prompt definitions |

## Reading the `--json` event stream

```bash
jq -r 'select(.type=="item.completed" and .item.type=="command_execution")
       | "\(.item.exit_code)\t\(.item.command)"' events.jsonl          # commands run
jq -c 'select(.type=="item.completed" and .item.type=="file_change") | .item.changes' events.jsonl
jq -c 'select(.type=="turn.completed") | .usage' events.jsonl          # token usage
jq -r 'select(.type=="thread.started") | .thread_id' events.jsonl      # for exec resume
```

With a schema, the final `agent_message` item's `text` is the JSON string.

## Gotchas

- Making a field optional by leaving it out of `required` fails strict mode; use a
  nullable type and require it.
- Enum values are case-sensitive contracts; changing `"high"` to `"HIGH"` breaks
  consumers silently. Version the schema file in the repo next to the consumer.
- Long free-text fields invite the model to dump reasoning; cap them in the prompt
  ("summary: at most 3 sentences").
- `-o` overwrites the file each run; write to a unique path per job in parallel CI.
- Large outputs (hundreds of findings) are better as a file the agent writes in the
  workspace plus a small schema'd summary pointing to it.
- Read-only runs cannot write files, so with `--sandbox read-only` rely on `-o`, not on
  the agent writing results itself.
