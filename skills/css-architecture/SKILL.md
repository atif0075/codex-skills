---
name: css-architecture
description: Structures application CSS so it scales without specificity wars - cascade layers (@layer) for ordering, design tokens as custom properties, one naming or scoping strategy (BEM, CSS Modules, @scope, utility-first), low and flat specificity, component boundaries, and a measured path off !important. Ships a standard-library specificity report script. Use when starting a stylesheet structure, reviewing CSS that keeps needing !important, untangling third-party or legacy CSS overrides, choosing between BEM, CSS Modules and utilities, or setting lint rules for a design system.
license: MIT
---

# CSS architecture

Done well means: the order of styles is decided by explicit cascade layers, not by file
import order or selector weight; component selectors are a single class (specificity
0,1,0 to 0,2,0); values come from tokens; there is one scoping strategy per codebase;
and `!important` appears only in utilities or reset layers where it is intentional.

## Measure before changing

1. Read `AGENTS.md`, the styling stack (`package.json`: Sass, PostCSS, Tailwind, CSS
   Modules, CSS-in-JS) and the stylelint config if one exists.
2. Find the entry stylesheets and their import order (`main.css`, `_index.scss`,
   `globals.css`, framework layout files).
3. Run the bundled report on the CSS sources (standard library only):

```bash
python3 scripts/css_specificity.py --top 20 src/styles
python3 scripts/css_specificity.py --json src > /tmp/css-before.json   # baseline for later
```

   It prints selector count, a specificity histogram, ID selectors, `!important` count,
   deeply chained selectors, and the highest-specificity selectors with file and line.
   Gate CI with `--max 0,3,0 --max-important 10`; it exits 1 when a limit is exceeded.
   Run it on compiled CSS for Sass projects if the source uses heavy mixins.

## Layer order

```css
/* styles/index.css: the only place that decides order */
@layer reset, tokens, base, vendor, components, utilities, overrides;

@import url("./reset.css") layer(reset);
@import url("./tokens.css") layer(tokens);
@import url("./base.css") layer(base);
@import url("some-datepicker/dist/styles.css") layer(vendor);
@import url("./components/index.css") layer(components);
@import url("./utilities.css") layer(utilities);
```

| Layer | Contains | Specificity budget |
|---|---|---|
| `reset` | normalize, box-sizing | element selectors |
| `tokens` | `:root` custom properties, theme switches | `:root`, `[data-theme]` |
| `base` | element defaults: body, headings, links, forms | elements, `:where()` |
| `vendor` | third-party CSS you cannot edit | whatever it ships, now contained |
| `components` | one block per component | single class, max 0,2,0 |
| `utilities` | single-purpose helpers (`.visually-hidden`, `.stack`) | single class, may use `!important` |
| `overrides` | temporary hotfixes with a ticket link | empty most of the time |

Rules:

- Later layers win regardless of specificity. An ID in `vendor` loses to a single class in
  `components`. That is how you stop fighting third-party CSS.
- Unlayered styles beat all layered styles. Anything not imported into a layer becomes an
  accidental top layer; wrap legacy files in a layer when you adopt layers.
- `!important` reverses layer order (important declarations in earlier layers win). Keep
  `!important` in `reset` for things like `[hidden] { display: none !important; }` and in
  `utilities`, nowhere else.
- Tailwind v4 already uses layers named `theme`, `base`, `components`, `utilities`; put
  your own layers in the same order statement rather than inventing parallel names.

## Tokens

```css
@layer tokens {
  :root {
    --color-surface: oklch(0.99 0 0);
    --color-text: oklch(0.21 0.02 260);
    --color-accent: oklch(0.6 0.17 255);
    --space-1: 0.25rem; --space-2: 0.5rem; --space-4: 1rem; --space-8: 2rem;
    --radius-2: 0.5rem;
    --font-body: system-ui, sans-serif;
  }
  [data-theme="dark"] {
    --color-surface: oklch(0.2 0.01 260);
    --color-text: oklch(0.95 0 0);
  }
}

@layer components {
  .card {
    --card-padding: var(--space-4);            /* component-level token: the public knob */
    padding: var(--card-padding);
    background: var(--color-surface);
    border-radius: var(--radius-2);
  }
  .card--compact { --card-padding: var(--space-2); }
}
```

