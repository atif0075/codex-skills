---
name: node-esm-migration
description: Migrates Node.js packages and apps from CommonJS to ES modules - "type" module, file extensions, package.json exports maps with import/require/types conditions, __dirname and JSON import replacements, require(esm) on Node 20.19+ and 22.12+, TypeScript nodenext settings, Jest versus Vitest, and dual-package hazards - with a bundled exports-map checker. Use when a user hits ERR_REQUIRE_ESM or ERR_MODULE_NOT_FOUND, wants to go ESM-only, needs a dual CJS/ESM build, or an ESM-only dependency breaks a CommonJS project.
license: MIT
---

# Node ESM migration

Done well means: every file's module format is unambiguous (by `"type"` or extension), the
`exports` map is the only public surface and resolves correctly for both `import` and
`require` consumers you promise to support, and tests, tooling and the published tarball
all run in the new format.

## Before changing anything

1. Read `AGENTS.md`, `package.json` (`type`, `main`, `exports`, `engines`, `files`, scripts),
   tsconfig (`module`, `moduleResolution`), and test runner config.
2. Decide the supported Node range from `engines` and CI. Node 18 and 20 are end-of-life;
   Node 20.19+ and 22.12+ can `require()` ES modules without flags, which changes the advice
   below.
3. Inventory CJS-only constructs:

```bash
rg -n "require\(|module\.exports|exports\.\w+\s*=|__dirname|__filename|require\.resolve|require\.cache" src
```

4. For a library, record what consumers use today (`npm view <pkg> dependents` is not
   reliable; ask the user whether CJS consumers on older Node must keep working).

## Pick the target

| Situation | Target |
|---|---|
| Application or CLI you run yourself | ESM-only: `"type": "module"` |
| Library, consumers on Node 20.19+/22.12+ and modern bundlers | ESM-only; CJS consumers can `require()` it unless it uses top-level await |
| Library that must support older CJS consumers | Dual build (ESM + CJS) from one source, built by tsup/tsdown/rollup |
| Large app, cannot convert at once | Keep `"type": "commonjs"`, convert leaf files to `.mjs` or use `await import()` for ESM-only deps |

Prefer ESM-only. A dual package doubles the test matrix and invites the dual-package hazard
(two copies of module state, `instanceof` failing across them).

## Conversion workflow

```
- [ ] 1. Add "type": "module" (or rename files to .mjs) on a branch
- [ ] 2. Convert require/module.exports to import/export, file by file
- [ ] 3. Add explicit file extensions to every relative import
- [ ] 4. Replace __dirname, require.resolve, JSON requires
- [ ] 5. Write the exports map; run scripts/check_exports.mjs
- [ ] 6. Update TypeScript, test runner, linters, scripts in package.json
- [ ] 7. Test the packed tarball from an ESM and (if promised) a CJS consumer
```

### Syntax mapping

| CommonJS | ESM |
|---|---|
| `const x = require("x")` | `import x from "x"` (default) or `import { a } from "x"` |
| `const { a } = require("./a")` | `import { a } from "./a.js"` (extension required) |
| `require("./dir")` | `import "./dir/index.js"` (no directory index resolution) |
| `module.exports = fn` | `export default fn` |
| `exports.a = 1` | `export const a = 1` |
| `__dirname`, `__filename` | `import.meta.dirname`, `import.meta.filename` (Node 20.11+) |
| `require.resolve("x")` | `import.meta.resolve("x")` (returns a URL string) |
| `require("./data.json")` | `import data from "./data.json" with { type: "json" }` or `JSON.parse(await readFile(...))` |
| Conditional/lazy `require` | `await import("x")` |
| `require.main === module` | `import.meta.url === pathToFileURL(process.argv[1]).href` |
| Need `require` inside ESM | `const require = createRequire(import.meta.url)` from `node:module` |

Importing a CommonJS package from ESM: the default import is `module.exports`; named imports
work only when Node's static analysis detects them. If `import { a } from "cjs-pkg"` fails,
use `import pkg from "cjs-pkg"; const { a } = pkg;`.

## The exports map

