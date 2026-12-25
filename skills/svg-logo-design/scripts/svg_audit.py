#!/usr/bin/env python3
"""Audit a logo or mark SVG for production readiness.

Usage:
  python3 scripts/svg_audit.py logo.svg [more.svg ...]

Errors (exit 1): unparsable XML, missing viewBox, embedded raster <image>,
live <text> (fonts not outlined), external references.
Warnings: editor metadata, strokes (scale with the mark), too many colors,
over-precise coordinates, missing <title>, large file size, fixed width/height only.
Standard library only.
"""
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

SVG_NS = "http://www.w3.org/2000/svg"
EDITOR_NS = ("inkscape", "sodipodi", "sketch", "figma", "illustrator", "adobe")
NUM = re.compile(r"-?\d*\.\d+|-?\d+")
COLOR = re.compile(r"#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)|oklch\([^)]*\)")


def local(tag):
    return tag.split("}", 1)[-1] if "}" in tag else tag


def audit(path):
    errors, warns = [], []
    raw = Path(path).read_text(encoding="utf-8")
    size = len(raw.encode("utf-8"))
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        return [f"XML parse error: {exc}"], [], {}

    if local(root.tag) != "svg":
        errors.append("root element is not <svg>")
    vb = root.get("viewBox")
    if not vb:
        errors.append("missing viewBox (the mark will not scale)")
    else:
        parts = NUM.findall(vb)
        if len(parts) == 4 and parts[:2] != ["0", "0"]:
            warns.append(f"viewBox origin is {parts[0]},{parts[1]}; normalise to 0 0 for predictable placement")
    if root.get("width") and root.get("height") and not vb:
        errors.append("fixed width/height without viewBox")

    tags, colors, strokes, decimals = {}, set(), 0, 0
    for el in root.iter():
        name = local(el.tag)
        tags[name] = tags.get(name, 0) + 1
        for k, v in el.attrib.items():
            if any(ns in k.lower() for ns in EDITOR_NS):
                warns.append(f"editor attribute {local(k)} on <{name}>")
            if local(k) in ("href",) and v and not v.startswith("#"):
                errors.append(f"external reference {v[:60]} on <{name}>")
            if local(k) in ("fill", "stroke", "stop-color", "style"):
                colors.update(c.lower() for c in COLOR.findall(v))
            if local(k) == "stroke" and v not in ("none", ""):
                strokes += 1
            if local(k) in ("d", "points", "transform"):
                decimals += sum(1 for n in NUM.findall(v) if "." in n and len(n.split(".")[1]) > 2)
        if name == "style" and el.text:
            colors.update(c.lower() for c in COLOR.findall(el.text))
            if "stroke:" in el.text and "stroke:none" not in el.text.replace(" ", ""):
                strokes += 1
    if tags.get("image"):
        errors.append(f"{tags['image']} embedded <image> element(s); logos must be pure vector")
    if tags.get("text") or tags.get("tspan"):
        errors.append("live <text> found; convert lettering to paths so it renders without the font")
    if tags.get("foreignObject"):
        errors.append("<foreignObject> is not allowed in a logo")
    if tags.get("script"):
        errors.append("<script> is not allowed in a logo")
    if tags.get("metadata") or "<!-- Generator" in raw:
        warns.append("editor metadata or generator comment present; run SVGO")
    if not tags.get("title"):
        warns.append("no <title>; add one (or set aria-label where the SVG is inlined)")
    if strokes:
        warns.append(f"{strokes} stroke declaration(s); outline strokes so weight scales with the mark")
    if len(colors) > 4:
        warns.append(f"{len(colors)} distinct colors; most marks use 1-3")
    if decimals > 20:
        warns.append(f"{decimals} coordinates with >2 decimals; round to 1-2 places")
    if size > 15_000:
        warns.append(f"file is {size/1024:.1f} KB; a mark is usually under 5 KB after optimisation")

    stats = {"bytes": size, "colors": sorted(colors), "paths": tags.get("path", 0), "elements": sum(tags.values())}
    return errors, warns, stats


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    failed = False
    for p in sys.argv[1:]:
        errors, warns, stats = audit(p)
        print(f"== {p}")
        if stats:
            print(f"   {stats['bytes']} bytes, {stats['elements']} elements, {stats['paths']} paths, colors: {', '.join(stats['colors']) or 'none/currentColor'}")
        for e in errors:
            print(f"   ERROR {e}")
        for w in warns:
            print(f"   warn  {w}")
        if not errors and not warns:
            print("   OK")
        failed |= bool(errors)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
