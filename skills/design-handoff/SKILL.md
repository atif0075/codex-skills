---
name: design-handoff
description: Prepares design-to-engineering handoff specs that leave nothing to guess - token-referenced measurements and redlines, a full component state matrix, responsive rules per breakpoint, interaction and motion specs, accessibility notes (roles, focus order, labels), content limits and truncation, asset exports, and acceptance criteria. Works from Figma Dev Mode, screenshots or an existing build. Use when handing a design to developers, writing a UI spec or redline document, or when implemented screens keep drifting from the design.
license: MIT
---

# Design handoff

A handoff is complete when an engineer who was not in any design meeting can build the
screen, every state included, without asking a question, and a reviewer can check the
result against written acceptance criteria. Values reference tokens, never raw pixels
pulled off a mockup.

## Inputs to gather first

1. The design source: Figma file and frame links (Dev Mode, variables), exported PNGs,
   or a prototype. Note the file version or date.
2. The codebase's design system: tokens file, component library, Storybook
   (`rg -l "createTheme|@theme|tokens\.json|style-dictionary" .`, `ls src/components`).
   Read `AGENTS.md` for naming and where specs live.
3. The flow the screens belong to, and which states the designer drew.

If the design uses values that are not tokens (a 13px gap, an off-palette gray), list
them as questions rather than inventing new tokens.

## Workflow

- [ ] Map every element to an existing component or mark it as new.
- [ ] Specify layout and spacing in tokens; redline only what is not obvious.
- [ ] Fill the state matrix for every interactive and data-driven element.
- [ ] Write responsive rules at each breakpoint.
- [ ] Specify interactions, motion, accessibility and content rules.
- [ ] Export assets; list them with formats.
- [ ] Write acceptance criteria; review with the designer; file open questions.

### 1. Component mapping

```markdown
| Element | Component | Variant / props | New? |
|---|---|---|---|
| Plan cards | `Card` | `variant="outlined"`, selected state | No |
| Seat stepper | - | - | New: `QuantityStepper` |
| Price | `Text` | `size="2xl" weight="semibold"` | No |
```

New components get their own section with anatomy (named parts), props and states.
Prefer extending an existing component over a near-duplicate.

### 2. Layout and redlines

Write layout as rules, not coordinates:

```markdown
Page: max-width `--container-lg` (1120px), centred, side padding `--space-6`.
Plan grid: 3 columns >= 1024px, gap `--space-6`; cards equal height; stack below 768px.
Card: padding `--space-6`; title -> price `--space-2`; price -> features `--space-5`.
Primary button: full card width, pinned to card bottom (cards align their buttons).
```

Redline (annotated measurements) only where a rule would be ambiguous: optical offsets,
overlaps, non-grid alignment. If you produce a visual redline, generate an HTML overlay
on the real screenshot so it stays editable:

```html
<div style="position:relative;width:1440px">
  <img src="plan-select.png" width="1440">
  <div style="position:absolute;left:160px;top:312px;width:24px;height:1px;background:#e5004c"></div>
  <span style="position:absolute;left:162px;top:296px;font:600 11px system-ui;color:#e5004c">space-6 / 24</span>
</div>
```

### 3. State matrix

Every interactive or data-driven element gets one row per state. Missing states are the
main source of improvised UI.

| Element | Default | Hover | Focus-visible | Active | Disabled | Loading | Error | Empty | Selected |
|---|---|---|---|---|---|---|---|---|---|
| Plan card | outlined | border `--border-strong` | 2px ring `--focus` | - | n/a | skeleton | - | - | border `--accent`, check icon, `aria-checked="true"` |
| Continue button | primary | primary-hover | ring | pressed | when no plan, with helper text | spinner, label kept, `aria-busy` | - | - | - |
| Seat stepper | value 1 | - | ring on input | - | at min/max bounds per side | - | "Max 500 seats" below | - | - |

