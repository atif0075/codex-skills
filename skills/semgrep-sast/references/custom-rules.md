# Semgrep custom rules — operators and worked examples

Read this when a generic ruleset is too broad or too narrow and you need to express a
project-specific pattern. Semgrep matches code structure, not raw text, so these rules
survive reformatting and variable renames.

## Pattern primitives

| Syntax | Meaning |
|---|---|
| `...` | Ellipsis — matches any sequence (args, statements, members) |
| `$X`, `$FUNC` | Metavariable — binds to one node; the same name must match the same code |
| `"..."` | Any string literal |
| `$X.$METHOD(...)` | Any method call on `$X` |

## Rule operators

| Key | Use |
|---|---|
| `pattern` | Must match |
| `pattern-not` | Exclude matches of this (carve out the safe form) |
| `pattern-either` | OR across several patterns |
| `pattern-inside` | Only match when nested inside this context (e.g. inside a handler) |
| `pattern-not-inside` | Exclude matches inside this context (e.g. inside a test) |
| `metavariable-pattern` | Constrain a metavariable to match a sub-pattern |
| `metavariable-regex` | Constrain a metavariable by regex |
| `focus-metavariable` | Report only the span of this metavariable |

## Example 1 — require an auth decorator on routes

```yaml
rules:
  - id: route-missing-auth
    languages: [python]
    severity: ERROR
    message: Route handler is missing the @require_auth decorator.
    patterns:
      - pattern: |
          @app.$METHOD("...")
          def $HANDLER(...):
              ...
      - pattern-not: |
          @app.$METHOD("...")
          @require_auth
          def $HANDLER(...):
              ...
```

## Example 2 — ban a dangerous function

```yaml
rules:
  - id: no-child-process-exec
    languages: [javascript, typescript]
    severity: ERROR
    message: Use execFile with an argument array, not exec with a string (command injection).
    pattern-either:
      - pattern: require('child_process').exec(...)
      - pattern: cp.exec(...)
```

## Example 3 — taint mode (source → sink)

Taint mode tracks data flow from an untrusted source to a dangerous sink and reports only
when they connect, which cuts false positives sharply.

```yaml
rules:
  - id: taint-sql-injection
    languages: [python]
    severity: ERROR
    message: Untrusted request data flows into a raw SQL execute().
    mode: taint
    pattern-sources:
      - pattern: request.$ANY
    pattern-sinks:
      - pattern: $CURSOR.execute($QUERY)
    pattern-sanitizers:
      - pattern: sanitize(...)
```

## Testing a rule

Put a fixture next to the rule: `no-raw-sql.yml` + `no-raw-sql.py`. Mark expected hits with
a `# ruleid: <id>` comment on the offending line and `# ok: <id>` on a safe line, then:

```bash
semgrep --test --config .semgrep/
```

The test passes only when the rule fires exactly on the `ruleid` lines and stays silent on
the `ok` lines. A rule without a passing test should not gate CI — it will drift into noise
or silence.

## Keeping the set healthy

- One rule, one footgun. Narrow rules are easier to trust and tune.
- Prefer `pattern-not` to carve out the safe form over suppressing every instance later.
- Review custom rules when the framework or its API changes; a rule matching an old API
  silently stops protecting you.
