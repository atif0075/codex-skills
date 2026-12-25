---
name: epub-ebooks
description: Builds and validates EPUB 3 ebooks from Markdown, HTML or DOCX with Pandoc or a hand-built package (OPF, nav document, XHTML, CSS), adds cover, metadata and accessibility metadata, and checks them with EPUBCheck plus a bundled offline sanity script. Use when asked to make an ebook, convert a manuscript or docs to EPUB, fix an EPUB rejected by KDP, Apple Books or Kobo, or prepare an accessible EPUB for the European Accessibility Act.
license: MIT
---

# EPUB ebooks

An EPUB is done when EPUBCheck reports zero errors and zero warnings, it opens with a
working table of contents in at least two reading systems, the cover and metadata are
right in a library view, and accessibility metadata describes the book honestly.

## Decide the route

| Source | Route | Notes |
|---|---|---|
| Markdown or a few HTML files | Pandoc (`-t epub3`) | Default; handles nav, OPF, footnotes, math |
| DOCX manuscript | Pandoc from docx, then fix styles | Word styles map to headings only if the author used Heading 1/2 |
| Complex layout, custom semantics, existing EPUB to fix | Hand-built package (below) | Full control over OPF and XHTML |
| Illustrated/children's/comics | Fixed-layout EPUB (`rendition:layout pre-paginated`) | Only when reflow truly cannot work |
| Calibre user wanting format conversion | `ebook-convert in.docx out.epub` | Convenient, but check its output with EPUBCheck too |

Kindle: KDP ingests EPUB directly; do not produce MOBI (no longer accepted for new
titles). Kindle-specific tweaks are rarely needed for reflowable text.

## Workflow

```
- [ ] 1. Gather inputs: manuscript, cover, metadata, rights, ISBN or UUID
- [ ] 2. Clean the source structure (headings, images, footnotes)
- [ ] 3. Build the EPUB
- [ ] 4. Add accessibility metadata and alt text
- [ ] 5. Validate (bundled script, then EPUBCheck)
- [ ] 6. Test in reading systems and report
```

### 1. Inputs

- Title, subtitle, author(s) with sort names, language (BCP 47, e.g. `en-GB`), publisher,
  publication date, description, subjects.
- Identifier: ISBN for retail (`urn:isbn:9781234567897`), otherwise a stable UUID
  (`urn:uuid:...`). Never change it between editions of the same file.
- Cover: JPEG or PNG, about 1600 x 2560 px (1:1.6), RGB, under 5 MB, title legible as a
  thumbnail. Stores add their own cover; do not put a separate "cover page" image inside
  the text as well unless the store asks.

### 2. Clean the source

- One `#` heading per chapter; the split level and the TOC depend on this.
- Images: real files, sensible size (max about 1600 px on the long side), alt text for
  every informative image, empty alt for decorative ones.
- No hard page breaks, tabs or manual numbering; no text in images.
- Footnotes as real footnotes (Markdown `[^1]`), not superscript numbers.

### 3a. Build with Pandoc

```bash
pandoc metadata.yaml front.md ch*.md back.md \
  -f markdown -t epub3 -o book.epub \
  --toc --toc-depth=2 --split-level=1 \
  --css=epub.css --epub-cover-image=cover.jpg \
  --epub-embed-font='fonts/*.woff2'
```

`--split-level` replaced `--epub-chapter-level` in Pandoc 3. Pandoc may not be installed;
installing it needs network and approval.

```yaml
# metadata.yaml
---
title: Field Notes on Shipping Software
subtitle: Essays
creator:
  - role: author
    text: Ana Example
    file-as: Example, Ana
identifier:
  - scheme: ISBN-13
    text: urn:isbn:9781234567897
publisher: Example Press
date: 2026-11-01
lang: en-GB
rights: (c) 2026 Ana Example. All rights reserved.
description: Twelve essays on building and running software teams.
subject: [Software engineering, Management]
---
```

Minimal reading-friendly CSS (never set body font size in px or force colours; reading
systems let users change both):

```css
body { margin: 0; line-height: 1.4; widows: 2; orphans: 2; }
h1 { break-before: page; margin: 2em 0 1em; font-size: 1.6em; }
p { margin: 0; text-indent: 1.2em; }
h1 + p, .noindent { text-indent: 0; }
img { max-width: 100%; height: auto; }
pre, code { white-space: pre-wrap; font-size: 0.85em; }
figure { margin: 1em 0; break-inside: avoid; }
```

### 3b. Hand-built package

Layout and required pieces (EPUB 3.3):

```
book/
├── mimetype                    # exactly "application/epub+zip", no newline
├── META-INF/container.xml      # points to OEBPS/content.opf
└── OEBPS/
    ├── content.opf             # metadata, manifest, spine
    ├── nav.xhtml               # <nav epub:type="toc">, required
    ├── css/book.css
    ├── images/cover.jpg        # manifest item properties="cover-image"
    └── text/ch01.xhtml ...     # XHTML5, well-formed XML
```

Key OPF parts:

