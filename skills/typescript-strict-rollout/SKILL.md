---
name: typescript-strict-rollout
description: Turns on TypeScript strict mode and noUncheckedIndexedAccess in a large existing codebase without a big-bang PR - sizes each flag, adds a strict tsconfig checked in CI against a committed baseline of known errors so only new errors fail, locks directories that reach zero, burns errors down with a catalog of fix patterns per TS error code, tracks escape hatches (any, non-null assertions, ts-ignore) so fixes are real, charts the burn-down, and flips the main tsconfig at the end. Use when someone says "enable strict mode", "turn on strictNullChecks", "we have thousands of type errors with strict", "add noUncheckedIndexedAccess", or wants stricter TypeScript without blocking the team.
license: MIT
---

# TypeScript Strict Rollout

Done well means: the project's main `tsconfig.json` has `"strict": true` and
`"noUncheckedIndexedAccess": true` (plus any other flags the user chose), `tsc --noEmit`
passes with them, and the path there was a series of small PRs each of which lowered a
committed baseline and never let it rise. The report shows the burn-down from the first
snapshot to zero, errors fixed by TS code and directory, and escape-hatch counts (`any`,
`as` casts to `any`/`unknown`, `!` assertions, `@ts-ignore`/`@ts-expect-error`) before and
after, proving errors were fixed rather than silenced.

## Before you start

| Input | How |
|---|---|
| TypeScript version | `npx tsc -v`; newer majors change defaults, so set every flag explicitly |
| tsconfig layout: single, `extends` chain, project references, monorepo packages | read `tsconfig*.json` |
| What type-checks in CI today | CI config; many builds use Babel/SWC/esbuild, which do not type-check |
| Current strict-family flags | `npx tsc --showConfig -p tsconfig.json` |
| ESLint with typescript-eslint? | `package.json`, eslint config |
| Generated code and vendored files | ask; exclude them, they are not yours to fix |
| Team appetite: dedicated burn-down time, or fix-as-you-touch | ask; sets the pace and batch size |

Hard stops, confirm explicitly before:

- Making the strict check a required CI status.
- Resetting the baseline upward (`snapshot` over an existing baseline) for any reason other
  than adding a new flag.
- Flipping the main `tsconfig.json` (Phase 6): it changes what every developer's editor shows.
- Changing runtime behaviour to satisfy the compiler (new guards, defaults or early returns in
  business logic): these are behaviour changes and need tests, not just types.

## Phase 1: Size each flag

`strict` is a family. Measure each member separately so you can order the work. Command-line
flags override the tsconfig when used with `-p`:

```bash
for flag in noImplicitAny strictNullChecks strictFunctionTypes strictBindCallApply \
            strictPropertyInitialization noImplicitThis useUnknownInCatchVariables \
            noUncheckedIndexedAccess; do
  n=$(npx tsc -p tsconfig.json --noEmit --pretty false --$flag 2>&1 | grep -c "error TS")
  echo "$flag $n"
done
```

`strictPropertyInitialization` only reports with `strictNullChecks` on; measure it as
`--strictNullChecks --strictPropertyInitialization` and subtract. Record the table.

Decision: one stage or several?

| Situation | Plan |
|---|---|
| Total strict errors manageable for the team's capacity this quarter | One stage: `strict` + `noUncheckedIndexedAccess` together |
| `strictNullChecks` dominates (usual) and the total is large | Stage 1: `strict`; stage 2: `noUncheckedIndexedAccess` with its own baseline |
| `noImplicitAny` is huge (code migrated from JS) | Stage 1: `noImplicitAny`; stage 2: rest of `strict`; stage 3: `noUncheckedIndexedAccess` |
| Monorepo with independent packages | Stage per package, smallest and most-depended-on first |

Exit gate: flag sizing table recorded; staging plan agreed with the user.

## Phase 2: Strict config and baseline

Create a config used only for the ratchet (editors and builds keep using `tsconfig.json`):

```json
// tsconfig.strict.json
{
  "extends": "./tsconfig.json",
  "compilerOptions": {
    "strict": true,
    "noUncheckedIndexedAccess": true,
    "noEmit": true
  }
}
```

For a staged plan, list the stage's flags instead of `strict`. Then snapshot:

```bash
python3 scripts/tsc_ratchet.py snapshot --baseline strict-baseline.json \
  --tsc "npx tsc -p tsconfig.strict.json --noEmit --pretty false" --reason "stage 1: strict"
python3 scripts/tsc_ratchet.py report --baseline strict-baseline.json --history strict-burndown.csv --svg strict-burndown.svg
```

