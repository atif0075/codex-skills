# TypeScript error catalog

Read the section matching the error code. Each entry: what the compiler is saying, the
usual root causes, and fixes that keep the code type-safe. Codes are stable across
TypeScript 5.x to 7.x; exact wording can differ slightly in the 7.x native compiler.

## Assignability

### TS2322 Type 'A' is not assignable to type 'B'
- Literal widening: `let mode = "dark"` is `string`. Use `const`, `as const`, or annotate the
  declaration with the union type.
- Object literal freshness: extra properties are only an error on fresh literals (TS2353).
  Assigning through a variable hides them; that is not a fix.
- Readonly arrays: `readonly T[]` is not assignable to `T[]`. Change the parameter to accept
  `readonly T[]` if it does not mutate.
- Function variance: callback parameter types must accept at least what the caller passes.

### TS2345 Argument of type 'A' is not assignable to parameter of type 'B'
Same as TS2322 at a call site. Check whether a generic inferred from another argument
(use `NoInfer` on the parameter that should not drive inference).

### TS2353 Object literal may only specify known properties
Typo or stale field name in a literal. If the property is legitimately extra, the target
type is missing it; add it there.

### TS2741 Property 'x' is missing in type 'A' but required in type 'B'
Either supply it, or the target type should mark it optional. Check whether the value came
from a `Partial<>` or a spread that dropped it.

### TS2367 This comparison appears to be unintentional because the types have no overlap
Usually a real bug (comparing enum to string, or a narrowed variable to a value it cannot
hold anymore). Re-read the control flow above the comparison.

### TS2416 Property 'x' in type 'Sub' is not assignable to the same property in base type
Override signature is incompatible. Accept the base parameter types (or wider) and return
the base return type (or narrower). Add `override` with `noImplicitOverride`.

## Overloads and calls

### TS2769 No overload matches this call
The message lists the failure for each overload; the last listed is not always the most
relevant. Find the overload you intended and read its elaboration. Common causes: a callback
parameter typed too narrowly, an options object with one wrong field, React event handler
types (`ChangeEvent<HTMLInputElement>` vs `HTMLSelectElement`).

### TS2554 Expected N arguments, but got M
Signature changed after an upgrade, or `this`-binding confusion with methods passed as
callbacks. For optional trailing parameters, check `exactOptionalPropertyTypes`.

### TS2349 This expression is not callable
Union of function types with incompatible parameters, or a namespace import used as a
function (`import * as x` where the module exports a default function; use a default
import with `esModuleInterop`).

## Narrowing and unknown

### TS2339 Property 'x' does not exist on type 'A | B'
Narrow before access: discriminant check, `"x" in value`, `instanceof`, or a type guard.

### TS18046 'x' is of type 'unknown'
Catch variables under `useUnknownInCatchVariables`, or `JSON.parse` results passed through
`unknown`. Narrow with `instanceof`, a schema parse, or a type guard.

### TS18047 / TS18048 / TS2531 / TS2532 possibly null or undefined
Narrow, provide a default with `??`, or make the type honest at its source.

### TS7053 Element implicitly has an 'any' type because expression of type 'string' can't be used to index
The key is `string` but the object has known keys. Type the key as `keyof typeof obj`, use
a `Record<string, V>` or `Map` for dynamic keys, or check with `key in obj` plus a guard.

## Implicit any

### TS7006 / TS7031 Parameter implicitly has an 'any' type
Annotate the parameter. For callbacks, contextual typing usually works if the outer function
is typed; the error means it is not.

### TS7005 / TS7034 Variable implicitly has type 'any'
`let x;` assigned in branches. Declare the type: `let x: Foo | undefined;`.

## Generics and complexity

### TS2589 Type instantiation is excessively deep and possibly infinite
A recursive conditional or mapped type that does not terminate quickly enough, often
triggered by inference over a large schema (ORMs, validators, router trees). Fixes: pass
explicit type arguments at the call site to skip inference, break the type into named
intermediate aliases, make recursion tail-recursive, or cap depth with a counter tuple.

### TS2590 Expression produces a union type that is too complex to represent
Template literal or distributive conditional multiplying unions (limit ~100,000 members).
Constrain inputs, or stop distribution with `[T] extends [U]`.

### TS2344 Type 'X' does not satisfy the constraint 'Y'
The type argument does not meet `extends`. Either the constraint is too strict or the
argument is wrong; check the generic's declaration.

### TS2775 Assertions require every name in the call target to be declared with an explicit type annotation
Assertion functions (`asserts x is T`) must be called through an explicitly typed reference.
Annotate the variable holding the function: `const assertUser: (v: unknown) => asserts v is User = ...`.

## Modules and resolution

### TS2307 Cannot find module 'x' or its corresponding type declarations
Check, in order: the package is installed; `moduleResolution` matches the runtime
(`bundler` for Vite/webpack apps, `nodenext` for Node); the package's `exports` map has a
`types` condition for the entry you import; `paths` aliases match the bundler aliases.
Debug with `npx tsc --traceResolution | grep -A5 "'x'"`.

### TS7016 Could not find a declaration file for module 'x'
The package ships no types. Install `@types/x` if it exists; otherwise add
`src/types/x.d.ts` with `declare module "x" { export function used(a: string): number; }`
declaring only what you call.

### TS2835 Relative import paths need explicit file extensions
Under `module: node16`/`nodenext` in ESM files, write `./util.js` (even for `.ts` sources).
With TS 5.7+, `rewriteRelativeImportExtensions` allows `.ts` specifiers when emitting.

### TS1479 The current file is a CommonJS module whose imports will produce 'require' calls; however, the referenced file is an ECMAScript module
A CJS file imports an ESM-only package. Convert the file to ESM, use dynamic `import()`,
or on Node 20.19+/22.12+ with `module: nodenext` rely on `require(esm)` support where TS allows it.

### TS1259 Module can only be default-imported using the 'esModuleInterop' flag
Enable `esModuleInterop` (and `allowSyntheticDefaultImports`), or use `import x = require("x")`
in CJS-targeted code.

### TS1286 / TS1484 import type / verbatimModuleSyntax errors
With `verbatimModuleSyntax`, type-only imports must be written `import type { X }`, and
ESM syntax is not allowed in files that compile to CommonJS.

## Declaration emit

### TS2742 The inferred type of 'x' cannot be named without a reference to 'y'
Emitting `.d.ts` needs a type that lives in a non-exported or deep-path module. Add an
explicit return type using types exported from the package's public entry, or export the
internal type.

### TS4023 / TS4058 / TS4060 Exported variable or return type has or is using private name
Same family: export the type that the public signature mentions.

### TS90xx errors under isolatedDeclarations
With `isolatedDeclarations`, exported functions and values need explicit types so other
tools can emit `.d.ts` without type inference. Annotate return types and exported constants.

## Classes

### TS2564 Property has no initializer and is not definitely assigned in the constructor
Initialize it, make it optional, or use `declare` for fields set by frameworks.

### TS2611 / TS2610 property vs accessor mismatch
Base class defines a property and subclass an accessor (or vice versa), common after
`useDefineForClassFields` changes. Use the same member kind as the base.

## JSX and React

### TS2786 'X' cannot be used as a JSX component
Duplicate `@types/react` versions in the tree, or the component returns a type not
assignable to `ReactNode`. Dedupe `@types/react`.

### TS2322 on JSX props with `IntrinsicAttributes`
The component's props type does not include what you passed. Check generic components
need explicit props generics or a `<T,>` arrow form.