```json
{
  "name": "acme-lib",
  "type": "module",
  "exports": {
    ".": {
      "types": "./dist/index.d.ts",
      "default": "./dist/index.js"
    },
    "./testing": {
      "types": "./dist/testing.d.ts",
      "default": "./dist/testing.js"
    },
    "./package.json": "./package.json"
  },
  "files": ["dist"],
  "engines": { "node": ">=20.19" }
}
```

Dual build variant: nest `import` and `require` objects, each with its own `types`
(`.d.ts` and `.d.cts`) and `default` (`.js` and `.cjs`).

Rules:
- Adding `exports` is a breaking change: deep imports (`acme-lib/dist/x.js`) stop working.
  List every subpath consumers need, and release it as a major version.
- Inside each condition object, `types` first, `default` last; Node and TypeScript take the
  first match.
- Export targets start with `./` and must exist in the published files.

Check it:

```bash
node scripts/check_exports.mjs .            # static checks: files exist, condition order, format mismatches
node scripts/check_exports.mjs . --load     # also import()/require() each target in this Node version
```

The script exits 1 on errors (missing files, `types` not first, `default` not last) and warns
about a `require` target that is ESM, an `import` target that is CJS, and one `.d.ts` shared by
both branches. `--load` executes the package code, so run it only on the user's own package.
For consumer-side type resolution, also run `npx @arethetypeswrong/cli --pack .` and
`npx publint` (both need network the first time).

## TypeScript settings

```jsonc
{
  "compilerOptions": {
    "module": "nodenext",              // Node apps and libraries; "bundler" only for bundled apps
    "moduleResolution": "nodenext",
    "verbatimModuleSyntax": true,      // import type stays type-only; no format surprises
    "target": "es2023",
    "outDir": "dist"
  }
}
```

- Source imports use `.js` extensions (`import { x } from "./util.js"` in `util.ts`). From
  TS 5.7, `rewriteRelativeImportExtensions` allows writing `.ts` and rewrites on emit.
- Under `nodenext`, TypeScript decides each file's format exactly as Node does (from
  `"type"` and extensions); errors like TS1479 mean a CJS file imports ESM.

## Tooling fallout

| Tool | Change |
|---|---|
| Jest | ESM needs `node --experimental-vm-modules` and `jest.unstable_mockModule`; migrating tests to Vitest is usually cheaper |
| Vitest, Node test runner | Work with ESM natively |
| ts-node | Replace with `tsx` or Node's built-in type stripping (Node 22.18+/23.6+ for erasable TS syntax) |
| ESLint config | `eslint.config.js` is ESM under `"type": "module"`; CJS configs must be `.cjs` |
| Config files (`*.config.js`) of other tools | Become ESM; tools that `require()` them may need `.cjs` names |
| `npm` scripts with `node -r` | Use `node --import` for ESM loaders and preload modules |
| Mocking `require.cache` | Not available; use the test runner's module mocking |

## Gotchas

- Missing `"type"` in package.json: recent Node detects ESM syntax and runs the file as ESM
  anyway, with a performance warning and different behavior from your bundler. Always set
  `"type"` explicitly.
- `require()` of an ES module that uses top-level `await` throws `ERR_REQUIRE_ASYNC_MODULE`.
  Libraries meant to be required must avoid top-level await in their import graph.
- ESM imports are hoisted and evaluated before the module body. Code that set `process.env`
  before a `require` now runs after the import; move setup into a separate module imported first.
- Circular imports surface as `ReferenceError: Cannot access 'x' before initialization`
  rather than CJS's partially filled `{}`.
- `import()` of a path needs a URL on Windows: `import(pathToFileURL(p).href)`.
- In a dual package, keep state (caches, singletons, class identity) out of modules or isolate
  it in a single CJS core that both entries wrap.

## Verification

- `node scripts/check_exports.mjs . --load` exits 0 after a build.
- `npm pack`, then install the tarball into a scratch ESM project and import every public
  subpath; repeat with `require()` from a `.cjs` file if CJS consumers are promised.
- Full test suite, lint, and the build all pass in the new format; a CLI's bin still runs via
  `npx`.
- Publishing the new major is outward-facing: confirm with the user before `npm publish`, and
  include the breaking-change notes (exports map, minimum Node version) in the changelog.
