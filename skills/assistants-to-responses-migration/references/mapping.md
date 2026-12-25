# Assistants to Responses: detailed mapping

Use this when converting a specific call site. Confirm exact fields against the current
OpenAI API reference if a call fails; the SDK's type hints are the fastest check.

## Calls

| Assistants call | Responses replacement |
|---|---|
| `beta.assistants.create/update` | A config module in code (`model`, `instructions`, `tools`) or a dashboard Prompt |
| `beta.assistants.retrieve` | Import the config module |
| `beta.threads.create(messages=..., metadata=...)` | `conversations.create(items=..., metadata=...)` |
| `beta.threads.retrieve/update/delete` | `conversations.retrieve/update/delete` |
| `beta.threads.messages.create` | Pass the message as `input` on the next `responses.create`, or `conversations.items.create` to append without generating |
| `beta.threads.messages.list` | `conversations.items.list(conversation_id)` for new conversations; your own DB for legacy threads |
| `beta.threads.runs.create` / `create_and_poll` | `responses.create(..., conversation=conv_id)` |
| `beta.threads.runs.stream` | `responses.create(..., stream=True)` or `responses.stream(...)` |
| `beta.threads.create_and_run` | `conversations.create` then `responses.create` |
| `runs.submit_tool_outputs(_and_poll)` | Next `responses.create` with `function_call_output` items as `input` |
| `runs.cancel` | Abort the HTTP request; for `background=True`, `responses.cancel(response_id)` |
| `runs.steps.list` | Iterate `response.output` items |

## Run parameters

| Run / assistant field | Responses field |
|---|---|
| `assistant_id` | Spread your config (`model`, `instructions`, `tools`) or `prompt={"id": ..., "version": ...}` |
| `instructions` (override) | `instructions` |
| `additional_instructions` | Append to `instructions` for this request |
| `additional_messages` | Extra items at the start of `input` |
| `tools` | `tools` (same function schema, flattened: `name`, `description`, `parameters` at top level, plus `"strict": true`) |
| `tool_choice` | `tool_choice` |
| `parallel_tool_calls` | `parallel_tool_calls` |
| `temperature`, `top_p` | Same names, where the model supports them (reasoning models ignore or reject them) |
| `max_completion_tokens` | `max_output_tokens` |
| `max_prompt_tokens`, `truncation_strategy` | `truncation="auto"`; compaction for long conversations |
| `response_format` (json_schema) | `text={"format": {"type": "json_schema", "name": ..., "schema": ..., "strict": True}}` |
| `metadata` | `metadata` |
| `tool_resources.file_search.vector_store_ids` | `{"type": "file_search", "vector_store_ids": [...]}` in `tools` |
| `tool_resources.code_interpreter.file_ids` | `{"type": "code_interpreter", "container": {"type": "auto", "file_ids": [...]}}` |

## Function tool definition

```json
// Assistants (nested)
{"type": "function", "function": {"name": "get_order", "description": "...", "parameters": {...}}}

// Responses (flat)
{"type": "function", "name": "get_order", "description": "...", "parameters": {...}, "strict": true}
```

With `strict: true`, every property must be listed in `required` and
`additionalProperties` must be `false`; model optional fields as nullable types.

## Run status to Responses handling

| Run status | Responses equivalent |
|---|---|
| `queued`, `in_progress` | Request in flight; with `background=True`, `status` on `responses.retrieve` |
| `requires_action` | `response.output` contains `function_call` items |
| `completed` | `status == "completed"` with no pending function calls |
| `incomplete` | `status == "incomplete"`; check `incomplete_details.reason` (e.g. `max_output_tokens`) |
| `failed` | Exception from the SDK, or `status == "failed"` with `error` |
| `cancelled`, `expired` | Aborted request; background responses can be cancelled |

## Streaming events

| Assistants event | Responses event |
|---|---|
| `thread.run.created` | `response.created` |
| `thread.message.delta` | `response.output_text.delta` (`event.delta` is the text) |
| `thread.message.completed` | `response.output_text.done` / `response.output_item.done` |
| `thread.run.step.delta` (tool call args) | `response.function_call_arguments.delta` / `.done` |
| `thread.run.requires_action` | `response.output_item.done` with a `function_call` item, then `response.completed` |
| `thread.run.completed` | `response.completed` (carries `usage`) |
| `thread.run.failed` | `response.failed` / `error` |

Branch on `event.type`; ignore event types you do not handle so new ones do not break
the parser.

## Annotations and files

- File search citations arrive as `annotations` on `output_text` content parts with type
  `file_citation` (`file_id`, `filename`, `index`). Map `file_id` to your document titles.
- Web search citations use `url_citation` (`url`, `title`, start and end indexes).
- Code interpreter outputs are container files, cited with `container_file_citation`.
  Download them via the containers file-content endpoint while the container is alive.
- To get file search results themselves (not only citations), request
  `include=["file_search_call.results"]`.

## Usage and cost

Responses report `usage.input_tokens`, `usage.output_tokens`,
`usage.input_tokens_details.cached_tokens` and `usage.output_tokens_details.reasoning_tokens`.
Conversations replay their items as input on every turn, so long conversations grow
input cost; cap backfilled history and use truncation or compaction.
