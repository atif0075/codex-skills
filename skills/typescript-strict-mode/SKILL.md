---
name: typescript-strict-mode
description: Turns on TypeScript strict mode in an existing codebase without a big-bang rewrite - flag-by-flag rollout, a strict tsconfig ratchet over migrated files, error budgets in CI, and correct fixes for strictNullChecks, noImplicitAny, strictPropertyInitialization and noUncheckedIndexedAccess instead of any or non-null assertions. Use when a user asks to enable strict, upgrade to TypeScript 6 or 7 where strict became the default, reduce @ts-ignore usage, or fix a wave of "possibly undefined" errors.
license: MIT
---

# TypeScript strict mode

Done well means: `strict: true` is on in the main tsconfig, CI fails on new errors, each
fix encodes a real invariant (a narrowing, a default, a guard), and the number of `any`,
`!` and `@ts-expect-error` did not go up to get there.

## Before changing anything

1. Read `AGENTS.md` for the typecheck command (`tsc --noEmit`, `pnpm typecheck`, `vue-tsc`,
   project references with `tsc -b`).
2. Inspect every tsconfig (`tsconfig*.json`, `extends` chains, per-package configs in a
   monorepo) and the TypeScript version in the lockfile.
3. TypeScript 6.0 made `strict` the default when it is not set, and 7.0 (the Go-based native
   compiler) keeps that default. A repo upgrading with no `strict` key suddenly gets strict
   errors; set `"strict": false` explicitly as a stopgap and follow the rollout below.
4. Measure per flag, so you know where the cost is:

```bash
for f in noImplicitAny strictNullChecks strictFunctionTypes strictBindCallApply \
         strictPropertyInitialization noImplicitThis useUnknownInCatchVariables; do
  n=$(npx tsc --noEmit --pretty false --$f 2>/dev/null | grep -c 'error TS')
  echo "$f $n"
done
```

## What `strict` turns on

| Flag | Typical error volume | Fix pattern |
|---|---|---|
| `noImplicitAny` | High in JS-ported code | Annotate parameters; type JSON with interfaces or a schema |
| `strictNullChecks` | Highest, most valuable | Narrow, default, or change the type to be honest |
| `strictFunctionTypes` | Low | Callback parameter types were too wide; fix the declared type |
| `strictBindCallApply` | Low | Real argument mismatches |
| `strictPropertyInitialization` | Medium in class-heavy code | Initialize in constructor, make optional, or `declare` for framework-injected fields |
| `noImplicitThis` | Low | Arrow functions or a `this:` parameter |
| `useUnknownInCatchVariables` | Medium | Narrow `err` with `instanceof Error` |
| `alwaysStrict` | None | Emits `"use strict"` |
| `strictBuiltinIteratorReturn` (5.6+) | Low | Iterator results typed with `undefined` return |

Recommended extras after `strict` is clean, in this order: `noImplicitOverride`,
`noFallthroughCasesInSwitch`, `noUncheckedIndexedAccess` (high volume, high value),
`exactOptionalPropertyTypes` (only for libraries that care about `undefined` vs missing).

## Rollout strategy

| Codebase | Strategy |
|---|---|
| < 200 errors total | Turn `strict: true` on and fix everything in one PR series |
| Errors concentrated in one or two flags | Enable flags one at a time in the main config, cheapest first; `strictNullChecks` last |
| Thousands of errors spread everywhere | Strict ratchet config over migrated files (below), or file-level opt-out with `typescript-strict-plugin` (`// @ts-strict-ignore` headers that only shrink) |

Strict ratchet with two configs:

```jsonc
// tsconfig.strict.json — CI runs this too
{
  "extends": "./tsconfig.json",
  "compilerOptions": { "strict": true, "noEmit": true },
  "include": [
    "src/lib/**/*",
    "src/features/billing/**/*"
  ]
}
```

```json
{ "scripts": { "typecheck": "tsc --noEmit && tsc -p tsconfig.strict.json" } }
```

Caveat: files in `include` pull in their imports, so errors in non-migrated dependencies
appear too. Migrate leaves first (utils, types, API clients), then work upward. Each PR adds
paths to `include`; none removes them. When `include` covers `src`, flip the main config and
delete the extra one.

