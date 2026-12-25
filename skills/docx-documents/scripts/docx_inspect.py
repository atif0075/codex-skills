#!/usr/bin/env python3
"""Inspect a .docx without third-party packages.

Prints a structural summary (paragraph styles, headings outline, tables, images,
sections, headers/footers, fields, comments, tracked changes) and flags common
generation defects: empty paragraphs used as spacing, heavy direct formatting,
fake headings (bold Normal paragraphs), and leftover template placeholders.

Usage:
    python3 docx_inspect.py report.docx            # summary + warnings
    python3 docx_inspect.py report.docx --text     # also dump paragraph text
    python3 docx_inspect.py report.docx --strict   # exit 1 if any warning

Exit codes: 0 ok, 1 warnings under --strict, 2 unreadable or not a .docx.
"""
from __future__ import annotations

import re
import sys
import zipfile
from collections import Counter
from xml.etree import ElementTree as ET

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W}
PLACEHOLDER = re.compile(r"(\{\{.*?\}\}|\{%.*?%\}|«[^»]+»|\[\[.*?\]\]|<<[^>]+>>|TODO|XXX|Lorem ipsum)")


def q(tag: str) -> str:
    prefix, local = tag.split(":")
    return f"{{{NS[prefix]}}}{local}"


def para_text(p: ET.Element) -> str:
    return "".join(t.text or "" for t in p.iter(q("w:t")))


def style_names(z: zipfile.ZipFile) -> dict[str, str]:
    try:
        root = ET.fromstring(z.read("word/styles.xml"))
    except KeyError:
        return {}
    names = {}
    for s in root.findall("w:style", NS):
        sid = s.get(q("w:styleId"))
        name_el = s.find("w:name", NS)
        names[sid] = name_el.get(q("w:val")) if name_el is not None else sid
    return names


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if not a.startswith("--")]
    flags = {a for a in argv[1:] if a.startswith("--")}
    if len(args) != 1:
        print(__doc__.strip())
        return 2
    path = args[0]
    try:
        z = zipfile.ZipFile(path)
        body = ET.fromstring(z.read("word/document.xml")).find("w:body", NS)
    except (zipfile.BadZipFile, KeyError, ET.ParseError, FileNotFoundError) as exc:
        print(f"ERROR: cannot read {path} as .docx: {exc}")
        return 2

    names = style_names(z)
    styles: Counter[str] = Counter()
    warnings: list[str] = []
    outline: list[str] = []
    empty_run = 0
    max_empty_run = 0
    direct_fmt_runs = 0
    total_runs = 0
    fake_headings = 0
    placeholders: list[str] = []
    dump: list[str] = []

    paragraphs = list(body.iter(q("w:p")))
    in_table = {id(p) for tbl in body.iter(q("w:tbl")) for p in tbl.iter(q("w:p"))}
    for p in paragraphs:
        ppr = p.find("w:pPr", NS)
        sid = None
        if ppr is not None and ppr.find("w:pStyle", NS) is not None:
            sid = ppr.find("w:pStyle", NS).get(q("w:val"))
        style = names.get(sid, sid) if sid else "Normal"
        styles[style] += 1
        text = para_text(p)
        runs = p.findall("w:r", NS)
        total_runs += len(runs)
        for r in runs:
            rpr = r.find("w:rPr", NS)
            if rpr is not None and any(
                el is not None and el.get(q("w:val")) not in ("0", "false", "off")
                for el in (rpr.find(f"w:{t}", NS) for t in ("rFonts", "sz", "color", "b", "i"))
            ):
                direct_fmt_runs += 1
        has_drawing = p.find(".//w:drawing", NS) is not None
        if id(p) in in_table:
            pass
        elif not text.strip() and not has_drawing and p.find(".//w:br", NS) is None:
            empty_run += 1
            max_empty_run = max(max_empty_run, empty_run)
        else:
            empty_run = 0
        if style.lower().startswith("heading") or style == "Title":
            level = re.sub(r"\D", "", style) or "0"
            outline.append(f"{'  ' * max(int(level) - 1, 0)}- {text[:70]}")
        elif id(p) not in in_table and runs and text.strip() and len(text) < 80 and all(
            (r.find("w:rPr/w:b", NS) is not None) for r in runs if (para_text(r) or "").strip()
        ):
            fake_headings += 1
        for m in PLACEHOLDER.findall(text):
            placeholders.append(m)
        if "--text" in flags:
            dump.append(f"[{style}] {text}")

    tables = body.findall(".//w:tbl", NS)
    header_rows = sum(1 for t in tables if t.find("w:tr/w:trPr/w:tblHeader", NS) is not None)
    images = [n for n in z.namelist() if n.startswith("word/media/")]
    sections = len(body.findall(".//w:sectPr", NS))
    headers = [n for n in z.namelist() if re.match(r"word/header\d*\.xml", n)]
    footers = [n for n in z.namelist() if re.match(r"word/footer\d*\.xml", n)]
    fields = Counter()
    field_roots = [body] + [ET.fromstring(z.read(n)) for n in headers + footers]
    for root in field_roots:
        for instr in root.iter(q("w:instrText")):
            if instr.text and instr.text.strip():
                fields[instr.text.strip().split()[0]] += 1
        for fs in root.iter(q("w:fldSimple")):
            fields[(fs.get(q("w:instr")) or "?").strip().split()[0]] += 1
    ins = len(list(body.iter(q("w:ins"))))
    dels = len(list(body.iter(q("w:del"))))
    comments = 0
    if "word/comments.xml" in z.namelist():
        comments = len(ET.fromstring(z.read("word/comments.xml")).findall("w:comment", NS))

    print(f"File: {path}")
    print(f"Paragraphs: {len(paragraphs)}  Tables: {len(tables)} ({header_rows} with repeating header)  "
          f"Images: {len(images)}  Sections: {sections}")
    print(f"Headers: {len(headers)}  Footers: {len(footers)}  Comments: {comments}  "
          f"Tracked insertions: {ins}  deletions: {dels}")
    print("Fields: " + (", ".join(f"{k} x{v}" for k, v in fields.items()) or "none"))
    print("Styles used: " + ", ".join(f"{k} x{v}" for k, v in styles.most_common()))
    print("Outline:")
    print("\n".join(outline) if outline else "  (no Heading-styled paragraphs)")

    if max_empty_run >= 2:
        warnings.append(f"{max_empty_run} consecutive empty paragraphs used as spacing; use space_before/after")
    if total_runs and direct_fmt_runs / total_runs > 0.3:
        warnings.append(f"{direct_fmt_runs}/{total_runs} runs carry direct font/size/colour formatting; move it into styles")
    if fake_headings:
        warnings.append(f"{fake_headings} short all-bold paragraphs look like headings but are not Heading-styled")
    if not outline and len(paragraphs) > 30:
        warnings.append("long document with no Heading styles: navigation pane and TOC will be empty")
    if placeholders:
        warnings.append(f"leftover placeholders: {sorted(set(placeholders))[:10]}")
    if ins or dels:
        warnings.append("document contains tracked changes; accept or reject before delivery if unintended")
    if tables and header_rows < len(tables):
        warnings.append(f"{len(tables) - header_rows} table(s) without a repeating header row")

    if dump:
        print("\nText:")
        print("\n".join(dump))
    print("\nWarnings:" if warnings else "\nWarnings: none")
    for w in warnings:
        print(f"  - {w}")
    return 1 if warnings and "--strict" in flags else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
