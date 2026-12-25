---
name: typography-systems
description: Designs typography systems for web and app UI - modular and fluid type scales generated with clamp(), font pairing by role, line height and measure rules, composite type tokens, OpenType features such as tabular numerals, text-wrap balance and pretty, and zoom and reflow checks, with a bundled scale generator script. Use when setting up or fixing a type scale, choosing or pairing fonts, making headings responsive, when text feels cramped, too wide or inconsistent, or when converting ad hoc font sizes into tokens.
license: MIT
---

# Typography systems

A type system is right when every text style on screen comes from a short named set
(usually 6–9 sizes), body text is comfortable at every width (16 px or more, 45–75
characters per line, line height near 1.5), hierarchy is clear from size and weight
alone, and the layout survives 200% zoom and 320 px reflow.

## Before changing anything

- Read `AGENTS.md`; find current type sources: `@theme --text-*`, Tailwind config
  `fontSize`, token files, global CSS, `next/font` or `@font-face` declarations.
- Inventory sizes actually rendered (DevTools or Playwright `page.evaluate` over
  `getComputedStyle(el).fontSize`). Fifteen distinct sizes usually collapse to seven.
- Identify contexts: dense app UI, marketing pages, long-form reading, data tables.
  They may share families but often need different scale ratios.

## Workflow

```
- [ ] 1. Choose families by role
- [ ] 2. Choose base size and ratio per context
- [ ] 3. Generate the scale (fixed or fluid)
- [ ] 4. Define composite text styles (size + leading + weight + tracking)
- [ ] 5. Set measure, wrapping and OpenType features
- [ ] 6. Load fonts without layout shift
- [ ] 7. Replace ad hoc sizes; verify zoom, reflow and readability
```

### 1. Families by role

| Role | Requirement |
|---|---|
| Text | Large x-height, open apertures, several weights, good at 14–18 px |
| Display | Personality at 32 px and up; can be fragile small |
| Mono | Code, IDs, tabular data; distinct `0/O` and `1/l/I` |
| UI | Often the text face; needs tabular figures and a medium weight |

Pairing rules: contrast roles (serif display + sans text, or grotesk + mono), match
x-heights roughly so mixed lines look even (`font-size-adjust: ex-height from-font`
helps), and cap at two families plus mono. One variable family with a wide weight and
optical-size range is a complete system on its own. For aesthetic-led pairings see
`frontend-design`.

### 2. Base size and ratio

| Context | Base | Ratio |
|---|---|---|
| Dense app UI, admin, data tools | 14–16 px | 1.125–1.2 |
| Product app, settings, forms | 16 px | 1.2 |
| Marketing pages | 16–18 px | 1.25 small screens to 1.333 large |
| Editorial / long-form | 18–21 px | 1.25–1.414 for display only |

Small ratios keep app screens calm; large ratios belong on pages with few headings.

### 3. Generate the scale

App UI: fixed rem steps are fine and easier to align with components. Marketing and
editorial: fluid steps that grow with the viewport, capped at both ends. Generate them:

```bash
python3 scripts/fluid_type.py --min-vw 360 --max-vw 1280 --min-base 16 --max-base 18 \
  --min-ratio 1.2 --max-ratio 1.25 --steps=-2:5
```

It prints `--step-N: clamp(min, rem + vw, max)` custom properties and a table of pixel
sizes at both bounds. The preferred value always mixes `rem` with `vw`, so user font
settings and zoom still scale text; pure `vw` type does not zoom and fails WCAG 1.4.4.
It warns when a step grows more than 2.5x between bounds (zoom risk) or drops below
12 px. Add `--strict` in CI to fail on warnings.

### 4. Composite text styles

Name styles by role, not by size, and bundle every property:

