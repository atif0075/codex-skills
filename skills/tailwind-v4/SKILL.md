---
name: tailwind-v4
description: Sets up and migrates Tailwind CSS v4 with CSS-first configuration - @import "tailwindcss", @theme variables and namespaces, @source for content detection, @utility and @custom-variant, @plugin and @config for legacy setups, the Vite and PostCSS plugins, and the v3 to v4 upgrade including renamed shadow, rounded, blur and ring scales. Use when installing Tailwind v4, moving tailwind.config.js into CSS, running @tailwindcss/upgrade, adding design tokens or dark mode, or fixing missing classes and changed borders, rings and shadows after an upgrade.
license: MIT
---

# Tailwind CSS v4

Done well means: configuration lives in the main CSS file as `@theme` variables, there is
no `tailwind.config.js` unless a plugin truly needs it, every class used in the source is
generated (no silent misses from content detection), and the upgraded UI matches the v3
UI pixel for pixel where nobody asked for a change.

## Inspect first

1. Read `AGENTS.md`, `package.json` (`tailwindcss` version, build tool), and find the
   entry CSS (`rg -l "@tailwind|@import \"tailwindcss\"" --glob '*.css'`).
2. Read `tailwind.config.*` if present: custom theme, plugins, `content`, `safelist`,
   `darkMode`, `prefix`, `important`.
3. Check browser support requirements. v4 targets Safari 16.4+, Chrome 111+, Firefox
   128+ (it relies on `@property`, `color-mix()` and cascade layers). If the product must
   support older browsers, stay on v3.4 and say so.
4. Check for Sass/Less/Stylus: v4 is not designed to run alongside preprocessors. Plan to
   move those styles to plain CSS (nesting is supported natively).

## Install

| Build tool | Package | Wiring |
|---|---|---|
| Vite (incl. SvelteKit, Nuxt via Vite, Astro, React Router) | `@tailwindcss/vite` | `plugins: [tailwindcss()]` in the Vite config |
| Next.js, other PostCSS pipelines | `@tailwindcss/postcss` | `postcss.config.mjs`: `{ plugins: { "@tailwindcss/postcss": {} } }` |
| No bundler | `@tailwindcss/cli` | `npx @tailwindcss/cli -i src/app.css -o dist/app.css --watch` |

Remove `autoprefixer` and `postcss-import` from the PostCSS config; v4 handles both.
Installing packages needs network; ask for approval in a sandbox without it.

## CSS-first configuration

```css
/* src/app.css */
@import "tailwindcss";

@plugin "@tailwindcss/typography";
@source "../node_modules/@acme/ui/dist";          /* scan a package that ships classes */
@source not "../src/legacy";                       /* skip a folder */

@custom-variant dark (&:where(.dark, .dark *));    /* class-based dark mode */

@theme {
  --font-sans: "Inter Variable", ui-sans-serif, system-ui, sans-serif;
  --color-brand-50: oklch(0.97 0.02 250);
  --color-brand-500: oklch(0.62 0.17 250);
  --color-brand-900: oklch(0.32 0.09 250);
  --breakpoint-3xl: 120rem;
  --radius-card: 0.875rem;
  --shadow-card: 0 1px 2px rgb(0 0 0 / 0.06), 0 4px 12px rgb(0 0 0 / 0.06);
  --animate-fade-in: fade-in 150ms ease-out;
  @keyframes fade-in { from { opacity: 0 } to { opacity: 1 } }
}

@utility content-auto {
  content-visibility: auto;
}
```

Each `@theme` variable creates utilities from its namespace and is also a real CSS
variable on `:root`:

| Namespace | Generates |
|---|---|
| `--color-*` | `bg-*`, `text-*`, `border-*`, `fill-*`, ... |
| `--font-*`, `--text-*`, `--font-weight-*`, `--leading-*`, `--tracking-*` | typography |
| `--spacing` (single base value) | every spacing utility as a multiple: `p-13`, `w-17` |
| `--breakpoint-*` | responsive variants (`3xl:`) |
| `--container-*` | `max-w-*` and `@container` sizes |
| `--radius-*`, `--shadow-*`, `--inset-shadow-*`, `--drop-shadow-*`, `--blur-*` | effects |
| `--ease-*`, `--animate-*` | motion |

- Replace a whole default scale: `--color-*: initial;` then define your own.
- `@theme inline { --font-sans: var(--font-inter); }` when the value references another
  variable (for example a `next/font` variable), so utilities resolve at use site.
- Use theme values in custom CSS as `var(--color-brand-500)`, not `theme()`.
- Read tokens in JS with `getComputedStyle(document.documentElement).getPropertyValue("--color-brand-500")`;
  `resolveConfig` no longer exists.