The baseline counts errors per (file, TS code), not per line, so unrelated edits do not churn
it. Commit `tsconfig.strict.json`, `strict-baseline.json` and `strict-burndown.csv`.

Monorepos and project references: give each package its own `tsconfig.strict.json` extending
the package config, and its own baseline, then run the script per package:

```bash
for pkg in packages/*/; do
  python3 scripts/tsc_ratchet.py snapshot --cwd "$pkg" --baseline "${pkg}strict-baseline.json" \
    --tsc "npx tsc -p tsconfig.strict.json --noEmit --pretty false" --reason "stage 1: strict"
done
```

`--cwd` runs the compiler inside the package (file paths in the baseline are relative to it);
the `--baseline` path is relative to where you run the script. Per-package baselines let a finished package flip its main config early (best
editor feedback) while others continue.

Measure the escape hatches now; they are the "before" column for proving fixes are real:

```bash
git grep -cE ":\s*any\b|\bas any\b|<any>" -- '*.ts' '*.tsx' | awk -F: '{s+=$2} END {print "any:", s}'
git grep -cE "@ts-ignore|@ts-expect-error|@ts-nocheck" -- '*.ts' '*.tsx' | awk -F: '{s+=$2} END {print "ts-comments:", s}'
npx eslint . --rule '{"@typescript-eslint/no-non-null-assertion": "error"}' -f json 2>/dev/null \
  | node -e "let d='';process.stdin.on('data',c=>d+=c).on('end',()=>{const r=JSON.parse(d);console.log('non-null assertions:', r.reduce((n,f)=>n+f.messages.filter(m=>m.ruleId==='@typescript-eslint/no-non-null-assertion').length,0))})"
```

The ESLint one-liner needs typescript-eslint configured; otherwise use
`git grep -cE "[A-Za-z0-9_)\]]!(\.|\[|\))"` as an approximation and say so in the report.

Exit gate: baseline committed, report and chart produced, escape-hatch counts recorded.

## Phase 3: CI gate

Copy `scripts/tsc_ratchet.py` into the repo (for example `tools/tsc_ratchet.py`) and add a job:

```yaml
  strict-ratchet:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: { node-version: 22, cache: npm }
      - run: npm ci
      - run: python3 tools/tsc_ratchet.py check --baseline strict-baseline.json
```

What fails: a file gains errors of a TS code; a file not in the baseline has errors; any error
in a locked directory. What passes: anything else, including fixes.

Guard against cheating fixes with lint (wire with `$eslint-setup` if needed), at `warn` for
existing code and `error` for changed lines if the team uses a changed-files lint step:

- `@typescript-eslint/no-explicit-any`
- `@typescript-eslint/no-non-null-assertion`
- `@typescript-eslint/ban-ts-comment` with `'ts-expect-error': 'allow-with-description'`

Add `strict-baseline.json` to `CODEOWNERS` so baseline edits get a reviewer. Run report-only
for a few days, then ask the user before making it required.

Editor feedback: developers' editors use `tsconfig.json`, so they do not see strict errors
until CI. Options to offer the user:

| Option | Trade-off |
|---|---|
| Run `npx tsc -p tsconfig.strict.json` locally / in a pre-commit hook on changed packages | Simple; slower feedback |
| `typescript-strict-plugin` (editor plugin + `tsc-strict` CLI; files opt out with a comment) | In-editor strict errors per file; another tool to maintain and remove at the end |
| Flip main config early per package in a monorepo once a package is clean | Best feedback where it is done |

Exit gate: the deliberate regression test passes: a branch that adds `function f(x) {}` in a
locked or clean file fails the job (record the run link).

## Phase 4: Burn down

Order the work so each fix removes the most downstream errors:

1. Shared types and utilities first (`types/`, `lib/`, `utils/`, API clients). Fixing a return
   type often clears errors in every caller.
2. Then leaf directories by error count ascending, so directories reach zero and get locked.
3. Within a directory, by TS code: one pattern per PR is easiest to review.

```bash
python3 scripts/tsc_ratchet.py report --baseline strict-baseline.json --history strict-burndown.csv --top 20
```

