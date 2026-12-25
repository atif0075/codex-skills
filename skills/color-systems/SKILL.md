---
name: color-systems
description: Builds UI color systems in OKLCH - tinted neutral ramps, brand and status ramps with even perceptual steps, sRGB gamut mapping, semantic roles for text, surfaces, borders, actions and status, state colors via color-mix or relative color syntax, and WCAG contrast pairs checked with a bundled script. Use when creating or fixing a palette, converting hex or HSL colors to OKLCH, defining semantic color roles, picking accessible status colors, or when colors look muddy, uneven or fail contrast.
license: MIT
---

# Color systems

A color system is done when every color in the UI comes from a ramp with even
perceptual steps, components reference semantic roles rather than ramp steps, every
text/background pair used in the product passes contrast in every theme, and adding a
new hue follows a recipe instead of a guess.

## Before changing anything

- Read `AGENTS.md`; find existing color sources: token files, `@theme`, Tailwind config,
  `:root` variables, SCSS maps, hard-coded hex in components.
- List the brand constraints: fixed brand hex values, legal or print colors, logo colors.
- Inventory what is in use: `rg -o '#[0-9a-fA-F]{6}\b' src | sort | uniq -c | sort -nr`.
  Near-duplicates (`#1e60d5` vs `#1d5fd6`) collapse into one ramp step.

## Why OKLCH

`oklch(L C H)`: L is perceptual lightness 0–1, C is chroma (0 gray, ~0.37 max, under
0.25 for most sRGB colors), H is hue in degrees. Equal L across hues means roughly equal
perceived lightness, so a blue 600 and a red 600 at the same L have similar contrast
against white; HSL cannot promise that (HSL yellow and blue at 50% lightness differ
wildly). OKLCH is supported in all current evergreen browsers.

## Workflow

```
- [ ] 1. Decide the hue set (neutral, brand, status, optional accent)
- [ ] 2. Generate ramps with the script; adjust brand step to the real brand color
- [ ] 3. Define semantic roles per theme
- [ ] 4. Check every used text/bg pair; fix by moving L, not by eyeballing
- [ ] 5. Define interaction states from roles (hover, active, subtle)
- [ ] 6. Wire into tokens and replace raw values
```

### 1. Hue set

| Ramp | Hue guide (OKLCH H) | Peak chroma |
|---|---|---|
| Neutral | Brand hue or warm 60–90 / cool 240–260 | 0.005–0.02 (never exactly 0: tinted grays look intentional) |
| Brand | From the brand color (`convert` below) | Brand's own chroma |
| Danger | 25–30 | 0.18–0.22 |
| Warning | 70–85 | 0.15–0.18 (yellows only stay vivid at high L) |
| Success | 145–155 | 0.14–0.17 |
| Info | Reuse brand if blue; else 240–255 | 0.13–0.16 |

### 2. Ramps

Use the bundled generator. It produces 11 steps (50–950) at fixed perceptual lightness,
tapers chroma toward the ends, maps each step into sRGB by reducing chroma only (hue
and lightness stay put), and prints contrast against white and black:

```bash
python3 scripts/oklch_palette.py convert "#1d5fd6"          # brand hex -> oklch(0.519 0.195 261.2)
python3 scripts/oklch_palette.py ramp --hue 261 --chroma 0.19 --name brand
python3 scripts/oklch_palette.py ramp --hue 261 --chroma 0.012 --name neutral
```

Then pin the real brand color to the step whose L is closest (0.519 sits between 600 at
0.55 and 700 at 0.47; replace one step with the exact brand value and keep its
neighbours). Never shift the whole ramp to fit one value.

Ramp usage conventions (keep them consistent across hues):

| Steps | Use |
|---|---|
| 50–100 | Subtle backgrounds, selected rows, status banners |
| 200–300 | Borders, dividers, disabled fills |
| 400–500 | Decorative fills, icons on light, large text only |
| 600–700 | Solid action backgrounds with white text, links, body-size colored text |
| 800–950 | Text on tinted backgrounds, dark-mode surfaces (neutral) |

### 3. Semantic roles

Components use roles only. Minimum set:

