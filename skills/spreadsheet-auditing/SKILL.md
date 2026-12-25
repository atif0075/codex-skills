---
name: spreadsheet-auditing
description: "Audits Excel workbooks (.xlsx, .xlsm) for formula errors, #REF! and broken references, inconsistent formulas, hard-coded constants, approximate-match lookups, ranges that miss data, external links, hidden sheets and numbers stored as text, using a bundled standard-library scanner plus openpyxl and LibreOffice recalculation, and writes a findings report with severity and fixes. Use when asked to check a financial model or spreadsheet for mistakes, review a workbook before it is shared, find why totals look wrong, or clean up broken links and errors."
license: MIT
---

# Spreadsheet auditing

An audit is done when every finding has a cell address, a severity, evidence and a
proposed fix; totals have been reconciled independently; and the user knows which issues
were found mechanically and which parts of the logic were not reviewed. Never change the
workbook under audit; fixes go into a copy, only after the user agrees.

## Severity scale

| Severity | Meaning | Examples |
|---|---|---|
| Critical | Output numbers are wrong or can silently become wrong | `#REF!`, a SUM that misses rows, approximate VLOOKUP on unsorted keys, wrong sign |
| High | Correct today, breaks on the next change | Hard-coded numbers in formulas, inconsistent formula in a block, external links |
| Medium | Hurts review and maintenance | Hidden sheets with live logic, volatile functions, merged cells in data ranges |
| Low | Hygiene | Inconsistent number formats, unused names, missing labels |

## Workflow

```
- [ ] 1. Map the workbook (sheets, inputs, calculations, outputs, links)
- [ ] 2. Run the static scanner
- [ ] 3. Recalculate and compare cached values
- [ ] 4. Review logic by hand where the scanner cannot see
- [ ] 5. Reconcile key outputs independently
- [ ] 6. Write the findings report; fix only on request, in a copy
```

### 1. Map the workbook

Ask what the workbook is for and which outputs matter (the "answer cells"). Then list:

- Sheets, their visibility (`hidden`, `veryHidden`), and their role: input,
  calculation, output, lookup data, scratch.
- Defined names and tables, data validation lists, external links, macros (`.xlsm`
  contains `xl/vbaProject.bin`; do not run macros, inspect only).
- Where inputs live. Good models keep inputs in one place with a distinct style; scattered
  inputs are themselves a finding.

### 2. Static scan (bundled, standard library only)

```bash
python3 scripts/xlsx_audit.py model.xlsx                 # text report, 10 example cells per finding
python3 scripts/xlsx_audit.py --limit 100 model.xlsx     # more examples
python3 scripts/xlsx_audit.py --json model.xlsx > audit.json
python3 scripts/xlsx_audit.py --strict model.xlsx        # CI gate: warnings fail too
```

It reads the XML directly, so it works offline on files openpyxl cannot load, and reports:

- Errors: cached error values (`#REF!`, `#DIV/0!`, `#N/A`, `#VALUE!`, `#NAME?`,
  `#SPILL!`), `#REF!` inside formulas or defined names, external workbook links.
- Warnings: formulas that differ from both neighbours in their row or column (R1C1
  comparison, shared formulas resolved), constants in formula arithmetic (`*1.2`, `+500`),
  VLOOKUP/HLOOKUP with a missing or `TRUE` fourth argument, numbers stored as text,
  formulas without cached values, manual calculation mode.
- Info: hidden sheets, volatile functions (`INDIRECT`, `OFFSET`, `TODAY`, `NOW`, `RAND`).

Exit code 1 means errors were found. Treat every warning as a lead to confirm, not a
verdict: a constant like `/12` for months may be acceptable if documented.

### 3. Recalculate

Cached values are whatever the last application computed. A file written by a script
(openpyxl, pandas) has formulas with no cached values at all; the scanner flags them.
Recalculate in a copy with LibreOffice, then compare:

```bash
mkdir -p recalc
soffice --headless --calc --convert-to xlsx --outdir recalc model.xlsx
```

LibreOffice recalculates on load depending on its settings; if values did not change
where they should, note that the recalculation is unverified. Then compare cached values
cell by cell:

```python
from openpyxl import load_workbook
a = load_workbook("model.xlsx", data_only=True)          # cached values
b = load_workbook("recalc/model.xlsx", data_only=True)   # recalculated values
for ws in a.worksheets:
    for row in ws.iter_rows():
        for c in row:
            v2 = b[ws.title][c.coordinate].value
            if isinstance(c.value, (int, float)) and isinstance(v2, (int, float)):
                if abs(c.value - v2) > 1e-6 * max(1, abs(c.value)):
                    print(ws.title, c.coordinate, c.value, v2)
            elif c.value != v2:
                print(ws.title, c.coordinate, repr(c.value), repr(v2))
```

Differences point at stale values, manual calc mode, functions LibreOffice evaluates
differently, or volatile functions. Investigate the first, ignore expected volatile ones.
LibreOffice must be installed; installing it needs network and approval.

### 4. Manual logic review

What no scanner catches; check each against the answer cells' precedents:

- **Range coverage:** `SUM(D2:D99)` while data runs to row 140. Compare each aggregate's
  range end with the last used row of that column (`ws.max_row` and the actual last
  non-empty cell). Prefer whole tables or structured references.
- **Lookups:** exact match (`FALSE`/`0`, or `XLOOKUP` default) on IDs; approximate match
  only on sorted bands (tax brackets) and documented as such. Check for `IFERROR` wrapped
  around lookups that hides missing keys.
- **Signs and units:** costs negative or positive consistently, percentages as 0.05 vs 5,
  thousands vs units, currencies mixed in one column.
- **Time logic:** period columns aligned (a formula in March referencing February's
  column by accident), growth applied from the right base year, leap years and day counts.
- **Double counting:** subtotals included in grand totals (`SUM` over a block that
  contains its own subtotal rows).
- **Circular references:** intentional iterations should be documented and bounded; check
  whether iterative calculation is enabled (`<calcPr iterate="1">` in workbook.xml).
- **Hidden logic:** hidden rows/columns or white-on-white cells inside calculation blocks.
- **Overrides:** a formula row with one typed number in the middle (the scanner reports
  it as an inconsistency or a missing formula; confirm it is not intentional).

Use openpyxl (formulas mode, `load_workbook(path)`) to trace precedents of an answer cell:
parse its formula, follow references, and print the chain with values from the
`data_only=True` load. Read the chain like a reviewer: does each step mean what its label says?

### 5. Reconcile independently

Recompute two or three key outputs outside the workbook (pandas or plain Python over
the input data) and compare with the workbook's answer cells. A model that cannot be
reconciled is not signed off, regardless of how clean the scan is.

### 6. Report, and fix only on request

Fixes, when asked: work on a copy (`model.audited.xlsx`), keep the original untouched,
change one issue at a time, and record before and after values of the answer cells.
Writing with openpyxl drops cached values, charts' cached data and some features
(pivot caches survive poorly, form controls and certain conditional formats can be lost);
warn the user, or make the edits in Excel/LibreOffice when fidelity matters.

## Gotchas

- `data_only=True` returns `None` for formulas in files never opened by a calculating app.
- openpyxl does not evaluate formulas; never claim "the totals are correct" from it alone.
- Excel stores `_xlfn.` prefixes for newer functions (`_xlfn.XLOOKUP`); older readers show
  them as `#NAME?`.
- Dynamic arrays spill; a `#SPILL!` error means something sits in the spill range.
- Dates are serial numbers; a date column formatted as General looks like numbers in the 45000s.
- Defined names scoped to a sheet can shadow workbook-level names with the same name.
- External links may point to files on someone's laptop; values are stale copies.

## Output: findings report

```markdown
## Spreadsheet audit: pricing-model-v7.xlsx (audited copy, original untouched)
Scope: sheets Inputs, Calc, Summary; answer cells Summary!C4:C9. Macros present, not run.

| # | Severity | Cell(s) | Finding | Evidence | Proposed fix |
|---|---|---|---|---|---|
| 1 | Critical | Calc!F2:F140 -> Summary!C5 | SUM stops at row 99; rows 100-140 excluded | Data ends at row 140; total understated by 182,400 | Sum the whole table column |
| 2 | Critical | Calc!H12 | VLOOKUP approximate match on unsorted SKU list | 4th argument omitted | Use XLOOKUP or FALSE |
| 3 | High | Calc!D45 | Formula differs from neighbours (`*1.2` uplift) | Scanner + manual check | Move 1.2 to an input cell |

Recalculation: LibreOffice copy matched cached values except volatile TODAY() cells.
Reconciliation: Summary!C4 matches independent pandas total (1,204,330.00).
Not reviewed: VBA module, chart sources.
```