Read `references/fix-patterns.md` before fixing a code you have not fixed before. It maps the
common codes (TS2531/2532/18047/18048 possibly null/undefined, TS7006/7031 implicit any,
TS2345/2322 assignability, TS2564 property initialization, TS18046 unknown in catch, TS7053
index signatures, TS2722 possibly-undefined call) to correct fixes and the wrong ones to avoid.

Pace and batch size:

| Team mode | Batch | Cadence |
|---|---|---|
| Dedicated burn-down (one or two engineers) | One directory or one TS code, roughly 50 to 200 errors per PR | Several PRs a week |
| Fix-as-you-touch | Errors in files the feature PR already changes | Every feature PR runs `ratchet` |
| Mixed (usual) | Shared types by a dedicated owner; leaves fixed as touched | Weekly `report` in the team channel |

Per PR:

- [ ] Fix errors in the chosen scope; no new `any`, `!`, or `@ts-ignore` unless each has a comment saying why it is safe.
- [ ] Behaviour changes (new guards that return early, default values) have tests.
- [ ] `python3 tools/tsc_ratchet.py ratchet --baseline strict-baseline.json --lock-depth 2` run and the lowered baseline committed in the same PR.
- [ ] Tests green.

File renames and moves: a file with baseline errors that is renamed shows as "new file with
errors" and fails the check. Either fix its errors first, or re-snapshot in that PR with
`--reason "rename X to Y"` and a reviewer confirming the total did not rise.

Track weekly: `report` appends a row to `strict-burndown.csv`; keep the SVG in the PR
description or wiki so the team sees progress.

Exit gate per stage: baseline total is zero.

## Phase 5: Next stage

If staged, add the next stage's flags to `tsconfig.strict.json`, then `snapshot` with
`--reason "stage 2: noUncheckedIndexedAccess"`. This is the only legitimate upward reset; record
it in the report with the new starting total. Repeat Phase 4.

`noUncheckedIndexedAccess` specifics: array and record index reads become `T | undefined`.
Prefer iteration (`for...of`, `.map`), `.at()` with handling, destructuring with defaults, or a
`Map` with explicit `get` handling over sprinkling `!`. See the fix-patterns reference.

## Phase 6: Flip the main config

When the last stage reaches zero:

1. Move the flags into `tsconfig.json` (and every config in the `extends` chain that should have them).
2. `npx tsc -p tsconfig.json --noEmit` must pass; so must the build and tests.
3. Make sure CI runs a real type-check (`tsc --noEmit`), not only a transpiler build.
4. Delete `tsconfig.strict.json` and the ratchet job, or keep them for future flags
   (`exactOptionalPropertyTypes`, `noImplicitOverride`, `noPropertyAccessFromIndexSignature`) if the
   user wants to continue.
5. Remove `typescript-strict-plugin` and its opt-out comments if it was used.

## Phase 7: Proof

Fill `templates/report.md`:

- Flag sizing table (Phase 1).
- Baseline totals at each snapshot (with reasons) and the final zero.
- Burn-down chart (`strict-burndown.svg`) and the CSV rows.
- Errors fixed by TS code and by directory (from the first and last `report`).
- Escape-hatch counts before and after, with the method used for each.
- CI evidence: the deliberate regression run link, the job file:line, required-check status.
- PR list with errors removed per PR.

Numbers come from the script and commands above on the stated commits; nothing estimated.

## Pitfalls

- **Big-bang PR.** Thousands of changed lines, unreviewable, conflicts with everyone. The baseline
  exists so this never happens.
- **Silencing instead of fixing.** `!`, `as any`, `as unknown as T` and `@ts-ignore` make the
  count drop and hide the bug. The escape-hatch counts in the report are there to catch this.
- **Widening types to make errors vanish** (`string | undefined` everywhere, optional props that
  are not optional). Fix at the source: make the producer return a definite type.
- **Truthiness guards that change behaviour.** `if (count)` skips `0`; `value || default` replaces
  `''`. Use `!== undefined` / `??` when only null/undefined should be handled.
- **Fixing leaves before shared types.** You fix the same issue in fifty callers, then fix the
  type and half those fixes become redundant casts.
- **Baseline edited by hand.** Only `snapshot` (with a reason) and `ratchet` write it.
- **Transpile-only builds.** If CI only runs SWC/esbuild/Babel, the final flip proves nothing.
  Add `tsc --noEmit` to CI.
- **Generated code in scope.** Exclude generated clients and vendored code in `tsconfig.strict.json`
  (`exclude`) or regenerate them with a strict-compatible generator option.
