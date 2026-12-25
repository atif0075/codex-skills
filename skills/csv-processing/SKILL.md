---
name: csv-processing
description: Profiles, cleans, splits, deduplicates and converts large or messy CSV and TSV files with DuckDB, polars, pandas and the Python csv module - detects encoding, delimiter and ragged rows, keeps leading-zero IDs intact, parses locale numbers and dates explicitly, and streams files bigger than memory to Parquet, JSON Lines or chunks. Use when the user hands over a CSV that will not load, is too big for Excel or pandas, needs cleaning before import, or must be split, merged or converted.
license: MIT
---

# CSV processing

Done well means: the file was profiled before it was transformed, no values were
silently changed (IDs keep leading zeros, 18-digit numbers keep every digit, dates keep
their meaning), every rejected row is accounted for, and output row counts reconcile with
input row counts.

## Workflow

```
- [ ] 1. Profile: python3 scripts/csv_profile.py data.csv
- [ ] 2. Decide types explicitly (IDs/ZIPs as text, money as decimal, dates with a format)
- [ ] 3. Pick the engine by size (table below)
- [ ] 4. Transform with rejects captured, never dropped silently
- [ ] 5. Write output; reconcile counts and one numeric total
- [ ] 6. Report what changed, what was rejected and why
```

`scripts/csv_profile.py` is standard-library only (works with the network off). It reports
encoding, delimiter, line endings, per-column type, nulls, distinct counts and sample
values, and flags ragged rows, duplicate headers, leading zeros, >15-digit integers,
decimal commas, ambiguous slash dates and formula-injection text. It exits 1 on structural
problems. Add `--limit 200000` for a quick look at huge files.

## Pick the engine

| Size / need | Engine | Why |
|---|---|---|
| Under ~1 GB, already a pandas project | pandas with explicit `dtype` | Familiar; fine at this size |
| Any size, SQL-shaped work (filter, join, group, dedupe) | DuckDB | Streams from disk, parallel, great CSV sniffer, rejects table |
| Any size, dataframe-style pipelines | polars `scan_csv` (lazy) | Streaming engine, low memory |
| No dependencies allowed, simple row logic | `csv` module, streaming | Always available |
| One-off shell inspection | `qsv`, `mlr` (Miller), `csvkit` if installed | Fast CLI; check availability first |

Read `AGENTS.md` for the project's stack. Installing DuckDB or polars needs network; ask
for approval in a sandbox, or fall back to the `csv` module.

## Reading correctly

```python
import pandas as pd

df = pd.read_csv(
    "orders.csv",
    sep=";",
    encoding="utf-8-sig",             # strips an Excel BOM if present
    dtype={"order_id": "string", "zip": "string", "sku": "string"},
    decimal=",", thousands=".",       # only when the profile showed locale numbers
    na_values=["", "NA", "n/a"], keep_default_na=False,
    parse_dates=["order_date"], date_format="%d.%m.%Y",
)
```

```sql
-- DuckDB: explicit options, rejects captured instead of failing or dropping
CREATE TABLE orders AS
SELECT * FROM read_csv('orders.csv',
    delim = ';', header = true, decimal_separator = ',', thousands = '.',
    dateformat = '%d.%m.%Y', nullstr = ['', 'NA'],
    types = {'order_id': 'VARCHAR', 'zip': 'VARCHAR', 'net': 'DECIMAL(18,2)'},
    store_rejects = true);

SELECT line, column_name, error_type, csv_line FROM reject_errors LIMIT 20;
```

```python
import polars as pl

lf = pl.scan_csv("orders.csv", separator=";", schema_overrides={"zip": pl.String},
                 infer_schema_length=50_000, null_values=["", "NA"])
(lf.filter(pl.col("status") == "shipped")
   .group_by("region").agg(pl.col("net").sum())
   .collect(engine="streaming"))
```

Rules:

- Read identifier-like columns as strings: order IDs, ZIP/postcodes, phone numbers, SKUs,
  account numbers. Numeric inference drops leading zeros and rounds long digits.
- Money: parse to `Decimal` or integer cents; do not sum floats for anything that must
  reconcile to the cent. DuckDB: `DECIMAL(18,2)`.
- Dates: pass a format. `03/04/2025` is March or April depending on the source; ask if the
  profile flags it and nothing else disambiguates (a day value above 12 settles it).
- Mixed-type column warning in pandas (`DtypeWarning`) means inference differed between
  chunks: set the dtype explicitly instead of `low_memory=False`.

## Cleaning recipe

