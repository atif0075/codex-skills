---
name: semgrep-sast
description: Runs Semgrep static analysis to find security bugs in source — injection, SSRF, hardcoded secrets, unsafe deserialization, weak crypto — tunes the ruleset to cut false positives, writes custom rules for project-specific patterns, and gates CI on new findings only. Use when asked to set up SAST, add Semgrep to CI, write a custom rule, or triage a noisy Semgrep report. Not for dependency CVEs (SCA).
license: MIT
---

# Semgrep SAST

Semgrep is valuable when its output is trusted — a small ruleset that fires on real bugs,
custom rules for your own footguns, and a CI gate that blocks only *new* findings. A report
no one reads because it is 90% noise is worse than no scan. Tune relentlessly.

## Inspect first

Read `AGENTS.md` and detect languages. Semgrep ships curated rulesets; start narrow, not
with everything. Semgrep downloads rules from the registry by default (needs network) or
runs fully offline with `--config` pointing at a local rules dir — note which you use, since
Codex's sandbox may block the registry.

## Run

```bash
# Curated security rules for auto-detected languages (registry)
semgrep --config=p/security-audit --sarif -o semgrep.sarif .
# Owasp-focused + secrets
semgrep --config=p/owasp-top-ten --config=p/secrets .
# Offline: only your own rules
semgrep --config=./.semgrep/ .
```

Useful rule packs: `p/security-audit`, `p/owasp-top-ten`, `p/secrets`, `p/ci`, and
language packs (`p/javascript`, `p/python`, `p/golang`). `p/default` is broad and noisy —
prefer targeted packs.

## Triage and tune

The first run is always noisy. Work the list down:

1. **Confirm or dismiss each finding** by reading the code — is untrusted input reaching the
   sink, or is the match a false positive (sanitized, constant, test code)?
2. **Suppress precisely**, never globally:
   - Inline: `// nosemgrep: <rule-id>` on the line, with a comment saying why.
   - Path: add a `paths:` exclude in the rule or `--exclude='tests/**'` for whole trees.
   - Config: a `.semgrepignore` for generated/vendored code.
3. **Drop rules that do not fit your stack** rather than suppressing every instance. Keep the
   ruleset small enough that a clean run means something.

Record a one-line reason for every suppression so the next person does not re-litigate it.

## Custom rules — Semgrep's real power

Generic rules miss project-specific footguns (a required auth decorator, a banned function,
a tenant filter). Write a rule once and it enforces the pattern forever. Minimal rule:

```yaml
# .semgrep/no-raw-sql.yml
rules:
  - id: no-raw-string-sql
    languages: [python]
    severity: ERROR
    message: Build queries with parameters, not string interpolation (SQLi risk).
    patterns:
      - pattern: $CURSOR.execute(f"...")
      - pattern-not: $CURSOR.execute("...", ...)
```

Semgrep patterns match structure, not text: `...` is a wildcard, `$X` a metavariable.
Develop rules fast with `semgrep --config .semgrep/no-raw-sql.yml --test` against a
`*.py`/`*.yml` fixture pair. For the pattern operators (`pattern-either`, `pattern-inside`,
`metavariable-pattern`, taint mode with `pattern-sources`/`pattern-sinks`) and worked
examples, read [references/custom-rules.md](references/custom-rules.md) when a generic rule
is too broad or too narrow.

## CI gate — block new findings, not the backlog

A SAST gate that fails on 300 pre-existing findings gets disabled on day one. Gate on the
diff:

```bash
# Fail only on findings introduced by this PR
semgrep ci --baseline-commit "$(git merge-base origin/main HEAD)"
```

`semgrep ci` understands baselines and SARIF upload. Set severity so only `ERROR`-level new
findings block; `WARNING` can report without failing. Hand off workflow mechanics to
github-actions-workflows and secret handling to secrets-in-ci.

## Verification

- Re-run after fixes: the finding is gone and no new ones appeared.
- For each custom rule, prove it with a `--test` fixture: it fires on the bad pattern and
  stays silent on the good one. A rule with no test will rot.
- The CI gate fails on a PR that introduces an `ERROR` and passes on a clean diff.

## Output contract

```markdown
## Semgrep SAST — <repo> (<date>)
Rulesets: <packs + custom>. Mode: <registry | offline>.

### Findings (confirmed)
| Rule | Severity | Location | Issue | Fix |
|------|----------|----------|-------|-----|
| sqli-interpolation | ERROR | db/user.py:88 | f-string SQL | parameterize |

### Suppressed (with reason)
- <rule@path> — false positive: input is a constant enum

### Custom rules added: <ids>. CI gate: baseline on main, fail on new ERROR.
```

## Hard rules

- Tune before you ship a report; an untriaged dump is noise, not analysis.
- Suppress precisely with a reason; never disable a rule class to silence one false positive.
- Every custom rule needs a passing `--test` fixture before it gates CI.
- Semgrep finds source bugs, not vulnerable dependencies — hand off to dependency-scanning.
