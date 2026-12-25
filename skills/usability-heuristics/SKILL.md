---
name: usability-heuristics
description: Runs a heuristic evaluation of a web or app interface against Nielsen's ten usability heuristics - scopes the tasks, walks each flow in a real browser or from screenshots, logs every violation with location, evidence, heuristic, 0-4 severity and a concrete fix, merges duplicates and delivers a prioritised findings report. Use when asked for a UX review, usability audit, expert review or heuristic evaluation, or to find why users struggle with a flow before running user testing.
license: MIT
---

# Usability heuristics

A useful heuristic evaluation names specific problems on specific screens, explains which
user expectation each one breaks, ranks them by how much they hurt task completion, and
gives a fix a designer or engineer can act on. It is expert inspection, not user research:
say so in the report, and recommend testing for the findings that matter most.

## The ten heuristics (short form)

| # | Heuristic | The question to ask |
|---|---|---|
| H1 | Visibility of system status | Does the user always know what is happening and whether their action worked? |
| H2 | Match between system and the real world | Are words, icons and order the user's, not the database's? |
| H3 | User control and freedom | Can they undo, cancel, go back, and leave without penalty? |
| H4 | Consistency and standards | Do same things look and behave the same, here and on the platform? |
| H5 | Error prevention | Does the design stop mistakes before they happen? |
| H6 | Recognition rather than recall | Are options visible instead of memorised across screens? |
| H7 | Flexibility and efficiency of use | Can experts go faster (shortcuts, defaults, bulk actions) without hurting novices? |
| H8 | Aesthetic and minimalist design | Does every element earn its place, or does noise bury the important parts? |
| H9 | Help users recognise, diagnose and recover from errors | Do errors say what went wrong, why, and how to fix it, in plain words? |
| H10 | Help and documentation | Is help findable, in context, and task-focused when it is needed? |

For probe questions and common violation patterns per heuristic, read
[references/heuristics-checklist.md](references/heuristics-checklist.md) while walking
each screen.

## Severity scale

| Score | Label | Meaning |
|---|---|---|
| 0 | Not a problem | Disagreement only; do not report |
| 1 | Cosmetic | Fix if time allows |
| 2 | Minor | Slows users or causes hesitation; low priority |
| 3 | Major | Causes errors or abandonment for many users; fix before next release |
| 4 | Catastrophic | Blocks task completion or causes data/money loss; fix now |

Rate severity from three factors: frequency (how many users hit it), impact (how hard
to overcome), persistence (once or every time). Note the reasoning in one line.

## Workflow

- [ ] Agree scope: product area, 3-6 key tasks, target user, platform and viewport.
- [ ] Get access: a running local or staging build, seeded test data, a test account.
- [ ] First pass: walk each task end to end as the target user, noting friction.
- [ ] Second pass: inspect each screen against H1-H10 with the checklist.
- [ ] Log every finding with evidence (screenshot path, URL, steps).
- [ ] Merge duplicates, assign severity, write fixes.
- [ ] Write the report, highest severity first; list strengths and limits.

### 1. Scope

```markdown
Product area: <e.g. team billing settings>
Target user: <role, experience level, device>
Tasks:
1. Upgrade from Free to Team plan
2. Add a seat and invite a colleague
3. Download last month's invoice
Out of scope: <marketing site, admin console>
```

Without tasks, an evaluation drifts into visual opinion. If the user gives none, propose
tasks from the product's main routes (`rg -n "path:|route\(|<Route" src`) and confirm.

### 2. Walk the flows

Prefer the running app. In a Codex sandbox, starting a dev server may need approval, and
reaching staging needs network access; ask before logging in with any credentials and use
only test accounts the user provides or the repo seeds.

```bash
npx playwright codegen http://localhost:3000     # record a walk; produces steps you can replay
npx playwright screenshot --full-page http://localhost:3000/settings/billing billing.png
```

Capture every state you pass: empty, loading, error (disconnect network in devtools,
submit invalid data), success, and long content. Many violations live only in those
states. If only screenshots or a Figma file are available, evaluate them and mark
interaction-dependent findings as "needs confirmation in build".

Read the code where it explains behaviour you cannot trigger: validation rules, error
copy, timeouts (`rg -n "toast|Toast|alert\(|error\." src`).

### 3. Log findings

One row per problem per location. Write what you saw, not what you felt.

```markdown
| ID | Task | Screen / element | Observation | Heuristic | Sev | Fix |
|---|---|---|---|---|---|---|
| F07 | 2 | Invite modal, "Send" | After Send, modal closes with no confirmation; invite not visible in member list until refresh | H1 | 3 | Show "Invite sent to a@b.com" toast and add a "Pending" row immediately |
```

Rules:

- One heuristic per finding (the primary one). If two apply, choose the one whose fix
  matches your recommendation.
- A finding without evidence (screenshot, URL, reproducible steps) does not go in the
  report.
- Fixes describe the change, not "improve clarity". Suggest copy when the problem is copy.
- Record strengths too (things to keep), so the fix list does not remove them.

### 4. Consolidate

- Merge the same problem across screens into one finding with a list of locations.
- Sort by severity, then by how many tasks are affected.
- Group fixes that share a cause ("no global toast system" explains six H1 findings).
- Flag the 3-5 findings worth validating with real users.

## Gotchas

- Heuristics catch expert-visible problems; they miss domain misunderstandings and
  motivation issues. State that limitation; never present findings as user data.
- One evaluator finds a minority of problems. If the user can, have 2-3 people evaluate
  independently and merge. When you are the only evaluator, say so.
- Do not let aesthetic preference masquerade as H8. Clutter is a finding only when it
  hides something the user needs.
- Consistency (H4) includes platform conventions: a custom date picker that breaks
  keyboard entry is a violation even if it is internally consistent.
- Accessibility overlaps but is not the same review. Note obvious barriers and recommend
  `$wcag-accessibility-audit` for conformance.

## Verification

- Every severity 3-4 finding has a screenshot and reproducible steps.
- Re-walk each task using only the report's fixes as a mental patch: would the task now
  complete without the friction? If not, a finding is missing.
- Each fix is feasible within the product's stack; check with the code when unsure.

## Report template

```markdown
# Heuristic evaluation: <product area>
Date: <date>  Evaluator(s): <n>  Build: <url / commit>  Viewports: <desktop 1440, mobile 390>
Method: expert inspection against Nielsen's 10 heuristics, severity 0-4. Not user testing.

## Summary
<3-5 sentences: overall state, top risks, recommended next step>
Findings: <n> total - <a> catastrophic, <b> major, <c> minor, <d> cosmetic

## Top issues
1. **[Sev 4, H5] Delete workspace has no confirmation** - Settings > Danger zone.
   Evidence: shots/f02.png. Fix: typed-name confirmation dialog; 30-day soft delete.

## All findings
| ID | Task | Location | Observation | Heuristic | Sev | Fix |

## Heuristic coverage
| Heuristic | Findings | Worst severity |

## Strengths to keep
- <...>

## Recommended for user testing
- <finding IDs and the question to test>

## Limits
<states not reachable, roles not tested, single evaluator>
```

Related: rewrite state copy with `$ui-copy-states`; map the flow you evaluated with
`$user-flows`; a visual polish critique is `$ui-design-review`.
