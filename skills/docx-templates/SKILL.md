---
name: docx-templates
description: Builds templated Word generation where non-developers own the .docx layout and code supplies data, using docxtpl (Jinja2 tags, paragraph and table-row loops, RichText, InlineImage, subdocuments) in Python or docxtemplater (PizZip, loops, conditions) in Node, with template linting and render tests. Use when asked to generate contracts, quotes, reports or certificates from a Word template, fill {{placeholders}} in a .docx, fix tags that Word split or broke, or add loops and conditionals to a Word template.
license: MIT
---

# Word templates (docxtpl, docxtemplater)

Done well means the template stays editable by the business owner in Word, every tag in
it is known to the code, rendering fails loudly on missing data instead of printing
blanks, and a render test with realistic data protects the template from future edits.

## Pick the engine

| Situation | Engine |
|---|---|
| Python service or script | docxtpl (`pip install docxtpl`, Jinja2 syntax) |
| Node/TypeScript service or browser | docxtemplater + PizZip (`npm i docxtemplater pizzip`) |
| Template already uses Word MERGEFIELDs from Mailings | Keep them; see mail-merge |
| Document is built entirely from code, no designer-owned layout | python-docx or docx.js: see docx-documents |

Images in docxtemplater need the paid image module or an open-source alternative; in
docxtpl `InlineImage` is built in. Installing either needs network.

## Workflow

```
- [ ] 1. Read AGENTS.md and the existing template; list every tag
- [ ] 2. Define the data contract (schema + sample JSON)
- [ ] 3. Fix or author tags in the template
- [ ] 4. Render with strict undefined handling
- [ ] 5. Render tests: sample data + edge cases, converted to PDF for review
- [ ] 6. Document the tag vocabulary for template owners
```

### 1. Inventory tags

```python
from docxtpl import DocxTemplate
tpl = DocxTemplate("templates/quote.docx")
print(sorted(tpl.get_undeclared_template_variables()))
```

Also grep the raw XML; tags split across runs show up as fragments:

```bash
unzip -p templates/quote.docx word/document.xml | grep -o '{[^}]*' | head -50
unzip -Z1 templates/quote.docx | grep -E 'header|footer'   # tags there are rendered too
```

### 2. Data contract

Write the context shape down and validate data before rendering (Pydantic, JSON Schema
or zod). Format numbers, dates and currencies in code; templates only place strings.

```json
{
  "quote_no": "Q-2026-0142",
  "issued": "28 October 2026",
  "customer": { "name": "Smith & Sons Ltd", "address_lines": ["1 High St", "Leeds LS1 1AA"] },
  "items": [{ "sku": "SV-01", "desc": "Annual support", "qty": "1", "total": "4,800.00" }],
  "vat_applies": true,
  "grand_total": "5,760.00"
}
```

### 3. Tag syntax (docxtpl)

| Goal | Tag | Notes |
|---|---|---|
| Value | `{{ customer.name }}` | Escaped when `autoescape=True` |
| Conditional paragraph | `{%p if vat_applies %}` ... `{%p endif %}` | Each `{%p %}` tag on its own paragraph; that paragraph is removed |
| Loop paragraphs | `{%p for line in customer.address_lines %}` `{{ line }}` `{%p endfor %}` | |
| Loop table rows | `{%tr for it in items %}` in its own row, row with `{{ it.desc }}`, `{%tr endfor %}` row | Tag rows are removed; the middle row repeats |
| Loop table columns | `{%tc for c in cols %}` ... `{%tc endfor %}` | |
| Inside one run | `{%r if urgent %}URGENT{%r endif %}` | Keeps run formatting |
| Rich text | `{{r note }}` with `RichText(...)` in context | Note the `r` |
| Image | `{{ logo }}` with `InlineImage(tpl, "logo.png", width=Mm(30))` | |
| Line breaks in a value | `Listing("a\nb")` or `RichText` with `\n` | Plain `\n` in a string is ignored by Word |

```python
from docxtpl import DocxTemplate, InlineImage, RichText
from docx.shared import Mm
from jinja2 import StrictUndefined, Environment

tpl = DocxTemplate("templates/quote.docx")
ctx = load_context()                                      # validated dict
ctx["logo"] = InlineImage(tpl, "assets/logo.png", width=Mm(30))
ctx["note"] = RichText("Prices valid for 30 days.", italic=True)

env = Environment(undefined=StrictUndefined, autoescape=True)   # missing keys raise
tpl.render(ctx, jinja_env=env, autoescape=True)
tpl.save("out/Q-2026-0142.docx")
```

`autoescape=True` is required whenever data can contain `&`, `<` or `>`; without it a
company called "Smith & Sons" produces a document Word refuses to open.