```css
:root {
  --font-text: "Source Sans 3", ui-sans-serif, system-ui, sans-serif;
  --font-display: "Fraunces", ui-serif, Georgia, serif;
  --font-mono: "JetBrains Mono", ui-monospace, "SF Mono", Menlo, monospace;
}
.text-body    { font: 400 var(--step-0)/1.55 var(--font-text); }
.text-small   { font: 400 var(--step--1)/1.45 var(--font-text); }
.text-label   { font: 600 var(--step--1)/1.2 var(--font-text); letter-spacing: .01em; }
.text-eyebrow { font: 600 var(--step--1)/1.2 var(--font-text); letter-spacing: .08em; text-transform: uppercase; }
.text-h3      { font: 600 var(--step-2)/1.25 var(--font-text); }
.text-h2      { font: 600 var(--step-3)/1.15 var(--font-display); letter-spacing: -.01em; }
.text-h1      { font: 650 var(--step-5)/1.02 var(--font-display); letter-spacing: -.025em; }
```

Line height falls as size rises: body 1.45–1.65, subheads 1.2–1.3, display 0.95–1.1. A
formula that does this automatically: `line-height: calc(1em + 0.5rem)`.

Tailwind v4 equivalent in `@theme`:

```css
@theme {
  --text-body: var(--step-0);
  --text-body--line-height: 1.55;
  --text-h1: var(--step-5);
  --text-h1--line-height: 1.02;
  --text-h1--letter-spacing: -0.025em;
}
```

### 5. Measure, wrapping and features

```css
.prose { max-width: 65ch; hyphens: auto; text-wrap: pretty; }
h1, h2, h3 { text-wrap: balance; }
td, .stat, .price { font-variant-numeric: tabular-nums; }
.caps { font-variant-caps: all-small-caps; letter-spacing: .04em; }
```

- Measure 45–75 characters; 65ch is a good default. Wide screens get wider margins or
  a second column, not wider lines.
- `text-wrap: balance` evens out short headings (browsers limit it to a few lines);
  `pretty` avoids single-word last lines in paragraphs. Both degrade gracefully.
- `hyphens: auto` needs a correct `lang` attribute on `<html>`.
- Prefer `font-variant-*` over `font-feature-settings`; the latter resets every feature
  it does not list.
- Right-align numeric table columns and use tabular figures so digits line up.

### 6. Loading

- Load only the weights and axes used. A variable font with `wght` 400–700 often beats
  four static files.
- `font-display: swap` plus a metric-matched fallback (`size-adjust`,
  `ascent-override`) keeps CLS near zero; frameworks like `next/font` generate this.
- Preload only the one or two files used above the fold. Details: `web-font-loading`.
- Installing a font package (`@fontsource-variable/...`) or fetching Google Fonts needs
  network; in an offline sandbox, wire the declaration and note it for the user.

## Gotchas

- Setting `html { font-size: 62.5% }` to make `1rem = 10px` breaks user font preferences
  for any component that forgets to reset; keep the root at 100%.
- Fluid type with a huge ratio at desktop makes h1 wrap to five lines on tablets. Check
  the middle widths (768–1024), not just the extremes.
- All-caps text without extra tracking looks cramped; small caps need a font that has
  them or the browser synthesizes ugly ones.
- Light weights (300 and below) on low-contrast gray fail readability even when the
  ratio passes. Body text weight 400 or more.
- `letter-spacing` in px does not scale with size; use `em`.
- Font fallback stacks with very different x-heights cause visible reflow on swap.

## Verification

- Inventory again: distinct rendered font sizes equal the defined steps.
- Screenshot at 360, 768 and 1440 px; headings do not exceed three lines, body lines
  stay within 45–75 characters (count a typical line).
- Browser zoom to 200%: no clipped or overlapping text (WCAG 1.4.4); at 320 px width no
  horizontal scroll (1.4.10).
- Apply the WCAG 1.4.12 text-spacing override (line height 1.5, paragraph spacing 2em,
  letter spacing 0.12em, word spacing 0.16em) and confirm nothing clips.
- Lighthouse or the Performance panel shows no CLS from font swap.

## Output contract

```markdown
**Families:** text <family>, display <family>, mono <family> (weights loaded: ...)
**Scale:** base 16->18 px, ratio 1.2->1.25, steps -2..5, fluid 360-1280 px (generated by fluid_type.py)
**Styles:** body, small, label, eyebrow, h3, h2, h1 (file: ...)
**Replaced:** <n> ad hoc sizes in <n> files; distinct sizes <before> -> <after>
**Checks:** 200% zoom ok, 320 px reflow ok, text-spacing ok, CLS from fonts <0.01
```
