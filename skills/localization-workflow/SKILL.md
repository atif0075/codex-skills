---
name: localization-workflow
description: Runs the translation pipeline around an app or docs site - source string hygiene, key naming, translator context, glossaries, TMS sync with Crowdin, Lokalise, Phrase or Weblate, machine-translation drafts with human review, pseudo-localization, and CI checks that catch missing keys and broken ICU or i18next placeholders. Use when setting up or fixing a translation workflow, adding a new language, syncing locale files with a TMS, translating JSON, PO, XLIFF or strings files, or reviewing translations before release.
license: MIT
---

# Localization workflow

Done well means: one source locale is the single source of truth, every string reaches
translators with enough context to translate it once, translated files flow back
automatically, and CI blocks a release when a locale is missing keys or has a broken
placeholder. Nobody hand-edits translated files in the repo without the TMS knowing.

The code side (ICU message syntax in components, RTL layout, locale routing, formatting
dates and numbers) belongs to `$frontend-i18n`. This skill covers the strings and the
people and tools that move them.

## Inspect before changing anything

```bash
cat AGENTS.md 2>/dev/null | sed -n '1,80p'          # conventions, package manager
ls -R locales/ i18n/ messages/ public/locales/ 2>/dev/null | head -50
ls crowdin.yml crowdin.yaml .phrase.yml lokalise.yml .weblate 2>/dev/null
rg -n "i18next|next-intl|react-intl|formatjs|vue-i18n|gettext|Localizable|xcstrings" \
   package.json pyproject.toml *.gradle* 2>/dev/null | head
```

Establish: the source locale, the file format and layout, the library (decides placeholder
syntax), whether a TMS is already connected, and who reviews translations (in-house,
agency, community, nobody yet).

## Format and layout defaults

| Stack | Format | Layout | Placeholder syntax |
|---|---|---|---|
| i18next / react-i18next | JSON | `locales/<lang>/<namespace>.json` | `{{name}}`, plural keys `_one`, `_other` |
| next-intl, FormatJS, vue-i18n (ICU mode) | JSON | `messages/<lang>.json` | ICU `{name}`, `{count, plural, ...}` |
| Python, PHP, C (gettext) | PO / POT | `locale/<lang>/LC_MESSAGES/<domain>.po` | `%(name)s`, `{name}`, `%s` |
| Android | `strings.xml` | `res/values-<lang>/strings.xml` | `%1$s`, `<plurals>` |
| iOS / macOS (Xcode 15+) | String Catalog `.xcstrings` | one catalog per target | `%@`, `%lld` |
| Enterprise handoff | XLIFF 2.0 / 1.2 | exported per release | format-specific |

Keep the format the stack already uses. Converting formats mid-project loses TMS memory
and translator comments.

## String hygiene (fix at the source)

Most translation bugs are source-string bugs. Before the first sync, audit the source:

| Problem | Example | Fix |
|---|---|---|
| Concatenation | `t('hello') + name + t('welcome')` | One message with a placeholder: `Hello {name}, welcome` |
| Plurals by `if` | `count === 1 ? 'file' : 'files'` | ICU plural or i18next plural keys; languages have up to 6 forms |
| Reused key across contexts | `"open"` for a verb button and an adjective status | Separate keys: `file.open_action`, `ticket.status_open` |
| Text in images or SVGs | Banner with baked-in text | Move text to strings; overlay with CSS |
| Sentence split around markup | `t('click')` `<a>` `t('here')` | Rich-text message: `Click <link>here</link>` (Trans component / rich text API) |
| Hard-coded formats | `"$" + price`, `MM/DD` | `Intl.NumberFormat`, `Intl.DateTimeFormat`, or library formatters |
| Ambiguous short strings | `"Post"`, `"Archive"` | Add a description for translators (below) |

Key naming: semantic and namespaced by feature (`checkout.summary.total_label`), never the
English text as the key unless the stack is gettext (where msgid is the English string and
`msgctxt` disambiguates).

## Translator context

Context is the cheapest quality lever. Provide it in the form the TMS reads:

- i18next / ICU JSON: a parallel description file or the TMS's key comments field. Crowdin
  and Lokalise both display key comments; many teams keep `en.context.json` and upload it.
- gettext: `#.` extracted comments (`# Translators:` comments in code are extracted by
  `xgettext --add-comments=Translators:`) and `msgctxt`.
- Android: `<string name="..." description="...">` is not standard; use XML comments above
  the string or the TMS comment field. Mark non-translatable strings `translatable="false"`.
- Every placeholder: say what it holds ("{name} is the workspace name, max 40 chars").
- Length limits for buttons, tabs, push notifications. Screenshots attached in the TMS
  for anything UI-dense.

## Glossary and do-not-translate list

Create `docs/l10n/glossary.csv` (or the TMS glossary) before translating at scale:

```csv
term,part_of_speech,definition,de,fr,ja,do_not_translate
Workspace,noun,Top-level container for projects,Workspace,espace de travail,ワークスペース,
Acme Cloud,proper noun,Product name,,,,yes
deploy,verb,Release code to an environment,bereitstellen,déployer,デプロイする,
```

