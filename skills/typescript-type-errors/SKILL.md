---
name: typescript-type-errors
description: Diagnoses and fixes hard TypeScript compiler errors without any, @ts-ignore or double casts - reads elaboration chains bottom-up, reduces errors to minimal repros, and resolves assignability, overload, excessively deep instantiation, module resolution and declaration emit errors such as TS2322, TS2345, TS2769, TS2589, TS2307, TS7016 and TS2742. Use when tsc or the editor shows an error the user cannot decode, a library upgrade breaks types, or someone proposes as any to make it compile.
license: MIT
---

# TypeScript type errors

Done well means: the root cause is named in one sentence, the fix changes the type or the
code that was actually wrong, and no `any`, `as unknown as`, `@ts-ignore` or non-null
assertion was added to get a green build.

## Workflow

```
- [ ] 1. Get the exact error: code, file, line, full message (not the IDE's truncated hover)
- [ ] 2. Read the elaboration chain bottom-up; the last line is usually the real mismatch
- [ ] 3. Inspect the actual types involved (hover, a probe type, or tsc --declaration)
- [ ] 4. Decide who is wrong: the value, the annotation, the library types, or the config
- [ ] 5. Reduce to a minimal repro if the cause is still unclear after 10 minutes
- [ ] 6. Fix at the source; re-run tsc; confirm no new suppressions
```

```bash
npx tsc --noEmit --pretty false 2>&1 | head -50          # plain, greppable output
npx tsc --noEmit --pretty false | grep -o 'error TS[0-9]*' | sort | uniq -c | sort -rn   # error histogram
npx tsc --noEmit --noErrorTruncation                     # full types in messages
```

Read `AGENTS.md` for the real typecheck command; monorepos often use `tsc -b`, `vue-tsc` or
per-package scripts, and running plain `tsc` at the root can check the wrong config.

## Reading the message

TypeScript reports the outermost failing assignment first, then elaborates:

```
error TS2345: Argument of type '{ id: string; tags: string[]; }' is not assignable to parameter of type 'Post'.
  Types of property 'tags' are incompatible.
    Type 'string[]' is not assignable to type 'readonly Tag[]'.
      Type 'string' is not assignable to type 'Tag'.
```

The last line is the fact to act on: a plain `string` is being used where a `Tag` union
literal is expected. Fix the producer (`as const`, a typed constant, or validation that
returns `Tag`), not the outer call.

## Inspecting types

```ts
type Probe = ReturnType<typeof buildQuery>;   // hover Probe in the editor
const _check: Expected = actualValue;         // forces a precise assignability error
declare const x: Parameters<typeof fn>[1];    // see what an argument really expects
```

- `// ^?` twoslash queries work in the TS playground and some editors to print a type inline.
- For library types, open the `.d.ts` that `tsc --traceResolution` shows was actually loaded,
  not the one you assume. Two copies of the same package produce "Type X is not assignable
  to type X" errors.

## Decision table: whose fault is it

| Evidence | Root cause | Fix |
|---|---|---|
| Value's inferred type is wider than intended (`string` vs literal) | Widening | `as const`, `satisfies`, explicit annotation on the declaration |
| Annotation is narrower than the data really is | Wrong declared type | Widen the type honestly and handle the new cases |
| Value is genuinely invalid (missing field, wrong shape) | Real bug | Fix the code; this is the compiler working |
| Error appeared after upgrading a package | Library types changed | Read the changelog; adapt call sites; pin only as a stopgap |
| Error mentions two identical-looking types | Duplicate package copies or declaration merging | `npm ls <pkg>` / `pnpm why <pkg>`; dedupe |
| Module or declaration not found | Config or packaging | `moduleResolution`, `types`, `paths`, package `exports` (see catalog) |
| Error only in one tool (IDE vs CLI, tsc vs vue-tsc) | Different tsconfig or TS version | Check which config and version each tool uses |

## Common hard errors, short form