Also specify page-level states: first load, slow load (over 1 s), API error, no
permission, and partial data. Wording goes through `$ui-copy-states`.

### 4. Responsive rules

```markdown
| Breakpoint | Change |
|---|---|
| < 640 | Cards stack; sticky bottom bar holds total + Continue; comparison table becomes accordion |
| 640-1023 | 2-column grid; third card wraps full width |
| >= 1024 | 3 columns; comparison table visible |
Text never truncates on prices or plan names; feature lists clamp at 6 with "Show all".
```

Use the breakpoints the codebase already defines.

### 5. Interaction and motion

```markdown
- Selecting a card selects its radio; arrow keys move between cards (radiogroup).
- Seat stepper: typing allowed; clamps on blur; long-press repeats every 100 ms.
- Total price updates without layout shift; number crossfade 150 ms `--ease-out`.
- Reduced motion: no crossfade, instant update.
```

### 6. Accessibility

- Roles and names: plan cards are a `radiogroup` labelled "Choose a plan"; icon buttons
  have `aria-label`.
- Focus order follows visual order; after "Continue" errors, focus moves to the first
  invalid field.
- Contrast pairs referenced by token and checked (`$color-contrast-accessibility`).
- Targets at least 24x24 CSS px (44 on touch layouts).
- Headings: one `h1`, logical `h2` per section.

### 7. Content rules

| Field | Max length | Overflow | Localisation |
|---|---|---|---|
| Plan name | 24 chars | never truncate; wrap | allow +35% length (German, Finnish) |
| Feature item | 60 chars | wrap to 2 lines | - |
| Price | - | currency from locale; `Intl.NumberFormat` | RTL mirrors layout, not numbers |

### 8. Assets

List each asset with format and source: SVG for icons and illustrations (optimised,
`currentColor` where it should inherit), AVIF/WebP plus fallback for photos with sizes
for `srcset`, and fonts already in the system. In Figma Dev Mode, export from the
asset's frame, not a screenshot crop.

## Acceptance criteria

Write checkable statements, not "matches the design":

```markdown
- [ ] At 1440, 1024, 768, 375 widths the layout matches the responsive table.
- [ ] All values come from tokens; no new hard-coded colors or spacing (grep clean).
- [ ] Each state in the matrix is reachable in Storybook or by a documented step.
- [ ] Keyboard: tab reaches every control in order; arrows move within plan cards.
- [ ] Screen reader announces "Team, radio button, 2 of 3, selected".
- [ ] Visual diff against approved screenshots under 1% per viewport (if tooling exists).
```

## Gotchas

- Figma auto layout and CSS differ: Figma "space between" with one child, absolute
  children, and text box heights (line-height trimming) do not map 1:1. Spec intent.
- Mockups show perfect data. Specify the 0, 1, many and very long cases explicitly.
- Designers draw hover but rarely focus-visible, disabled-with-reason, or loading.
  The state matrix catches this; ask instead of inventing.
- Pixel values measured from a 2x export are double. Check the export scale.
- A spec that duplicates the token values (hex codes beside token names) goes stale; refer
  to token names, and link the token file.

## Verification

1. Walk the spec as the implementer: for every element, can you write the code without
   a question? Each "it depends" becomes an open question.
2. Grep the design for values without a token and confirm each is listed.
3. After implementation, compare screenshots at each breakpoint and tick acceptance
   criteria one by one.

## Output template

```markdown
# Handoff: <feature> (<design link>, version <date>)
Owner: <designer>  Engineer: <name>  Status: draft | ready | in build
## Scope and flow
## Component mapping
## Layout
## State matrix
## Responsive
## Interaction and motion
## Accessibility
## Content rules
## Assets
## Acceptance criteria
## Open questions
| # | Question | For | Blocking? |
```

Related: implementing from Figma directly with `$figma-to-code`; adding missing tokens
with `$design-tokens`.