```python
import re

def snake(name: str) -> str:
    name = re.sub(r"[^0-9a-zA-Z]+", "_", name.strip()).strip("_").lower()
    return name or "unnamed"

df.columns = [snake(c) for c in df.columns]
text_cols = df.select_dtypes(include=["string", "object"]).columns
df[text_cols] = df[text_cols].apply(lambda s: s.str.strip().str.replace(" ", " ", regex=False))
before = len(df)
df = df.drop_duplicates(subset=["order_id"], keep="last")
print(f"dedupe removed {before - len(df)} rows")
```

Keep a raw copy; write the cleaned file to a new path. Log every rule applied with the
number of rows it touched.

## Splitting and converting

Stream; never load a 20 GB file to split it.

```python
import csv
from pathlib import Path

def split_csv(src: str, rows_per_file: int, out_dir: str = "parts",
              delimiter: str = ",", encoding: str = "utf-8-sig") -> int:
    Path(out_dir).mkdir(exist_ok=True)
    with open(src, newline="", encoding=encoding) as fh:
        reader = csv.reader(fh, delimiter=delimiter)
        header = next(reader)
        part, out, writer, n = 0, None, None, 0
        for n, row in enumerate(reader):
            if n % rows_per_file == 0:
                if out:
                    out.close()
                part += 1
                out = open(Path(out_dir) / f"part-{part:04d}.csv", "w", newline="", encoding="utf-8")
                writer = csv.writer(out, delimiter=delimiter)
                writer.writerow(header)
            writer.writerow(row)
        if out:
            out.close()
    return part
```

This counts records, not lines, so quoted fields with embedded newlines stay intact
(`split -l` and `wc -l` get those wrong).

```sql
-- DuckDB conversions
COPY (FROM read_csv('orders.csv')) TO 'orders.parquet' (FORMAT parquet, COMPRESSION zstd);
COPY (FROM read_csv('orders.csv')) TO 'by_region' (FORMAT parquet, PARTITION_BY (region));
COPY (FROM read_csv('orders.csv')) TO 'orders.jsonl' (FORMAT json);
COPY (SELECT * FROM orders WHERE region = 'EU') TO 'eu.csv' (HEADER, DELIMITER ',');
```

Converting to Excel: max 1,048,576 rows per sheet; for anything formatted, use
`$xlsx-spreadsheets`.

## Writing CSV for other people

- Encoding: `utf-8` for systems; `utf-8-sig` (BOM) when the consumer is Excel on Windows,
  otherwise accented characters show as mojibake.
- Always `newline=""` with the `csv` module, or Windows output gets blank lines between rows.
- Quote minimally (`csv.QUOTE_MINIMAL`) and never hand-join with `","`.
- Values starting with `=`, `+`, `-`, `@` from user input can execute as formulas when
  opened in a spreadsheet. For exports meant for spreadsheets, prefix such text with a
  single quote or a leading space, and document it.
- Excel will still reformat IDs and dates on open. If the user must open it in Excel and
  keep IDs, deliver `.xlsx` with text-typed columns instead.

## Gotchas

- `cp1252` versus `latin-1`: Windows exports with curly quotes or the euro sign are cp1252;
  decoding as latin-1 "works" but produces wrong characters.
- A trailing delimiter on every line creates an empty extra column; drop it after checking
  it is empty for all rows.
- Header repeated mid-file (concatenated exports): filter rows equal to the header.
- Huge single fields (embedded JSON, base64) exceed the `csv` module's default field limit;
  raise it with `csv.field_size_limit`.
- Sorting or deduplicating a file bigger than memory: use DuckDB or polars, not pandas.

## Verification

- Input data rows = output rows + rejected rows + documented removals (dedupe, filters).
- One numeric column's total matches between input and output (use Decimal or DuckDB).
- Re-run `csv_profile.py` on the output: no ragged rows, ID columns still have their leading
  zeros, types as intended.
- For splits: sum of part row counts equals the source count, and every part has the header.

## Report

```markdown
**Input:** orders.csv - cp1252, ';' delimited, 2,418,331 data rows, 14 columns
**Output:** orders.parquet (zstd) + rejects.csv (37 rows: wrong field count)
**Types:** order_id, zip as text; net as DECIMAL(18,2); order_date parsed as %d.%m.%Y
**Cleaning:** trimmed whitespace (61,204 cells), removed 912 duplicate order_ids (kept latest)
**Reconciled:** 2,418,331 = 2,417,382 + 37 + 912; sum(net) 18,204,551.20 both sides
```