- Primitive tokens (`--blue-600`) feed semantic tokens (`--color-accent`); components use
  semantic ones only, so theming changes one place.
- Expose component variants by setting component custom properties, not by overriding
  properties from outside.
- Register animatable or typed tokens with `@property` when you need transitions on them.

## Scoping strategy: pick one

| Codebase | Default | Notes |
|---|---|---|
| React/Vue/Svelte app with a bundler | CSS Modules or framework-scoped styles | Hashed class names, no global leaks |
| Team already using utilities | Tailwind (see `$tailwind-v4`) plus a small component layer | Keep custom CSS in layers |
| Server-rendered templates, multiple teams | BEM (`.block__element--modifier`) | Pure convention; lint it |
| Component-local styles without build tooling | `@scope (.card) to (.card__slot) { ... }` | Check Baseline support for your browser targets |
| Design system shipped to other apps | Web components or prefixed BEM (`.ds-button`) plus layers | Consumers put it in their `vendor` layer |

Mixing two strategies for the same kind of thing (some components BEM, some CSS Modules)
is the failure mode. If you must migrate, migrate per component and record it.

## Selector rules

- One class per component element. No IDs for styling. No element selectors below the
  `base` layer, except inside `@scope` or `:where()`.
- Do not nest more than one level (`.card { &:hover {} & .card__title {} }` is fine;
  four levels deep reproduces the specificity problem). Prefer flat BEM classes over
  descendant chains.
- State via attributes that also serve accessibility: `[aria-expanded="true"]`,
  `[aria-current="page"]`, `[data-state="open"]`, not `.is-open` toggled by JS.
- Zero-specificity wrappers for defaults that must be easy to override:
  `:where(.prose) a { color: var(--color-accent); }`.
- Never style by DOM position across component boundaries (`.sidebar .card .title`).
  The parent sets a custom property or a modifier class on the child instead.

## Paying down `!important` and specificity debt

```
- [ ] Baseline report saved (css_specificity.py --json)
- [ ] Declare the layer order; wrap all existing CSS in a "legacy" layer placed before components
- [ ] Move vendor CSS into the vendor layer; delete overrides that existed only to beat it
- [ ] Per component: rewrite to single-class selectors in the components layer, remove its !importants
- [ ] Visual check after each component (screenshots or the visual regression suite)
- [ ] Re-run the report; tighten the CI gate (--max, --max-important) to the new numbers
```

Wrapping legacy CSS in an early layer instantly makes every new layered rule win,
which lets you rewrite incrementally without touching old selectors.

## Linting

Stylelint is the usual enforcement point: `selector-max-id: 0`,
`selector-max-specificity: "0,3,0"`, `declaration-no-important: true` (with overrides for
the utilities file), `selector-class-pattern` for the chosen naming convention, and
`max-nesting-depth: 1`. Adding stylelint needs a package install (network).

## Gotchas

- `@import` with `layer()` must come before other rules in the file; a misplaced import is
  silently ignored by browsers.
- CSS-in-JS libraries inject styles at runtime, usually unlayered, so they beat layered
  CSS. Either configure them to emit into a layer or keep them in a single strategy.
- Sass `@extend` across files creates long selector lists with surprising specificity;
  prefer mixins or plain classes.
- Removing a "dead" selector based on grep misses classes built dynamically
  (`` `btn--${variant}` ``). Search for the prefix too.

## Verification

- `python3 scripts/css_specificity.py --max 0,3,0 <css-dir>` exits 0, and the
  `!important` count went down compared with the baseline JSON.
- Visual regression screenshots of key pages unchanged (or changes are intended).
- DevTools Styles pane on a component: winning rule comes from the expected layer,
  with no crossed-out overrides fighting it.

## Output

```markdown
## CSS architecture: <scope>
- Layer order: <statement>
- Strategy: <CSS Modules | BEM | utilities + components>
- Before -> after: selectors <n>, IDs <n>, !important <n>, max specificity <a,b,c>
- Components migrated: <list>; remaining legacy layer size: <n selectors>
- CI gate: css_specificity.py --max <a,b,c> --max-important <n>
```