Subdocuments (a block built in code and inserted whole; needs the optional
`docxcompose` package, `pip install "docxtpl[subdoc]"`):

```python
sd = tpl.new_subdoc()
sd.add_paragraph("Terms differ for this customer:")
ctx["custom_terms"] = sd          # template: {{p custom_terms }}
```

### 3b. docxtemplater (Node)

```js
import fs from "node:fs";
import PizZip from "pizzip";
import Docxtemplater from "docxtemplater";

const zip = new PizZip(fs.readFileSync("templates/quote.docx"));
const doc = new Docxtemplater(zip, {
  paragraphLoop: true,          // loops spanning whole paragraphs don't leave empty lines
  linebreaks: true,             // "\n" in values becomes a Word line break
  nullGetter(part) {            // fail on missing data instead of printing "undefined"
    if (!part.module) throw new Error(`Missing value for tag {${part.value}}`);
    return "";
  },
});
try {
  doc.render(data);
} catch (err) {
  for (const e of err.properties?.errors ?? [err]) console.error(e.properties?.explanation ?? e.message);
  throw err;
}
fs.writeFileSync("out/quote.docx", doc.getZip().generate({ type: "nodebuffer", compression: "DEFLATE" }));
```

docxtemplater syntax: `{name}`, loops and truthy sections `{#items}...{/items}`,
inverted `{^items}No items{/items}`, raw OOXML `{@rawXml}` (dangerous with user data).
Table-row loops work by placing `{#items}` in the first cell and `{/items}` in the last
cell of the same row. The delimiters can be changed with the `delimiters` option if the
document legitimately contains braces.

### Fixing tags Word broke

Word splits text into runs when it was typed with spell-check, autocorrect, revision
tracking or mixed formatting, giving XML like `{{ cust</w:t></w:r><w:r><w:t>omer }}`.
docxtpl and docxtemplater repair many cases, but not all. Fix order:

1. In Word, select the whole tag, cut, and paste back as plain text (Ctrl+Shift+V), or
   retype it in one go with proofing disabled for that text.
2. Replace curly quotes inside tags: `{% if status == “paid” %}` must use straight quotes.
   Turn off "straight quotes with smart quotes" in AutoCorrect while editing templates.
3. Accept all tracked changes in the template; revisions split runs.
4. Keep formatting uniform across the whole tag (one font, size, colour).

Reject templates that still fail; do not "fix" them by regex on the XML each render.

### 5. Render tests

Keep fixtures next to the template and test in CI:

```python
import subprocess, zipfile, re
from pathlib import Path

CASES = ["minimal.json", "typical.json", "long_names.json", "many_items.json", "special_chars.json"]

def test_quote_template(tmp_path):
    for case in CASES:
        out = tmp_path / f"{case}.docx"
        render("templates/quote.docx", load(f"tests/fixtures/{case}"), out)
        xml = zipfile.ZipFile(out).read("word/document.xml").decode()
        assert not re.search(r"\{\{|\{%|\}\}|%\}", xml), f"unrendered tag in {case}"
        assert "None" not in xml and "undefined" not in xml
```

For visual review, convert renders to PDF in one LibreOffice call and look at the pages:
`soffice --headless --convert-to pdf --outdir out/pdf out/*.docx`.

Edge cases worth a fixture: empty lists (does the table header still make sense?), very
long names (wrapping in table cells), `&`, `<`, quotes and emoji in values, right-to-left
text if the business has such customers, 100+ rows (page breaks, repeating header row:
set "Repeat as header row" on the template's header row in Word).

### 6. Document the vocabulary

Give template owners a one-page reference: every tag, its meaning, sample value, and
which tags may be deleted safely. Store it next to the template and update it whenever
the data contract changes.

## Gotchas

- `{%p %}` and `{%tr %}` tags must be alone in their paragraph or row; other text there
  is deleted with the tag.
- A Jinja error message points at XML, not the Word page; search the error's tag name in
  `word/document.xml` to locate it.
- Headers, footers and footnotes are templated too; tags there need the same care.
- Fields like TOC and page numbers are not updated by rendering; set "update fields on
  open" or convert via LibreOffice, which recalculates them.
- Do not hand untrusted users the ability to upload templates: Jinja in docxtpl executes
  expressions; use a sandboxed environment (`jinja2.sandbox.SandboxedEnvironment`) if
  they must.

## Output

```markdown
## Template: templates/quote.docx
- Engine: docxtpl, StrictUndefined, autoescape on
- Tags (11): quote_no, issued, customer.name, customer.address_lines[], items[] (sku, desc,
  qty, total), vat_applies, grand_total, logo, note
- Fixed: 3 split tags, 2 curly-quote conditions
- Tests: 5 fixtures render, no leftover tags; PDFs reviewed for long-name and 120-row cases
```
