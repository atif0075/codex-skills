# Manual accessibility pass, mapped to WCAG 2.2 AA

Use this for a release pass or when writing findings that need a success criterion (SC)
number. Each row is something automated scanners cannot decide on their own. Record every
row as pass, fail (with element and user impact), or not applicable.

## Keyboard

| Check | How | SC |
|---|---|---|
| Every control reachable | Tab through the whole page; count stops against visible controls | 2.1.1 Keyboard |
| No keyboard trap | Tab into and out of embeds, editors, date pickers, iframes | 2.1.2 No Keyboard Trap |
| Focus order matches meaning | Order of stops follows reading order, not DOM accidents from CSS grid/flex `order` | 2.4.3 Focus Order |
| Focus visible | Every stop has a visible indicator with 3:1 contrast against adjacent colours | 2.4.7 Focus Visible, 1.4.11 |
| Focus not obscured | Sticky headers, cookie banners and chat bubbles do not fully hide the focused element | 2.4.11 Focus Not Obscured (Minimum) |
| Composite widgets | Tabs, menus, listboxes, grids use arrow keys inside, one Tab stop overall | 2.1.1, 4.1.2 |
| Dialogs | Focus moves in on open, is contained, Escape closes, focus returns to the trigger | 2.4.3 |
| Single-key shortcuts | Can be turned off or remapped, or only work when the component has focus | 2.1.4 Character Key Shortcuts |

## Screen reader

Run with VoiceOver (macOS: Cmd+F5; Safari) and NVDA (Windows; Firefox or Chrome). Navigate by
headings (VO+Cmd+H / H), landmarks (rotor / D) and form controls (F).

| Check | Expected | SC |
|---|---|---|
| Page title | Unique, describes the page | 2.4.2 Page Titled |
| Headings | One `h1`, levels not skipped for styling, headings describe sections | 1.3.1, 2.4.6 |
| Landmarks | `main`, `nav`, `header`, `footer` present; multiple `nav`s labelled | 1.3.1 |
| Control names | Each control announces a name that matches its visible label | 4.1.2, 2.5.3 Label in Name |
| States | Expanded/collapsed, selected, pressed, checked, invalid are announced | 4.1.2 |
| Status messages | Form errors, "added to cart", search result counts announced without moving focus (`role="status"` / `aria-live`) | 4.1.3 Status Messages |
| Images | Informative images described; decorative images silent (`alt=""`) | 1.1.1 |
| Language | `lang` on `html`; inline language changes marked | 3.1.1, 3.1.2 |

## Visual and layout

| Check | How | SC |
|---|---|---|
| Text contrast | 4.5:1 normal, 3:1 large (24px, or 18.66px bold) | 1.4.3 |
| Non-text contrast | Input borders, icons that carry meaning, focus rings at 3:1 | 1.4.11 |
| Resize text | Browser zoom 200%: nothing clipped or overlapping | 1.4.4 |
| Reflow | Viewport 320 CSS px wide (1280px at 400%): single column, no horizontal scroll except tables, maps, code | 1.4.10 |
| Text spacing | Apply line-height 1.5, paragraph spacing 2x, letter 0.12em, word 0.16em: no loss of content | 1.4.12 |
| Colour alone | Errors, required fields, chart series, links in text distinguishable without colour | 1.4.1 |
| Orientation | Works in portrait and landscape unless essential | 1.3.4 |
| Hover/focus content | Tooltips dismissable (Escape), hoverable, persistent | 1.4.13 |

## Pointer and motion

| Check | How | SC |
|---|---|---|
| Target size | Targets at least 24x24 CSS px, or spaced so a 24px circle does not overlap a neighbour | 2.5.8 Target Size (Minimum) |
| Dragging | Every drag action has a single-pointer alternative (buttons, inputs) | 2.5.7 Dragging Movements |
| Pointer cancellation | Actions fire on up-event; sliding off cancels | 2.5.2 |
| Motion | Parallax and auto-animations respect `prefers-reduced-motion`; auto-moving content can be paused | 2.2.2, 2.3.3 (AAA, recommended) |
| Flashing | Nothing flashes more than three times per second | 2.3.1 |

## Forms and authentication

| Check | Expected | SC |
|---|---|---|
| Labels | Persistent visible labels; placeholder is not the label | 3.3.2 |
| Error identification | Error text names the field and the problem, linked via `aria-describedby` | 3.3.1, 3.3.3 |
| Autocomplete | Personal data fields carry `autocomplete` tokens (`email`, `given-name`, `postal-code`) | 1.3.5 |
| Redundant entry | Information already given in the flow is pre-filled or selectable | 3.3.7 |
| Accessible authentication | No cognitive test (puzzle, transcription) without an alternative; paste and password managers allowed | 3.3.8 |
| Timeouts | Users warned and can extend sessions | 2.2.1 |

## Recording a finding

```markdown
- [fail] SC 4.1.3 Status Messages - Cart drawer: "Added to cart" is visual only; NVDA
  and VoiceOver announce nothing after activating "Add to cart". Screen reader users do
  not know the action succeeded. Fix: render the message in a persistent
  `<div role="status">` that exists before the update.
```