```xml
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid" xml:lang="en">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:identifier id="bookid">urn:uuid:7f1c2a10-5b7e-4c1e-9a64-0d1b2c3d4e5f</dc:identifier>
    <dc:title>Field Notes</dc:title>
    <dc:language>en</dc:language>
    <dc:creator>Ana Example</dc:creator>
    <meta property="dcterms:modified">2026-10-28T09:00:00Z</meta>
  </metadata>
  <manifest>
    <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>
    <item id="cover" href="images/cover.jpg" media-type="image/jpeg" properties="cover-image"/>
    <item id="css" href="css/book.css" media-type="text/css"/>
    <item id="ch01" href="text/ch01.xhtml" media-type="application/xhtml+xml"/>
  </manifest>
  <spine>
    <itemref idref="ch01"/>
  </spine>
</package>
```

Package it. Order and compression of `mimetype` matter; build from inside `book/`:

```bash
cd book
rm -f ../book.epub
zip -X0 ../book.epub mimetype            # first entry, stored, no extra fields
zip -Xr9D ../book.epub META-INF OEBPS    # everything else, compressed, no dir entries
```

Never zip the folder from a GUI or with `zip -r book.epub book/`; both put `mimetype` in
the wrong place or compress it.

### 4. Accessibility

The European Accessibility Act applies to ebooks sold in the EU since 28 June 2025.
Target EPUB Accessibility 1.1 with WCAG 2.x AA:

- Language set on the package and on each XHTML `<html lang xml:lang>`.
- Real headings in order, semantic lists and tables, `epub:type` and ARIA roles for
  footnotes, chapters and landmarks.
- Alt text on images; long descriptions for complex charts.
- A page list (`<nav epub:type="page-list">`) when the book has a print edition.
- Metadata in the OPF describing the book honestly:

```xml
<meta property="schema:accessMode">textual</meta>
<meta property="schema:accessMode">visual</meta>
<meta property="schema:accessModeSufficient">textual</meta>
<meta property="schema:accessibilityFeature">structuralNavigation</meta>
<meta property="schema:accessibilityFeature">tableOfContents</meta>
<meta property="schema:accessibilityFeature">alternativeText</meta>
<meta property="schema:accessibilityHazard">none</meta>
<meta property="schema:accessibilitySummary">Reflowable text with full navigation; all images described.</meta>
<meta property="dcterms:conformsTo">EPUB Accessibility 1.1 - WCAG 2.2 Level AA</meta>
```

Only claim `conformsTo` after checking with Ace by DAISY (`npx @daisy/ace book.epub`,
needs network to install).

### 5. Validate

Bundled offline check first (fast, standard library only):

```bash
python3 scripts/epub_check.py book.epub          # exit 1 on errors
python3 scripts/epub_check.py --json book.epub
```

It catches the frequent structural defects: wrong `mimetype` entry, missing required
metadata, missing nav document, broken manifest or spine references, malformed XHTML,
broken internal links and images without alt. Then run the authoritative validator:

```bash
java -jar epubcheck.jar book.epub                 # EPUBCheck 5.x, needs Java
java -jar epubcheck.jar book.epub --json report.json
```

EPUBCheck is a download (network). If it is unavailable, say the book passed the
offline script only and is not yet store-validated.

Common EPUBCheck failures and fixes:

| Message (abridged) | Fix |
|---|---|
| `mimetype` entry missing or not first | Rebuild with the two zip commands above |
| Fragment identifier not defined | Link to an `id` that exists; Pandoc ids change with headings |
| Referenced resource missing from manifest | Add the file to the manifest or remove the reference |
| `dcterms:modified` missing or malformed | `YYYY-MM-DDThh:mm:ssZ`, UTC |
| Non-XHTML markup (`<br>`, `&nbsp;`) | Self-close tags; use `&#160;` (XHTML has no HTML named entities) |
| Remote resource not declared | Embed fonts and images; avoid remote URLs in content |

### 6. Test and report

Open in at least two reading systems available to the user (Apple Books, Thorium, Kobo,
Calibre viewer, Kindle Previewer). Check: TOC links, cover in library view, footnote
pop-ups, image sizing on a phone-width viewport, dark mode (no forced black text on
transparent images), and that the language triggers correct hyphenation.

## Gotchas

- Smart quotes and apostrophes typed as straight quotes look amateurish in ebooks;
  Pandoc's `smart` extension handles Markdown sources.
- Fonts: embed only fonts licensed for ebook embedding; the reader may override them anyway.
- Tables wider than a phone screen become unreadable; simplify or provide as an image
  with full alt text plus a linked data table.
- File names with spaces or non-ASCII characters break some readers; use `ch01.xhtml`.
- Changing the identifier makes stores and readers treat the update as a new book.

## Output

```markdown
## EPUB: field-notes.epub (EPUB 3.3, reflowable, 312 KB)
- Built with Pandoc 3.x from 14 Markdown files; split at level 1; TOC depth 2
- Metadata: ISBN 9781234567897, en-GB, cover 1600x2560
- Accessibility: alt text on 9/9 images, schema.org metadata, Ace: 0 violations
- Validation: epub_check.py 0 errors; EPUBCheck 5.x 0 errors, 0 warnings
- Tested: Apple Books (macOS), Thorium; TOC and footnotes work
```