| Code | Meaning | Usual real fix |
|---|---|---|
| TS2322 / TS2345 | Not assignable | Read chain bottom-up; fix widening or the wrong annotation |
| TS2769 | No overload matches | Read the error for the *last* overload; often the closest; check argument order and callback shapes |
| TS2339 | Property does not exist | Narrow the union first (`in`, discriminant, type guard) |
| TS18048 / TS2532 | Possibly undefined | Narrow or default; see `$typescript-strict-mode` |
| TS2589 | Instantiation excessively deep | Simplify recursive types; add explicit type arguments to break inference loops |
| TS2307 / TS7016 | Module or its types not found | Install `@types/x`, fix `exports`/`types`, or add a minimal `declare module` |
| TS2742 | Inferred type cannot be named without a reference | Add an explicit return type annotation using exported types |
| TS2835 | Relative import needs extension (node16/nodenext) | Add `.js` to the import specifier |

The full catalog with examples, including declaration emit, module format and JSX errors,
is in [references/error-codes.md](references/error-codes.md). Read it when the code you see
is not in the table above or the short fix did not work.

## Narrowing instead of casting

```ts
type Result = { ok: true; data: User } | { ok: false; error: string };

function handle(r: Result) {
  if (!r.ok) return showError(r.error);   // discriminant narrows
  render(r.data);
}

function isUser(v: unknown): v is User {
  return typeof v === "object" && v !== null && "id" in v && typeof (v as { id: unknown }).id === "string";
}
```

Since TS 5.5, simple filter predicates infer automatically:
`items.filter(x => x !== undefined)` yields `T[]`, not `(T | undefined)[]`.

## When a cast is legitimate

- After runtime validation the compiler cannot follow (schema `parse` already returns the
  typed value, so prefer that).
- At a boundary with incorrect third-party types, with a comment linking the upstream issue.
- Building an object incrementally inside a function (`{} as Partial<T>` then completed).

Even then: single `as T` with a comment, never `as unknown as T` across unrelated types,
never `any`. Prefer `@ts-expect-error <reason>` over `@ts-ignore` when a suppression is
unavoidable, so it fails once the underlying error is fixed.

## Minimal repro

When the cause is still unclear, copy the failing expression into a scratch file and delete
everything not needed to reproduce the error: imports become local `declare` statements,
large interfaces shrink to the two relevant properties. Usually the cause becomes obvious
by step 5. If it does not, the repro is ready for an upstream issue or a TS playground link.

```ts
// scratch/repro.ts
declare function useQuery<T>(opts: { queryFn: () => Promise<T>; select?: (d: T) => unknown }): T;
const r = useQuery({ queryFn: async () => [1, 2], select: d => d.length });
```

Run `npx tsc --noEmit --strict scratch/repro.ts`. Delete the scratch file afterwards.

## Performance-related errors and slow checks

```bash
npx tsc --noEmit --extendedDiagnostics | grep -E 'Instantiations|Check time|Memory'
npx tsc --noEmit --generateTrace trace/   # then: npx @typescript/analyze-trace trace (needs network once)
```

Hot spots are usually one recursive utility type or a giant union. Fix the type, then compare
instantiation counts before and after.

## Gotchas

- Fixing the first error in a file often removes ten cascading ones. Re-run tsc after each
  real fix instead of working through the whole list blindly.
- `// @ts-expect-error` on a line with multiple errors hides all of them.
- IDE shows an error tsc does not: the editor uses a different TS version
  ("Select TypeScript Version" in VS Code) or a different tsconfig for that file. Since
  TypeScript 7, tools built on the compiler API (`vue-tsc`, type-aware typescript-eslint rules)
  may run a 6.x compiler next to the native 7.x `tsc`, so their errors can differ.
- Errors in `node_modules/**/*.d.ts` with `skipLibCheck: false` are often mismatched
  `@types/*` versions; align them before editing anything.
- `declare module "x"` with no body types everything as `any`; it hides errors rather than
  fixing them. Write the few signatures you actually use.

## Verification

- `tsc --noEmit` with the project's real command exits 0.
- `git diff` adds no `any`, `as unknown as`, `@ts-ignore`, or `!` assertions; any single `as`
  has a comment.
- Explain the root cause in one sentence in the PR or reply, for example: "`status` widened to
  `string` because the config object was not `as const`".
