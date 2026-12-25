---
name: file-organization
description: Organizes, bulk-renames and deduplicates large folders of files safely - inventory first, a reviewable rename/move plan as CSV, collision and case-sensitivity checks, an undo log, content-hash duplicate detection, and EXIF-date sorting of photos with exiftool. Ships two stdlib Python scripts for duplicate reports and applying plans. Use when asked to clean up Downloads, rename hundreds of files to a pattern, sort photos into year/month folders, find duplicate files, or restructure a shared drive without losing anything.
license: MIT
---

# File organization

Done well means: nothing is lost or overwritten, every change was visible in a plan the
user approved before it ran, the batch can be undone from a log, and the final structure
follows one rule the user can state in a sentence.

## Hard rules

- Never delete. Move duplicates and junk into a quarantine folder (`_to_review/`) or the
  OS trash; actual deletion is the user's decision, made after they have looked.
- Never overwrite. A collision stops the plan; it does not get a silent `(1)` suffix
  unless the user chose that policy.
- Plan, show, then apply. The plan is a file (CSV) the user can open and edit.
- Work on a copy or after a backup when the folder is irreplaceable (photo libraries,
  client documents). Ask whether one exists.
- Leave managed libraries alone: Photos/Lightroom catalogues, iCloud/Dropbox placeholder
  files, git repositories, application bundles. Moving files inside them breaks the app.

## Workflow

```
- [ ] 1. Inventory: counts, sizes, extensions, depth, oldest/newest
- [ ] 2. Agree the target rule with the user (by type? by date? by project?)
- [ ] 3. Generate plan.csv (src,dst) with a script; no changes yet
- [ ] 4. Validate: missing sources, collisions, case-only renames, path length
- [ ] 5. User reviews plan.csv (show the first 30 rows and the counts per folder)
- [ ] 6. Apply with an undo log; report moved / failed
- [ ] 7. Verify file count and total bytes are unchanged
```

## Inventory

```bash
find "$DIR" -type f | wc -l
du -sh "$DIR"
find "$DIR" -type f -name '*.*' | sed 's/.*\.//' | tr 'A-Z' 'a-z' | sort | uniq -c | sort -rn | head -20
find "$DIR" -type f -size +500M -exec ls -lh {} +        # surprises worth asking about
```

Record the file count and total bytes now; step 7 compares against them.

## Choosing the structure

| Content | Rule that holds up |
|---|---|
| Photos and videos | `YYYY/YYYY-MM/` from capture date (EXIF), not file mtime |
| Invoices, statements | `YYYY/` + name `YYYY-MM-DD_vendor_amount.pdf` |
| Project documents | `project/` then the project's own subfolders; at most 3 levels |
| Downloads dump | By type into `Documents/ Images/ Archives/ Installers/`, plus `_to_review/` |
| Mixed archive | Ask; do not invent a taxonomy the user will not maintain |

Filename conventions: ISO dates first (`2026-03-14`) so names sort chronologically,
lowercase or consistent case, hyphens or underscores instead of spaces when the files go
to scripts or the web, no characters illegal on Windows (`<>:"/\|?*`) if files are shared
across platforms.

## Generating a plan

```python
import csv, re
from pathlib import Path

root = Path("~/Downloads").expanduser()
buckets = {"pdf": "Documents", "docx": "Documents", "jpg": "Images", "png": "Images",
           "heic": "Images", "zip": "Archives", "dmg": "Installers", "pkg": "Installers"}
rows = []
for f in sorted(p for p in root.iterdir() if p.is_file() and not p.name.startswith(".")):
    folder = buckets.get(f.suffix.lower().lstrip("."), "_to_review")
    name = re.sub(r"\s+", "-", f.stem.strip()) + f.suffix.lower()
    rows.append({"src": str(f), "dst": str(root / folder / name)})
with open("plan.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=["src", "dst"]); w.writeheader(); w.writerows(rows)
print(len(rows), "rows written to plan.csv")
```

## Applying a plan (bundled script)

