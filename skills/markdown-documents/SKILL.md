---
name: markdown-documents
description: Writes and maintains Markdown documents that render correctly across GitHub, GitLab, docs sites and editors, using CommonMark and GFM rules for headings, lists, tables, code fences, footnotes, alerts, math and Mermaid diagrams, enforced with markdownlint-cli2, Prettier and lychee link checks. Use when asked to write or clean up README, docs or design-doc Markdown, fix tables or lists that render wrong, add diagrams, set up Markdown linting in CI, or find broken links and anchors.
license: MIT
---

# Markdown documents

Done well means the file renders the same in every target the repo uses, passes the
repo's lint config with no inline disables added to hide problems, every link and anchor
resolves, and the structure (one title, ordered headings, short sections) lets a reader
scan it.

## Before writing

- Read `AGENTS.md`, `CONTRIBUTING.md` and any existing `.markdownlint*`, `.prettierrc*`,
  `.editorconfig` or `.vale.ini`. Follow what is there; do not introduce a second style.
- Identify the renderer(s): GitHub/GitLab web, a docs generator (Docusaurus, MkDocs,
  Starlight, VitePress), an IDE preview, Pandoc. Features differ; GFM-only syntax may
  render as literal text elsewhere.
- Check whether the file is generated (header comment, build script). Edit the source,
  not the output.

## Syntax decisions