Error-budget alternative: commit the current error count and fail CI if it rises.

```bash
count=$(npx tsc --noEmit --pretty false -p tsconfig.strict-all.json | grep -c 'error TS')
test "$count" -le "$(cat .strict-budget)" || { echo "strict errors rose to $count"; exit 1; }
```

## Fixing errors properly

### Possibly undefined / null (TS18048, TS2532, TS18047)

```ts
// Bad: hides the bug
const user = users.find(u => u.id === id)!;

// Good: decide what absence means
const user = users.find(u => u.id === id);
if (!user) throw new NotFoundError(`user ${id}`);

// Good: a real default
const pageSize = options.pageSize ?? 50;

// Good: the type was lying; make it honest at the source
interface Order { shippedAt: Date | null }   // and handle null where it is read
```

Use `!` only where an invariant the compiler cannot see is guaranteed nearby (for example
right after a `Map.has` check on the same key), and prefer restructuring even then:
`const v = map.get(k); if (v !== undefined) ...`.

### Implicit any (TS7006, TS7031)

Annotate function parameters; let return types and locals infer. For external JSON, do not
write `any`: declare an interface and validate at the boundary (Zod, Valibot, or a type guard).

### Class properties (TS2564)

```ts
class Service {
  private client: HttpClient;              // initialize in constructor
  private cache?: Map<string, Item>;       // genuinely optional
  declare readonly config: Config;         // set by a framework/decorator, no emit
  constructor(client: HttpClient) { this.client = client; }
}
```

Definite assignment `name!: string` is acceptable only for fields assigned by frameworks
(Angular `@Input`, ORM entities) and is better replaced with the framework's own pattern.

### Catch variables (TS18046)

```ts
try { await save(); }
catch (err) {
  const message = err instanceof Error ? err.message : String(err);
  logger.error({ err }, message);
  throw err;
}
```

### noUncheckedIndexedAccess

`arr[i]` and `record[key]` become `T | undefined`. Prefer `for...of`, `.at()` with a check,
destructuring with defaults, or `Map` for dynamic keys. Do not blanket-add `!`.

## Suppressions policy

- `@ts-expect-error` with a reason, never `@ts-ignore`: it fails when the error disappears.
- Enforce with typescript-eslint: `@typescript-eslint/ban-ts-comment` (require descriptions),
  `no-explicit-any`, `no-non-null-assertion` as warn during migration, error after.
- Count suppressions before and after; report both numbers.

```bash
rg -c '@ts-expect-error|@ts-ignore|: any\b|as any\b|!\.' src | awk -F: '{s+=$2} END {print s}'
```

## Gotchas

- `skipLibCheck: true` hides errors in `.d.ts` files, including your own generated ones.
  Keep it on for speed but run one CI job without it if you publish types.
- Turning on `strictNullChecks` changes inferred types (`find` returns `T | undefined`), which
  can surface errors in files nobody touched. Expect fan-out.
- Frameworks with their own checker (`vue-tsc`, `svelte-check`, Angular `strictTemplates`)
  need the same flags enabled there, or templates stay unchecked. On TypeScript 7 these tools
  may still run a 6.x compiler side by side; keep both on the same tsconfig.
- Project references (`tsc -b`): every referenced project needs the flag; the root config
  does not propagate compiler options to them.
- Do not change runtime behavior while fixing types. A new `throw` or default is a behavior
  change; call it out in the PR and add a test.

## Verification

- `tsc --noEmit` (and the strict ratchet config) exits 0 in CI.
- Suppression and `any` counts are reported before and after; they did not rise.
- Tests pass; any fix that added a guard or default has a test for the absent case.

## PR summary template

```markdown
**Scope:** strictNullChecks for src/features/billing (+38 files in tsconfig.strict.json)
**Errors fixed:** 214 (narrowing 120, honest types 61, defaults 25, guards with tests 8)
**Suppressions:** @ts-expect-error 3 -> 3, non-null assertions 41 -> 12, any 17 -> 9
**Behavior changes:** NotFoundError now thrown in getInvoice when customer missing (test added)
```