Product names, plan names, CLI commands, code identifiers and legal entity names are
usually do-not-translate. Confirm with the user; marketing teams sometimes localize plan
names.

## Pipeline

```
- [ ] 1. Developers add or change source strings only (source locale file)
- [ ] 2. CI on merge: extract/validate source, push sources to the TMS
- [ ] 3. TMS: machine-translation pre-fill (optional), human translation, review step
- [ ] 4. TMS -> repo: pull approved translations into a bot PR (never direct to main)
- [ ] 5. CI on the bot PR: run the locale checker, pseudo-locale smoke test, build
- [ ] 6. Release gate: required locales at 100% approved, or fall back per policy
```

Decide the fallback policy explicitly: ship with source-language fallback for missing
strings (fast, common for SaaS), or block the release until 100% (regulated, contractual).

### Crowdin example

```yaml
# crowdin.yml
project_id_env: CROWDIN_PROJECT_ID
api_token_env: CROWDIN_PERSONAL_TOKEN
preserve_hierarchy: true
files:
  - source: /locales/en/**/*.json
    translation: /locales/%two_letters_code%/**/%original_file_name%
```

```bash
crowdin upload sources            # push changed source strings
crowdin download                  # pull translations into the paths above
crowdin status                    # per-language progress
```

Lokalise (`lokalise2 file upload` / `file download`), Phrase Strings (`phrase push` /
`phrase pull` with `.phrase.yml`) and Weblate (git-based, or the `wlc` client) follow the
same push-sources, pull-translations shape; read the project's existing config and the
tool's `--help` rather than guessing flags. Official GitHub Actions or integrations exist
for each and are the usual way to automate step 4.

All TMS commands need network access and an API token from environment variables. In a
Codex sandbox with network off, prepare the config and commands and ask the user to run
them or approve network access. Never write a token into a config file.

Uploading *translations* (as opposed to sources) to a TMS can overwrite reviewed work.
Show the user what will be overwritten and get a clear yes first.

## Machine and AI-drafted translations

Codex can draft translations, but treat them as pre-fill, not final:

1. Translate from the source locale only, never chain (en to de to nl).
2. Apply the glossary and do-not-translate list; keep placeholders, tags and ICU syntax
   byte-identical except for translatable branch text.
3. Respect each language's plural categories: Arabic needs zero/one/two/few/many/other,
   Polish one/few/many/other, Japanese only other. Generate the right i18next keys per
   locale (`_few`, `_many`) rather than copying English's two.
4. Mark output as needing review (the TMS's "unapproved" state, or a `needs-review` label
   on the PR). Legal, medical, financial, safety and marketing copy always gets a native
   human reviewer before release.

## Pseudo-localization

Run a pseudo-locale before real translations exist to catch hard-coded strings, truncation
and concatenation:

- Accent and expand: `Save changes` to `[Šåvé çháñgéš ~~~~~~]` (about 30-40% longer;
  German and Finnish UI text often runs that long).
- Wrap in brackets so clipped text and concatenated fragments are visible.
- Many libraries and TMSs offer a pseudo-locale; otherwise generate `locales/en-XA/` from
  the source with a small script, keeping placeholders untouched.

## Validate locale files

Run the bundled checker on JSON locales (ICU, i18next and printf styles are detected):

```bash
python3 scripts/check_locales.py locales/en.json locales/de.json locales/fr.json
python3 scripts/check_locales.py --dir locales --source en            # en.json or en/*.json layouts
python3 scripts/check_locales.py --dir locales --source en --allow-same '^brand\.' --strict
```

It reports missing and extra keys, empty values, placeholder mismatches, ICU plurals
without an `other` branch, markup tag differences and values identical to the source. Exit
code 1 means errors; wire it into CI on the translation PR.

For other formats use the native checker: `msgfmt --check -o /dev/null de.po` (gettext),
Android lint's `MissingTranslation` and `StringFormatInvalid`, and Xcode's String Catalog
state column for iOS.

## Gotchas

- Changing source text without changing the key silently keeps stale translations. For
  meaning changes, create a new key or mark the string for re-translation in the TMS.
- Deleting a source key before the TMS sync deletes its translation memory link; remove
  keys in the same PR that removes their usage, then sync.
- Hand edits to `locales/de/*.json` in the repo get overwritten on the next pull. Make
  fixes in the TMS, or configure the TMS to import repo changes.
- Locale codes differ by tool (`pt-BR`, `pt_BR`, `pt-rBR` on Android). Map them once in
  the TMS config instead of renaming files by hand.
- Sorting or reformatting JSON files creates huge diffs on every pull; let the TMS export
  format win and exclude locale files from formatters if they fight.

## Verification

- The checker passes for every shipped locale (or the failures match the agreed fallback).
- Pseudo-locale build shows no unbracketed strings on the main screens.
- A changed source string appears in the TMS after the CI push, and a translation approved
  in the TMS appears in a bot PR.
- Report: locales and coverage, checker output summary, strings flagged for human review,
  and any TMS step the user must run with network access.
