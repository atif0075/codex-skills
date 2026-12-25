---
name: wcag-accessibility-audit
description: Audits web pages and UI components against WCAG 2.2 Level AA - automated axe-core scan, then manual keyboard, screen reader, zoom/reflow, contrast and forms passes - and produces a findings report mapped to success criteria with severity, evidence and code fixes. Use when a user asks for an accessibility audit, a WCAG or ADA/EAA compliance check, a VPAT/ACR input, a review of a page or component for screen reader and keyboard users, or wants to know which WCAG 2.2 criteria a UI fails.
license: MIT
---

# WCAG 2.2 AA audit

Done well means: every finding cites a success criterion, shows evidence (selector, screenshot
or reproduction steps), states who is affected, and has a concrete fix; the report says what
was tested, how, and what was not covered. Automated tools find roughly a third of issues; an
audit without the manual passes is a scan, and must be labeled as one.

Legal compliance (ADA, Section 508, EN 301 549 / European Accessibility Act) is a legal
judgment. Report against WCAG and say plainly that a legal or accessibility specialist should
confirm conformance claims and any VPAT/ACR before publication.

## Scope first

Agree on this before testing and write it at the top of the report:

- Pages or components in scope (pick representative templates: home, list, detail, form,
  checkout, auth, error page), plus key user journeys.
- Target: WCAG 2.2 Level A + AA (default). AAA only if asked.
- Environments: browsers and screen readers (default: Chrome + NVDA or JAWS on Windows,
  Safari + VoiceOver on macOS/iOS, Chrome + TalkBack on Android when mobile is in scope).
- Test accounts and data. Use the project's seed or fixture credentials for local or staging
  environments; never sign in to production with real user data for an audit.

## Workflow

```
- [ ] 1. Read AGENTS.md; find how to run the app locally and any existing a11y tests
- [ ] 2. Automated scan of each page and state (axe), save raw results
- [ ] 3. Keyboard pass
- [ ] 4. Screen reader pass on key journeys
- [ ] 5. Visual pass: zoom 200%, reflow at 320 CSS px, text spacing, contrast, motion
- [ ] 6. Forms and errors pass
- [ ] 7. Code review of semantics (landmarks, headings, names, ARIA usage)
- [ ] 8. De-duplicate, map to criteria, assign severity, write fixes
- [ ] 9. Report (template below); re-test fixes if asked
```

## 1. Automated scan

Use what the project has; otherwise a one-off Playwright script (packages need network):

```ts
// a11y-scan.spec.ts — npx playwright test a11y-scan.spec.ts
import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

for (const path of ["/", "/products", "/checkout"]) {
  test(`axe ${path}`, async ({ page }) => {
    await page.goto(path);
    const results = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
      .analyze();
    console.log(JSON.stringify(results.violations, null, 2));
    expect(results.violations).toEqual([]);
  });
}
```

- Scan every state, not just page load: open menus, dialogs, validation errors, empty and
  loading states. Run axe again after each interaction.
- Treat axe "incomplete" results as manual checks to do, not passes.
- Lighthouse's accessibility score is a subset of axe; never cite it as conformance.

## 2. Keyboard pass

Unplug the mouse mentally. For each page:

- Tab through everything: every interactive element is reachable, in a logical order, with a
  clearly visible focus indicator (2.1.1, 2.4.3, 2.4.7).
- Focused element is not hidden behind sticky headers, cookie banners or chat widgets
  (2.4.11 Focus Not Obscured, new in 2.2).
- No traps: you can leave every widget, including embedded iframes and modals (2.1.2).
- Composite widgets follow expected keys (arrows in menus/tabs/listboxes, Escape closes,
  Enter/Space activate); compare against `$aria-patterns`.
- Modals move focus in, keep it in, and return it to the trigger on close.
- A skip link or landmarks let users bypass repeated navigation (2.4.1).
- Single-character shortcuts can be turned off or remapped (2.1.4).

## 3. Screen reader pass

Run the main journeys end to end. Check that:

- Page `<title>` and the `h1` identify the page; headings form an outline (1.3.1, 2.4.2, 2.4.6).
- Landmarks exist (`header`, `nav`, `main`, `footer`) and are labeled when repeated.
- Every control announces name, role, state and value (4.1.2); icon buttons are not "button".
- Images have meaningful alt, decorative images are silent (1.1.1).
- Dynamic updates (toasts, cart count, search results, errors) are announced (4.1.3).
- Reading order matches visual order (1.3.2).