| Need | Use | Avoid |
|---|---|---|
| Title | One `#` heading at the top (unless front matter `title` replaces it) | Several `#` headings |
| Sections | `##`, `###` in order, no skipped levels | Bold text as fake headings |
| Emphasis | `**strong**`, `_emphasis_` consistently | Mixing `*` and `_` styles in one repo |
| Code | Fenced blocks with a language tag (` ```bash `) | Indented code blocks, untagged fences |
| Commands the reader copies | One command per line, no `$ ` prompt prefix unless output is shown | Prompts that break copy-paste |
| Callouts on GitHub | `> [!NOTE]`, `> [!TIP]`, `> [!IMPORTANT]`, `> [!WARNING]`, `> [!CAUTION]` | Emoji-prefixed blockquotes |
| Callouts in a docs site | That generator's admonition syntax (`:::note`, `!!! note`) | GitHub alert syntax, which other renderers show literally |
| Diagrams | ` ```mermaid ` fenced block (GitHub, GitLab, most docs sites) | Screenshots of diagrams with no source |
| Math | `$inline$` and `$$block$$` or ` ```math ` on GitHub | Images of equations |
| Footnotes | `text[^1]` and `[^1]: note` (GFM) | Manual superscripts |
| Collapsible detail | `<details><summary>Title</summary>` with a blank line before the Markdown body | Huge always-open logs |
| Line break inside a paragraph | End the line with `\` | Two trailing spaces (invisible, stripped by editors) |

### Lists

- A nested item must be indented to the content start of its parent: 2 spaces under
  `- item`, 3 under `1. item`, 4 under `10. item`. Inconsistent indentation is the top
  cause of broken nesting.
- Put a blank line before a list that follows a paragraph; some renderers merge it otherwise.
- Code blocks or paragraphs inside a list item are indented to the item's content column.
- Ordered lists: write `1.` for every item if the repo lints with `one` style, or number
  sequentially if it uses `ordered`; check MD029's config.

### Tables

- GFM only. Header row, delimiter row, then body; alignment with `:--`, `:-:`, `--:`.
- Escape literal pipes as `\|`, including inside inline code in a cell.
- No multi-line cells; use `<br>` sparingly, or turn the table into headings with lists
  when cells need paragraphs.
- More than about 5 columns or long prose cells: the table will scroll on GitHub and
  mobile. Restructure.
- Prettier aligns table columns; let it, rather than hand-aligning.

```markdown
| Option | Default | Description |
|---|---|---|
| `--retries` | `3` | Attempts before giving up; `0` disables retry |
| `--format` | `text` | One of `text` \| `json` |
```

### Links and anchors

- Relative links between repo files (`../guides/setup.md#install`) so they work on forks
  and branches; absolute URLs only for external resources.
- GitHub anchor slugs: lowercase, spaces to hyphens, most punctuation removed; duplicate
  headings get `-1`, `-2`. Renaming a heading breaks inbound anchors; search for them.
- Link text says where it goes ("installation guide"), never "here".
- Reference-style links (`[guide][setup]` with `[setup]: ./setup.md`) keep long tables
  and paragraphs readable.
- Images: `![meaningful alt text](./img/flow.png)`; empty alt only for decorative images.

### Mermaid

```mermaid
flowchart LR
  A[Upload] --> B{Valid?}
  B -- yes --> C[Queue job]
  B -- no --> D[Return 422]
```

Keep diagrams under about 15 nodes; split bigger ones. Quote labels that contain
parentheses or special characters: `A["Parse (strict)"]`. Validate syntax by rendering
with mermaid-cli when available: `npx -p @mermaid-js/mermaid-cli mmdc -i flow.mmd -o flow.svg`
(downloads a headless browser; needs network). GitHub's renderer may lag the latest
Mermaid syntax; avoid brand-new diagram types for repo docs.

### Front matter

Docs generators read YAML front matter (`---` block at line 1). Quote values containing
`: ` or starting with special characters, keep keys the generator expects (`title`,
`description`, `sidebar_position`), and do not add front matter to files GitHub renders
directly unless the repo already does (GitHub shows it as a table).

## Tooling

markdownlint-cli2 (configuration in `.markdownlint-cli2.jsonc`):

```jsonc
{
  "config": {
    "default": true,
    "MD013": false,                       // line length: off for prose; Prettier handles wrapping
    "MD024": { "siblings_only": true },   // duplicate headings allowed in different sections
    "MD033": { "allowed_elements": ["details", "summary", "br", "kbd", "sup"] }
  },
  "globs": ["**/*.md"],
  "ignores": ["node_modules/**", "CHANGELOG.md", "vendor/**"]
}
```

```bash
npx markdownlint-cli2                    # uses globs from the config
npx markdownlint-cli2 --fix "docs/**/*.md"
npx prettier --check "**/*.md"           # --prose-wrap preserve|always|never from .prettierrc
lychee --offline --include-fragments "**/*.md"   # local files and #anchors only, no network
lychee "**/*.md"                          # also external URLs; needs network
```

`npx` downloads packages on first use; in an offline sandbox, use the versions in the
repo's `devDependencies` or ask before installing. If the repo already uses
markdownlint (the Node library through a different runner) or remark-lint, keep it.

CI step example (GitHub Actions) when the user asks for it:

```yaml
- uses: DavidAnson/markdownlint-cli2-action@v20
  with:
    globs: "**/*.md"
```

Check the action's current major version in its README before pinning.

## Workflow for a document change

```
- [ ] 1. Read conventions and renderer targets
- [ ] 2. Outline with headings before writing paragraphs
- [ ] 3. Write; keep sections short, put commands in fenced blocks
- [ ] 4. Run lint, format check and offline link check
- [ ] 5. Preview the rendered output in the target renderer
- [ ] 6. Report what changed and anything not verified
```

For step 5, at minimum render with the repo's docs tool (`npm run docs:build` or similar,
from `package.json`) or view on GitHub after pushing a branch. When neither is available,
say that rendering was not checked.

## Gotchas

- A line starting with a number and period (`2026. was a good year`) becomes a list item;
  escape it as `2026\.`.
- `<` in prose (`a < b`, `List<String>`) can be eaten as HTML; use inline code.
- Underscores inside words are safe in GFM but not in some older renderers; use code
  spans for identifiers like `snake_case_name`.
- Headings need a space after `#` (`#Title` is a paragraph in CommonMark).
- Tabs in indentation behave like 4 spaces for list nesting; mixed tabs break lists.
- Copy-pasted smart quotes and non-breaking spaces inside code blocks break commands.
- HTML blocks end at the first blank line; Markdown inside `<details>` needs a blank line
  after `<summary>`.

## Output

```markdown
## Docs change: docs/deploy.md
- Restructured into Prerequisites / Deploy / Rollback / Troubleshooting (H2s), 1 H1
- Converted 2 screenshot diagrams to Mermaid; tables reduced from 7 to 4 columns
- Checks: markdownlint-cli2 clean, prettier --check clean, lychee --offline 0 broken
- Not verified: external links (sandbox offline), GitHub rendering of the new alert block
```