```css
:root {
  --color-text: var(--color-neutral-900);
  --color-text-muted: var(--color-neutral-600);
  --color-text-on-action: oklch(0.99 0 0);
  --color-bg: var(--color-neutral-50);
  --color-bg-surface: oklch(1 0 0);
  --color-bg-subtle: var(--color-neutral-100);
  --color-border: var(--color-neutral-200);
  --color-border-strong: var(--color-neutral-400);
  --color-action: var(--color-brand-600);
  --color-focus: var(--color-brand-500);
  --color-danger-text: var(--color-danger-700);
  --color-danger-bg: var(--color-danger-50);
  --color-danger-solid: var(--color-danger-600);
}
[data-theme="dark"] {
  --color-text: var(--color-neutral-100);
  --color-text-muted: var(--color-neutral-400);
  --color-bg: var(--color-neutral-950);
  --color-bg-surface: var(--color-neutral-900);
  --color-border: var(--color-neutral-800);
  --color-action: var(--color-brand-400);
  --color-text-on-action: var(--color-neutral-950);
  --color-danger-text: var(--color-danger-300);
  --color-danger-bg: oklch(0.28 0.06 27);
}
```

Every background role has a paired text role. Status uses three roles (text, subtle bg,
solid) so banners, badges and buttons all have a correct pair. Full token naming and
build tooling belong to `design-tokens`; dark theme design rules to `dark-mode-theming`.

### 4. Contrast

WCAG 2.2 AA thresholds (the legal baseline in most jurisdictions):

| Element | Minimum |
|---|---|
| Body text, icons that convey meaning without a label | 4.5:1 |
| Large text (24 px+, or 18.66 px+ bold) | 3:1 |
| UI component boundaries, focus indicators, chart marks | 3:1 against adjacent colors |
| Disabled controls, decoration, logos | No requirement (keep them legible anyway) |

```bash
python3 scripts/oklch_palette.py contrast "oklch(0.99 0 0)" "oklch(0.55 0.16 255)" --min 4.5
```

The script exits 1 below `--min`, so a loop over role pairs works as a CI check. To fix a
failing pair, move L of one color (text darker or bg lighter) while keeping H and C; in
OKLCH this keeps the color's identity. APCA is a useful second opinion for dark themes
and thin type but is not a WCAG 2 conformance measure; see
`color-contrast-accessibility` for that.

### 5. States without new hues

```css
.button {
  background: var(--color-action);
}
.button:hover {
  background: oklch(from var(--color-action) calc(l - 0.06) c h);
}
.button:active {
  background: color-mix(in oklch, var(--color-action), black 18%);
}
.row:hover {
  background: color-mix(in oklch, var(--color-action) 8%, var(--color-bg-surface));
}
```

Relative color syntax (`oklch(from ...)`) works in current Chrome, Edge, Safari and
Firefox; `color-mix()` has slightly wider support. In dark themes hover usually goes
lighter (`l + 0.06`), so define hover per theme or as its own role.

### 6. Wide gamut (optional)

P3 displays can show more chroma. Keep the sRGB value as the base and enhance:

```css
:root { --color-action: oklch(0.55 0.16 255); }
@media (color-gamut: p3) {
  :root { --color-action: oklch(0.55 0.2 255); }
}
```

Re-check contrast after enhancing; chroma changes luminance slightly.

## Gotchas

- Out-of-gamut OKLCH values are clipped by the browser per channel, which can shift hue
  visibly. Gamut-map in the token build (the script does this) rather than shipping
  impossible values.
- Pure gray neutrals next to a saturated brand look dead; a chroma of 0.01 in the brand
  hue fixes it.
- Yellow and orange cannot be both dark and vivid. For warning text, use a dark amber
  (L about 0.45, H about 60) and keep bright yellow for fills with dark text.
- Red/green as the only signal fails for about 8% of men with color-vision deficiency;
  pair status color with an icon or label.
- Brand teams often supply a brand color that fails 4.5:1 with white text. Keep it for
  large surfaces and logos; use a darker step for buttons and links, and document why.
- Opacity-based colors (`rgba(0,0,0,.5)` text) change contrast on every background; use
  solid roles for text.

## Verification

- Run `contrast --min` for every text/bg role pair in each theme; all pass.
- Grep components for hex, `rgb(` and palette utility classes: zero outside token files.
- View a swatch page of all ramps: steps look evenly spaced, no sudden hue jumps.
- Toggle themes and check status banners, badges and focus rings in both.

## Output contract

```markdown
**Ramps:** neutral (H 261, C 0.012), brand (H 261, C 0.19, brand pinned at 600), danger, warning, success
**Roles:** <n> roles x <n> themes, defined in <file>
**Contrast:** <n> pairs checked, all >= 4.5:1 (lowest: text-muted on bg-subtle 4.7:1)
**Changes:** <n> hard-coded colors replaced; brand color kept for <use>, darker step for buttons
**Open questions:** <brand approvals, P3 enhancement>
```