```bash
python3 scripts/apply_plan.py plan.csv            # validate + dry run, changes nothing
python3 scripts/apply_plan.py plan.csv --apply    # moves; writes plan.csv.undo.csv
python3 scripts/apply_plan.py plan.csv.undo.csv --apply   # reverse the batch
```

It refuses the whole plan (exit 2) on a missing source, an existing target, two sources
mapping to one target, or a target that is also a source; it handles case-only renames on
case-insensitive volumes with a two-step rename. Only run `--apply` after the user has
approved the dry-run output.

## Duplicates (bundled script)

```bash
python3 scripts/find_duplicates.py ~/Pictures ~/Desktop --min-size 4096 --csv dupes.csv
```

Read-only. It narrows by size, then a 64 KiB head hash, then full SHA-256, skips symlinks
and hard links, and writes every group to CSV (exit 1 when duplicates exist). Then decide
which copy to keep per group with a stated rule, for example: keep the copy inside the
organised tree, else the oldest mtime, else the shortest path. Turn the losers into a plan
that moves them to `_to_review/duplicates/` and apply it with `apply_plan.py`.

Same name is not same content, and same content can have different names; only hashes
decide. Near-duplicate photos (resized, re-encoded) need perceptual hashing, which is a
separate, explicitly approved step.

Alternatives when installed: `jdupes -r -S DIR` or `rmlint DIR` (rmlint writes a
removal script you must review; never run it unread).

## Photos by capture date with exiftool

```bash
# Dry run: print the new names without moving anything
exiftool -r -d '%Y/%Y-%m/%Y-%m-%d_%H%M%S%%-c.%%e' '-TestName<DateTimeOriginal' ./inbox

# Apply into a separate tree (exiftool never overwrites; %-c adds -1, -2 on clashes)
exiftool -r -o . -d './sorted/%Y/%Y-%m/%Y-%m-%d_%H%M%S%%-c.%%e' \
  '-FileName<CreateDate' '-FileName<DateTimeOriginal' ./inbox
```

Later assignments win, so `DateTimeOriginal` overrides `CreateDate` where present. Files
with neither tag stay where they are; list them with
`exiftool -r -if 'not $DateTimeOriginal and not $CreateDate' -p '$Directory/$FileName' ./inbox`.
`-o .` copies instead of moving; keep it until the result is verified. WhatsApp and
screenshot images often lack EXIF dates; fall back to a date in the filename, then mtime,
and say which rule each file used.

## Gotchas

- macOS (APFS default) and Windows are case-insensitive: `Report.pdf` and `report.pdf`
  collide, and a case-only rename needs a temporary name.
- macOS can store names in decomposed Unicode (NFD); compare names after
  `unicodedata.normalize("NFC", ...)` or accents look like different files.
- Cloud-synced folders may hold online-only placeholders; hashing them forces a download
  of everything. Check before running duplicate scans on Dropbox, OneDrive or iCloud.
- Moving files between volumes is a copy plus delete; verify the copy before trusting it.
- Windows paths over 260 characters fail in many tools; keep new trees shallow.
- In a Codex sandbox, folders outside the workspace (Downloads, Pictures) may need the
  user to grant access; ask rather than widening permissions yourself.

## Verification

```bash
find "$DIR" -type f | wc -l          # equals the inventory count (plus quarantine)
du -s "$DIR"                         # total bytes unchanged within rounding
```

- Undo log row count equals moves reported.
- Spot-open five moved files from different folders.
- Duplicate quarantine: rerun `find_duplicates.py` on the organised tree; groups that
  remain are expected (for example, deliberate copies) or the plan missed them.

## Report

```markdown
**Folder:** ~/Downloads (2,314 files, 18.2 GB before and after)
**Rule:** by type into Documents/Images/Archives/Installers; unknown types to _to_review/
**Moved:** 2,301 (13 skipped: in use or permission denied, listed in failed.txt)
**Duplicates:** 412 copies (6.1 GB) moved to _to_review/duplicates/, nothing deleted
**Undo:** `python3 scripts/apply_plan.py plan.csv.undo.csv --apply`
```
