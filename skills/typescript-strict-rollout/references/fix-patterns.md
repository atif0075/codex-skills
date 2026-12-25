# Fix patterns by TypeScript error code

Read in Phase 4 before fixing a code for the first time. Each entry: what the compiler is
telling you, the correct fixes in order of preference, and the tempting fixes that only hide
the problem. Error message texts vary slightly between TypeScript versions; codes are stable.

## Null and undefined (strictNullChecks)

### TS2531 / TS2532 / TS18047 / TS18048 / TS18049: object is possibly null/undefined

Preferred fixes:

1. Make the producer definite. If `getUser()` can only return `undefined` on a path that throws
   anyway, change its signature. Most errors in callers disappear.
2. Narrow at the boundary with an explicit check and a real outcome:
   ```ts
   const user = users.get(id);
   if (!user) throw new NotFoundError(`user ${id}`);   // or return a 404, or a default UI state
   user.name;
   ```
3. Optional chaining where absence is a legitimate, handled state: `order.discount?.code ?? 'none'`.
4. An assertion function when the invariant is real and checked once:
   ```ts
   function assertDefined<T>(v: T, msg: string): asserts v is NonNullable<T> {
     if (v === undefined || v === null) throw new Error(msg);
   }
   ```

Avoid: `user!.name` (no check, crashes the same way at runtime), `as User`, and changing the
variable's declared type to non-nullable without changing where it comes from.

Watch: `if (x)` also rejects `0`, `''`, `false`, `NaN`. When only null/undefined matter, write
`if (x != null)` or `x !== undefined`, and `??` instead of `||`.

### TS2322 / TS2345: type 'X | undefined' is not assignable to 'X'

Usually the same root cause as above at a call site. Fix the value's source or narrow before
the call. If the callee legitimately accepts absence, widen the parameter (`x?: X`) and handle
it inside the callee once.

### TS2564: property has no initializer and is not definitely assigned in the constructor

```ts
class Cache {
  private store: Map<string, Entry>;                 // TS2564
  constructor() { this.init(); }                     // assigned indirectly
}
```

Fixes: initialize at declaration (`private store = new Map<string, Entry>()`); assign in the
constructor directly; for framework-injected fields (Angular `@Input`, ORM entities, DI) use the
definite-assignment assertion `store!: Map<...>` only where the framework guarantees assignment,
and say so in a comment. Do not add `| undefined` to a field that is always set.

### TS2722 / TS2721: cannot invoke an object which is possibly undefined

Optional callbacks: `props.onChange?.(value)`. If the callback is required, make the prop required.

## Implicit any (noImplicitAny)

### TS7006: parameter implicitly has an 'any' type

Annotate with the narrowest real type. For callbacks, type the function they are passed to
instead, so the parameter is contextually typed:

```ts
// before: items.forEach(function (item) { ... })  where items: any[]
const items: LineItem[] = await fetchItems();       // fix the source; item is now LineItem
```

For truly unknown input (JSON, `postMessage`, third-party callbacks): `unknown` plus validation
(zod, valibot, or a hand-written type guard), not `any`.

### TS7031: binding element implicitly has an 'any' type

Destructured parameters: type the whole object: `function Row({ id, label }: RowProps)`.

### TS7053: element implicitly has an 'any' type because expression can't be used to index

```ts
const labels = { draft: 'Draft', sent: 'Sent' };
labels[status];        // status: string -> TS7053
```

Fixes: type the key (`status: keyof typeof labels`); validate the key with a guard
(`if (status in labels)` narrows only for literal-keyed objects with `as const`); or declare the
object as `Record<Status, string>` with a `Status` union. Avoid `(labels as any)[status]`.

### TS7016: could not find a declaration file for module 'x'

Install `@types/x` if it exists (`npm view @types/x version`); otherwise add a minimal
declaration in `types/x.d.ts` with only the functions you use, typed honestly. A blanket
`declare module 'x';` makes everything from it `any`; acceptable as a temporary step only if
counted as an escape hatch.

### TS7005 / TS7034: variable implicitly has type 'any[]' / 'any'

`let rows = [];` then pushes: declare `let rows: Row[] = [];`.

## Functions (strictFunctionTypes, strictBindCallApply, noImplicitThis)

### TS2345 / TS2322 on function parameters (bivariance removed)

A handler typed for a narrower parameter passed where a wider one is expected:

```ts
type Handler = (e: Event) => void;
const onKey = (e: KeyboardEvent) => { ... };
addHandler(onKey);     // error under strictFunctionTypes
```

Fix by making the API generic over the event type, or narrow inside the handler
(`if (e instanceof KeyboardEvent)`). Method-style declarations (`handle(e: Event): void` in an
interface) remain bivariant by design; do not convert them just to silence errors.

### TS2683: 'this' implicitly has type 'any'

Convert to an arrow function, or declare `this`: `function (this: HTMLElement, ev: Event)`.

### bind/call/apply argument errors

The compiler now checks arguments; the error is usually a real bug (wrong argument order or count).

## Catch clauses (useUnknownInCatchVariables)

### TS18046: 'err' is of type 'unknown'

```ts
try { ... } catch (err) {
  const message = err instanceof Error ? err.message : String(err);
  logger.error({ err }, message);
}
```

A shared helper (`toError(err: unknown): Error`) keeps this consistent. Do not write
`catch (err: any)`.

## Index access (noUncheckedIndexedAccess)

Every `arr[i]` and `record[key]` read becomes `T | undefined`.

| Code shape | Fix |
|---|---|
| `for (let i = 0; i < arr.length; i++) use(arr[i])` | `for (const item of arr) use(item)` or `arr.forEach` |
| `const first = arr[0]` | `const [first] = arr; if (!first) ...` or `arr.at(0)` with handling |
| `map[key].push(x)` on a grouping object | `(map[key] ??= []).push(x)` |
| `record[key]` lookup table with known keys | type the key as a union; known-key access on a `Record<Union, T>` stays `T` |
| `str.split(',')[1]` | destructure with a default: `const [, second = ''] = str.split(',')` |
| `match[1]` from a RegExp | check `match?.[1]` and handle the miss |
| tuple types `[A, B]` | already safe; indices within the tuple length are not widened |

Avoid `arr[i]!` in loops: iteration removes the need.

## Generics and inference

### TS2322 with generic constraints, TS2589 (instantiation excessively deep)

Strict mode exposes generic functions that returned `any` implicitly. Add explicit return types to
exported functions; it localizes errors and speeds up checking. For TS2589, simplify recursive
conditional types or add an explicit type argument at the call site.

## Escape hatches: when they are acceptable

Allowed, with a comment explaining why, and counted in the report:

- `!` on values a framework guarantees (DI, lifecycle-initialized fields, `document.getElementById`
  on an element the same module created).
- `as T` after a runtime validation the compiler cannot see (prefer a type guard instead).
- `@ts-expect-error` with a description, for known compiler limitations or upstream type bugs,
  linked to the issue. Prefer it to `@ts-ignore`: it fails when the error disappears, so it cannot rot.

Not acceptable: any of the above used to make a count go down without a reason.