## 4. Visual pass

- Zoom to 200%: no loss of content or function (1.4.4). At 1280px wide and 400% zoom (320 CSS
  px) content reflows to one column with no horizontal scroll, except tables, maps and
  similar (1.4.10).
- Text spacing override (line-height 1.5, paragraph 2x, letter 0.12em, word 0.16em) does not
  clip text (1.4.12).
- Contrast: text 4.5:1, large text (24px, or 18.66px bold) 3:1, UI component boundaries,
  focus indicators and meaningful icons 3:1 (1.4.3, 1.4.11). Check hover, focus, disabled-
  looking-but-enabled and placeholder states. Color is never the only cue (1.4.1).
- Pointer targets are at least 24x24 CSS px or have enough spacing (2.5.8, new in 2.2).
- Content on hover/focus (tooltips) is dismissible, hoverable and persistent (1.4.13).
- Motion: no flashing more than 3 times per second (2.3.1); auto-moving content over 5 s can
  be paused (2.2.2); orientation not locked (1.3.4).

## 5. Forms and errors

- Every field has a programmatic label; placeholder is not a label (1.3.1, 3.3.2, 2.5.3 label
  in name matches visible text).
- Required fields and formats are stated before submission; errors identify the field and
  describe the fix in text (3.3.1, 3.3.3); errors on legal or financial submissions can be
  reviewed or reversed (3.3.4).
- Personal data fields have correct `autocomplete` tokens (1.3.5).
- Information already entered in the same process is not asked for again (3.3.7, new in 2.2).
- Login does not require a cognitive test such as transcribing or remembering; paste and
  password managers work (3.3.8, new in 2.2).
- Help mechanisms (contact, chat) appear in the same relative place on each page (3.2.6).
- Drag-only interactions have a single-pointer alternative (2.5.7, new in 2.2).

For the full A/AA criterion list with test methods, read
[references/wcag-22-aa-checklist.md](references/wcag-22-aa-checklist.md) when building the
report's coverage table or when a finding's criterion is unclear.

## Severity

| Severity | Meaning |
|---|---|
| Critical | Blocks a task for a user group (keyboard trap, unlabeled submit, inaccessible checkout step) |
| Serious | Task possible but very hard or error-prone (missing error association, focus lost after dialog) |
| Moderate | Friction or confusion (heading levels skipped, vague link text) |
| Minor | Polish; low impact (redundant title attribute) |

Group repeated issues from a shared component into one finding with all locations listed;
fixing the component fixes them all.

## Gotchas

- Do not "fix" with ARIA what native HTML solves; `role="button"` on a `div` still needs
  keyboard handling. First rule of ARIA: use the native element.
- `aria-hidden="true"` on a focusable element creates a ghost focus stop; check with Tab.
- Overlay widgets that claim to fix accessibility automatically do not produce conformance;
  note them in the report if present.
- `outline: none` with no replacement is the most common 2.4.7 failure; check `:focus-visible`.
- An axe pass on the initial load says nothing about the error state of a form.
- 4.1.1 Parsing is obsolete in WCAG 2.2; do not report it.

## Report template

```markdown
# Accessibility audit: <product>, <date>
**Standard:** WCAG 2.2 Level AA   **Method:** axe-core 4.x + manual (keyboard, NVDA 2025.x/Chrome, VoiceOver/Safari)
**Scope:** /, /search, /product/:id, /checkout (guest), sign-in   **Not tested:** PDFs, admin area
**Summary:** 4 critical, 7 serious, 9 moderate, 3 minor. Checkout cannot be completed by keyboard.

| # | Severity | WCAG SC | Location | Issue | Who is affected | Fix |
|---|---|---|---|---|---|---|
| 1 | Critical | 2.1.2 No Keyboard Trap | /checkout, address modal | Focus cannot leave the postcode lookup iframe | Keyboard, switch users | Close lookup on Escape; return focus to field |

### Finding 1 details
Steps to reproduce, evidence (selector, screenshot), code fix (diff), how to re-test.

**Coverage:** table of criteria: Pass / Fail / Not applicable / Not tested
**Note:** This is a technical assessment against WCAG, not legal advice on compliance.
```

## Verification

- [ ] Every finding has an SC number, evidence and a fix; no SC cited that does not exist.
- [ ] Each fixed issue was re-tested with the same method that found it (axe re-run plus the
      manual step).
- [ ] The coverage table accounts for every A and AA criterion.
