#!/usr/bin/env python3
"""Audit an .xlsx/.xlsm workbook using only the standard library.

Reports per sheet: used range, cell count, formulas, formulas with no cached value
(never calculated, e.g. written by openpyxl), error values (#REF!, #DIV/0!, #N/A,
#NAME?, #VALUE!, #NUM!, #NULL!, #SPILL!, #CALC!), and text cells that start with
= + - @ (possible formula/CSV injection from user data). Also lists defined names
pointing at #REF! and external workbook links.

Usage:
    python3 xlsx_audit.py book.xlsx                  # report, exit 1 on error values
    python3 xlsx_audit.py book.xlsx --require-cached # also fail if any formula lacks a cached value
    python3 xlsx_audit.py book.xlsx --max-list 50    # list up to 50 offending cells per category

Exit codes: 0 clean, 1 problems found, 2 unreadable file.
"""
from __future__ import annotations

import posixpath
import sys
import zipfile
from xml.etree import ElementTree as ET

NS_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_PKG_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
M = f"{{{NS_MAIN}}}"
ERRORS = {"#REF!", "#DIV/0!", "#N/A", "#NAME?", "#VALUE!", "#NUM!", "#NULL!", "#SPILL!", "#CALC!", "#GETTING_DATA"}
RISKY_PREFIX = ("=", "+", "-", "@")


def shared_strings(z: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in z.namelist():
        return []
    out = []
    for _, el in ET.iterparse(z.open("xl/sharedStrings.xml")):
        if el.tag == f"{M}si":
            out.append("".join(t.text or "" for t in el.iter(f"{M}t")))
            el.clear()
    return out


def sheet_paths(z: zipfile.ZipFile) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    target = {r.get("Id"): r.get("Target") for r in rels.findall(f"{{{NS_PKG_REL}}}Relationship")}
    sheets = []
    for s in wb.iter(f"{M}sheet"):
        rid = s.get(f"{{{NS_REL}}}id")
        t = target.get(rid, "")
        path = t.lstrip("/") if t.startswith("/") else posixpath.normpath(posixpath.join("xl", t))
        sheets.append((s.get("name"), path))
    names = [(d.get("name"), d.text or "") for d in wb.iter(f"{M}definedName")]
    return sheets, names


def audit_sheet(z: zipfile.ZipFile, path: str, sst: list[str], limit: int) -> dict:
    res = {"dim": "?", "cells": 0, "formulas": 0, "uncached": [], "errors": [], "risky": []}
    for _, el in ET.iterparse(z.open(path)):
        if el.tag == f"{M}dimension":
            res["dim"] = el.get("ref", "?")
        elif el.tag == f"{M}c":
            res["cells"] += 1
            ref, typ = el.get("r", "?"), el.get("t", "n")
            f = el.find(f"{M}f")
            v = el.find(f"{M}v")
            val = v.text if v is not None else None
            if f is not None:
                res["formulas"] += 1
                if val is None and typ != "inlineStr":
                    res["uncached"].append(ref)
            if typ == "e" and val in ERRORS or (typ == "str" and val in ERRORS):
                res["errors"].append(f"{ref}={val}")
            text = None
            if typ == "s" and val is not None and val.isdigit() and int(val) < len(sst):
                text = sst[int(val)]
            elif typ == "inlineStr":
                text = "".join(t.text or "" for t in el.iter(f"{M}t"))
            if f is None and text and text.startswith(RISKY_PREFIX) and len(text) > 1 and not text[1:].replace(".", "", 1).isdigit():
                res["risky"].append(f"{ref}={text[:30]!r}")
            el.clear()
    for k in ("uncached", "errors", "risky"):
        res[k + "_n"] = len(res[k])
        res[k] = res[k][:limit]
    return res


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if not a.startswith("--")]
    require_cached = "--require-cached" in argv
    limit = 10
    if "--max-list" in argv:
        i = argv.index("--max-list")
        limit = int(argv[i + 1])
        args = [a for a in args if a != argv[i + 1]]
    if len(args) != 1:
        print(__doc__.strip())
        return 2
    try:
        z = zipfile.ZipFile(args[0])
        sheets, names = sheet_paths(z)
        sst = shared_strings(z)
    except (zipfile.BadZipFile, KeyError, ET.ParseError, FileNotFoundError) as exc:
        print(f"ERROR: cannot read {args[0]} as a workbook: {exc}")
        return 2

    problems = 0
    print(f"Workbook: {args[0]}  sheets: {len(sheets)}  shared strings: {len(sst)}")
    for name, path in sheets:
        if path not in z.namelist():
            print(f"\n[{name}] (no worksheet part; chart sheet or dialog sheet)")
            continue
        r = audit_sheet(z, path, sst, limit)
        print(f"\n[{name}] range {r['dim']}  cells {r['cells']}  formulas {r['formulas']}")
        if r["uncached_n"]:
            print(f"  formulas without cached value: {r['uncached_n']}  e.g. {', '.join(r['uncached'])}")
            if require_cached:
                problems += 1
        if r["errors_n"]:
            print(f"  error values: {r['errors_n']}  e.g. {', '.join(r['errors'])}")
            problems += 1
        if r["risky_n"]:
            print(f"  text starting with = + - @ (injection risk): {r['risky_n']}  e.g. {', '.join(r['risky'])}")

    bad_names = [n for n, ref in names if "#REF!" in ref]
    if bad_names:
        print(f"\nDefined names pointing at #REF!: {', '.join(bad_names)}")
        problems += 1
    links = [n for n in z.namelist() if n.startswith("xl/externalLinks/") and n.endswith(".xml")]
    if links:
        print(f"\nExternal workbook links: {len(links)} (values depend on files outside this workbook)")
    if "xl/vbaProject.bin" in z.namelist():
        print("\nContains VBA macros (xl/vbaProject.bin): open with keep_vba=True and save as .xlsm")

    print("\nResult: " + ("PROBLEMS FOUND" if problems else "clean"))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
