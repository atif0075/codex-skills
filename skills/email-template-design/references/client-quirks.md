# Email client quirks and fixes

Read this when a template renders wrong in a specific client, or before hand-editing
compiled MJML output. Support changes; when in doubt, check caniemail.com (needs network)
and confirm with a real render.

## Classic Outlook for Windows (Word rendering engine)

Applies to Outlook 2016, 2019, 2021 and the Microsoft 365 desktop app in classic mode.
The "new Outlook for Windows" renders like Outlook.com instead.

| Problem | Fix |
|---|---|
| Ignores `max-width`, so fluid layouts go full width | Wrap content in a ghost table: `<!--[if mso]><table width="600"><tr><td><![endif]-->` ... `<!--[if mso]></td></tr></table><![endif]-->` (MJML does this for you) |
| Ignores `margin` and `padding` on `div`, `p` | Put padding on `<td>`; space blocks with table cells or spacer rows |
| Ignores CSS background images | VML `<v:rect>` with `<v:fill type="frame">` inside `<!--[if gte mso 9]>`; MJML's `background-url` on `mj-section` generates this |
| No `border-radius` | Accept square corners, or VML `<v:roundrect>` for bulletproof buttons |
| Line-height inflates or collapses | `mso-line-height-rule: exactly;` alongside `line-height` in px |
| Images scale wrong at 120 DPI displays | Set `width` attribute (not only CSS) on every `<img>`, and include the `o:OfficeDocumentSettings` block with `<o:PixelsPerInch>96</o:PixelsPerInch>` in the head (MJML includes it) |
| Gaps under images | `display: block` on images; `border: 0` |
| Falls back to Times New Roman when the first font in the stack is a web font | Add `<!--[if mso]><style>body, table, td, p, a, h1, h2, h3 { font-family: Arial, sans-serif !important; }</style><![endif]-->` in the head |
| Animated GIF shows only the first frame (some versions) | Make the first frame carry the message |
| `display: none` content still shows | Add `mso-hide: all` |

## Gmail (web, iOS, Android)

| Problem | Fix |
|---|---|
| Message clipped with "[Message clipped] View entire message" | Keep the HTML under about 100 KB; minify, remove comments, avoid repeated inline styles |
| Whole `<style>` block dropped | One CSS syntax error can discard the block; validate CSS. Keep critical styles inline |
| Styles stripped for non-Gmail accounts in the Gmail app (IMAP/POP) | Inline all essential styles; treat `<style>` as progressive enhancement |
| Attribute selectors and some pseudo-classes unsupported | Use class selectors only |
| Blue auto-links on dates, addresses, phone numbers | Wrap in a span with explicit color, or accept |
| Dark mode partially inverts colors (app) | Avoid pure white on pure black logos; give logos a padded light background or transparent PNG with outline |

## Apple Mail (macOS, iOS)

- Best CSS support: media queries, web fonts, `prefers-color-scheme`.
- Auto-detects and links dates, addresses: `<meta name="format-detection" content="telephone=no, date=no, address=no, email=no">` plus explicit link colors.
- Dark mode: honours `@media (prefers-color-scheme: dark)` when the head declares
  `<meta name="color-scheme" content="light dark">` and `<meta name="supported-color-schemes" content="light dark">`.
- iOS scales up small text; `-webkit-text-size-adjust: 100%` prevents layout breaks.

## Outlook.com and new Outlook for Windows

- Dark mode rewrites colors and adds `data-ogsc` / `data-ogsb` attributes; target them
  to adjust: `[data-ogsc] .text { color: #e5e5e5 !important; }`.
- Supports `<style>` and media queries reasonably; strips some properties (positioning).

## Yahoo / AOL

- Media queries are supported, but class names are rewritten; use simple class
  selectors and keep essential styles inline.

## Universal rules

- Width 600-640px for the main column.
- Tables for structure (`role="presentation"` on layout tables), inline styles for
  anything critical, `<style>` for responsive and dark-mode enhancements.
- Absolute URLs (https) for every image and link.
- No JavaScript, forms, video embeds, iframes or external CSS. AMP for Email needs sender
  registration and is rarely worth it.
- Alt text on all images; images off by default in some corporate clients.
- Total images under about 1 MB; each image optimised and sized for 2x display.