## Custom utilities and variants

```css
@utility tab-* {
  tab-size: --value(integer);
}

@custom-variant hocus (&:hover, &:focus-visible);

.prose-callout {
  @apply rounded-card p-4;
  @variant dark { background: var(--color-brand-900); }
}
```

- `@utility` replaces `@layer utilities { .x {} }`; utilities defined this way work with
  every variant (`hover:tab-4`, `md:content-auto`).
- In Vue/Svelte `<style>` blocks or CSS modules, `@apply` needs the theme:
  `@reference "../app.css";` at the top (it imports definitions without emitting CSS).
- Classes must appear as complete strings in source. `bg-${color}-500` is never generated;
  map to full class names or use `@source inline("bg-red-500 bg-green-500")` (v4.1+),
  which replaces `safelist`.

## Upgrading from v3

```
- [ ] Clean git branch; screenshot key pages (or run visual tests) as the baseline
- [ ] python3 scripts/scan_v3_classes.py --inventory src   # size the work
- [ ] npx @tailwindcss/upgrade                              # Node 20+, needs network
- [ ] Review the diff: config moved into CSS, classes renamed, deps updated
- [ ] python3 scripts/scan_v3_classes.py src                # leftovers; must exit 0
- [ ] Fix border/ring/divide colors and other behaviour changes (table below)
- [ ] Build, compare screenshots, fix regressions
```

`scripts/scan_v3_classes.py` (standard library only) reports v4-invalid leftovers in its
default mode (opacity utilities, `flex-shrink`, `@tailwind` directives, `bg-[--var]`) and
exits 1 if any exist. `--inventory` also lists renamed scale classes; use it only before
the upgrade, since afterwards names like `shadow-sm` are valid with new values. Add
`--json` for machine-readable output.

The upgrade tool renames classes in templates it can find. It cannot see classes built
in strings outside class attributes or in a CMS. Search for those by hand.

| v3 | v4 |
|---|---|
| `shadow-sm` / `shadow` | `shadow-xs` / `shadow-sm` (same for `drop-shadow`, `blur`, `backdrop-blur`, `rounded`) |
| `ring` (3px, blue) | `ring-3`; bare `ring` is 1px `currentColor` |
| `outline-none` | `outline-hidden` (v4 `outline-none` sets `outline-style: none`) |
| `border`, `divide-*` default gray-200 | default `currentColor`; add explicit colors |
| `bg-opacity-50` | `bg-black/50` |
| `flex-shrink-0`, `flex-grow` | `shrink-0`, `grow` |
| `!font-bold` | `font-bold!` (leading `!` still parses, deprecated) |
| `bg-[--brand]` | `bg-(--brand)` |
| `@tailwind base; ...` | `@import "tailwindcss";` |
| `@layer utilities { .x {} }` | `@utility x {}` |
| `darkMode: "class"` | `@custom-variant dark (...)` |
| `safelist` | `@source inline(...)` |
| `prefix: "tw-"` | `@import "tailwindcss" prefix(tw);` and classes `tw:flex` |

Behaviour changes with no class rename: `hover:` applies only on devices that support
hover (`@media (hover: hover)`); `space-x/y-*` uses a different selector (margin on
`:not(:last-child)`), which can change layouts with hidden children; stacked variants
apply left to right; buttons default to `cursor: default`; placeholder text uses the
current color at 50% opacity. Prefer `gap-*` over `space-*` when touching layouts.

Keep a JS config only when a plugin requires it: `@config "../tailwind.config.js";`.
`corePlugins` and some config options are not supported there.

## Gotchas

- Content detection ignores `.gitignore`d paths and binary files. Classes in a gitignored
  generated folder or an npm package need `@source`.
- Multiple CSS entry points each need `@import "tailwindcss"` or `@reference`; a file
  that only `@apply`s without either fails with "Cannot apply unknown utility class".
- `@theme` must be top level, not nested in selectors or media queries. Use plain CSS
  variables under `.dark` / `[data-theme]` for runtime theming, and point `@theme inline`
  tokens at them.
- OKLCH colors render differently from the v3 hex palette in a few shades; compare
  brand colors visually and pin hex values in `@theme` if design requires exact matches.

## Verification

- Production build succeeds with no "unknown utility" errors.
- `python3 scripts/scan_v3_classes.py <src>` exits 0 after migration.
- Visual comparison of key pages (Playwright screenshots or the repo's visual tests);
  borders, rings, shadows and radii are the usual diffs.
- `rg -n "tailwind.config|autoprefixer" .` shows only intentional remnants.

## Output

Report: install method, theme tokens added or changed, custom utilities and variants,
any remaining JS config and why, scan results, and visual differences accepted.
