---
name: citation-management
description: Manages references end to end - fetches clean BibTeX or CSL JSON by DOI, keeps one deduplicated .bib with stable keys (Zotero plus Better BibTeX), wires citations into LaTeX (biblatex/biber or natbib), Pandoc citeproc, Quarto and Typst, switches styles like APA, IEEE or Chicago with CSL, and lints the bibliography against the manuscript. Use when references are broken or inconsistent, a citation style must change, a .bib file needs cleaning, or citations must be added to a paper, thesis or docs.
license: MIT
---

# Citation management

The bibliography is right when every in-text citation resolves to exactly one entry,
every entry's metadata comes from the publisher or DOI registry rather than memory, keys
never change once cited, and switching styles is a one-line change.

## Inspect first

```bash
find . -name '*.bib' -o -name '*.csl' -o -name 'CITATION.cff' | grep -v node_modules
grep -rnE 'usepackage.*\{(biblatex|natbib)\}|addbibresource|\\bibliography(style)?\{' --include='*.tex' .
grep -nE '^(bibliography|csl|cite-method):' *.qmd *.md _quarto.yml 2>/dev/null
cat latexmkrc .latexmkrc 2>/dev/null
```

Identify the toolchain and the authoritative library (a Zotero auto-export, a
hand-maintained .bib, a reference manager's sync). Edit the source of truth, not a copy
that will be overwritten on the next export. Check `AGENTS.md` for the build command.

## Toolchain choice

| Writing in | Default | Notes |
|---|---|---|
| LaTeX, new project | biblatex + biber | Unicode, `date`/`journaltitle` fields, flexible styles |
| LaTeX, journal template | Whatever the template uses (often natbib + BibTeX `.bst`) | Never swap a publisher's required setup |
| Markdown / Word output | Pandoc `--citeproc` + CSL | 10,000+ CSL styles available |
| Quarto | `bibliography:` and `csl:` in YAML | Same citeproc engine |
| Typst | `#bibliography("refs.bib", style: "apa")` | Reads BibTeX or Hayagriva YAML |
| Library management | Zotero with Better BibTeX auto-export | Keep-updated export to `refs.bib` |

## Getting metadata right

Never type an entry from memory. Fetch it (needs network; approve if the sandbox blocks it):

```bash
# BibTeX straight from the DOI registry via content negotiation
curl -sLH "Accept: application/x-bibtex" https://doi.org/10.1145/359545.359563
# CSL JSON (for Pandoc / Zotero import)
curl -sLH "Accept: application/vnd.citationstyles.csl+json" https://doi.org/10.1145/359545.359563
# A formatted reference in a given style, to compare against your output
curl -sLH "Accept: text/x-bibliography; style=apa" https://doi.org/10.1145/359545.359563
# Crossref record: venue, dates, update and retraction relations
curl -s https://api.crossref.org/works/10.1145/359545.359563 | jq '.message | {title, "container-title", published, type}'
```

- arXiv papers: use the arXiv "Export BibTeX" output, then check whether a published
  version exists and prefer it (keep `eprint` and `archivePrefix = {arXiv}` fields).
- Software and datasets: cite the version and DOI (Zenodo) or the project's
  `CITATION.cff`; `cffconvert -f bibtex` converts it when installed.
- Web pages: `@online` (biblatex) or `@misc` with `url` and `urldate`; archive important
  pages in the Wayback Machine.

## Cleaning a .bib

1. Run the linter (below) to find duplicate keys, missing required fields, duplicate DOIs
   and titles (often a preprint and its published version).
2. Merge duplicates into one entry; keep the key that the manuscript already uses and
   replace the others in the text with a scripted search-and-replace.
3. Normalise fields: bare DOI (`10.1145/...`, not a URL), full journal names or a
   consistent abbreviation list, page ranges with `--`, four-digit years.
4. Protect capitalisation that styles must not lowercase: `title = {{BERT}: Pre-training of
   Deep Bidirectional Transformers}`. Wrap only the proper nouns and acronyms, not the
   whole title.
5. Encode accents as Unicode with biber; use `{\"u}` style escapes only for legacy BibTeX.

Key convention (pick one, write it in `AGENTS.md`): `authorYEARfirstword`, e.g.
`lamport1978time`. In Zotero with Better BibTeX, set the citation key formula once and pin
keys so edits to metadata never change a cited key.

## Wiring citations

```latex
% biblatex + biber
\usepackage[style=authoryear, backend=biber]{biblatex}
\addbibresource{refs.bib}
... as shown by \textcite{lamport1978time} and others \parencite{a2020, b2021}.
\printbibliography
```

```latex
% natbib + BibTeX (journal templates)
\usepackage{natbib}
... \citet{lamport1978time} ... \citep[p.~3]{a2020}
\bibliographystyle{plainnat}
\bibliography{refs}
```

```bash
latexmk -pdf paper.tex                       # runs biber/bibtex as needed
pandoc paper.md --citeproc --bibliography refs.bib --csl ieee.csl -o paper.docx
quarto render paper.qmd
typst compile paper.typ
```

Markdown citation syntax: `[@lamport1978time]`, `[@a2020; @b2021, p. 3]`, `@a2020 says`
(narrative), `[-@a2020]` (suppress author). CSL style files come from the official CSL
styles repository; store the `.csl` in the repo so builds are reproducible offline.

## Style switches

| Target | LaTeX (biblatex) | Pandoc / Quarto |
|---|---|---|
| APA 7 | `style=apa` (biblatex-apa) | `apa.csl` |
| IEEE | `style=ieee` (biblatex-ieee) | `ieee.csl` |
| Chicago author-date | `style=chicago-authordate` (biblatex-chicago) | `chicago-author-date.csl` |
| Numeric generic | `style=numeric-comp` | any numeric CSL |

Check the journal's author guidelines first: many require a specific `.bst` or CSL file.

## Linting against the manuscript

```bash
python3 scripts/bibtex_check.py refs.bib
python3 scripts/bibtex_check.py refs.bib --cited paper.tex sections/*.tex notes.md
```

Errors (exit 1): duplicate keys, entries missing required fields for their type, keys
cited in the text but absent from the .bib. Warnings: same DOI or title under two keys,
DOI stored as a URL, malformed DOIs, odd years, entries never cited. Fix errors before
building; decide with the user whether to delete uncited entries (a shared library may
need them).

## Gotchas

- Biber and BibTeX caches: after changing backends, delete `.bbl`, `.bcf` and run
  `latexmk -C` before rebuilding, or stale references persist.
- `?` or `[?]` in the PDF means an unresolved key; check the `.blg` log, not just the PDF.
- Zotero auto-export overwrites hand edits to the exported .bib. Fix data in Zotero.
- Mixing BibTeX field names (`journal`, `year`) and biblatex ones (`journaltitle`, `date`)
  works with biber but not the other way around.
- A retracted paper must not be cited as support. Check the publisher page and Crossref
  record for retraction or correction notices before final submission.
- Never fabricate a DOI, page range or volume. Leave a field out rather than guess.
- For writing the paper itself, use `$academic-writing`; for LaTeX build problems beyond
  citations, use `$latex-documents`.

## Verification

- `bibtex_check.py` exits 0 with `--cited` over every manuscript file.
- Build log has no "undefined citations" or "Citation ... undefined" warnings.
- Spot-check five formatted references against the DOI registry's formatted output.
- Switching the style file changes formatting only; citation count stays the same.

## Report template

```markdown
**Bibliography:** refs.bib (142 entries -> 131 after merging 11 duplicates)
**Toolchain:** biblatex + biber, style=apa; build: latexmk -pdf main.tex
**Fixed:** 3 missing booktitle, 7 DOIs normalised, 2 cited keys added from DOI lookup
**Needs author input:** 'smith2019' has no DOI or venue; 4 uncited entries kept
```
