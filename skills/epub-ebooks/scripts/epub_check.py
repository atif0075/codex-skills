#!/usr/bin/env python3
"""Fast offline sanity check for an EPUB 3 file (standard library only).

Usage:
  python3 epub_check.py book.epub
  python3 epub_check.py --json book.epub

Checks the container rules that most often break readers and stores: mimetype entry
first, stored and exact; META-INF/container.xml present; OPF has required metadata
(identifier, title, language, dcterms:modified); a nav document exists; every manifest
item and spine itemref resolves; referenced XHTML files are well-formed; local links and
images inside XHTML resolve. It is NOT a replacement for EPUBCheck.

Exit codes: 0 = no errors (warnings allowed), 1 = errors found, 2 = cannot read file.
"""
import argparse
import json
import posixpath
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from urllib.parse import unquote, urldefrag

NS = {
    "c": "urn:oasis:names:tc:opendocument:xmlns:container",
    "opf": "http://www.idpf.org/2007/opf",
    "dc": "http://purl.org/dc/elements/1.1/",
    "x": "http://www.w3.org/1999/xhtml",
}
REMOTE = re.compile(r"^[a-z][a-z0-9+.-]*:", re.I)


def check(path):
    errors, warnings = [], []
    try:
        z = zipfile.ZipFile(path)
    except (OSError, zipfile.BadZipFile) as exc:
        return None, [f"cannot open as zip: {exc}"], []
    infos = z.infolist()
    names = set(z.namelist())

    first = infos[0] if infos else None
    if not first or first.filename != "mimetype":
        errors.append("first zip entry must be 'mimetype'")
    else:
        if first.compress_type != zipfile.ZIP_STORED:
            errors.append("'mimetype' must be stored uncompressed")
        if first.extra:
            warnings.append("'mimetype' has a zip extra field; build with zip -X")
        if z.read("mimetype") != b"application/epub+zip":
            errors.append("'mimetype' content must be exactly application/epub+zip (no newline)")

    if "META-INF/container.xml" not in names:
        errors.append("missing META-INF/container.xml")
        return z, errors, warnings
    container = ET.fromstring(z.read("META-INF/container.xml"))
    rootfile = container.find(".//c:rootfile", NS)
    if rootfile is None:
        errors.append("container.xml has no rootfile")
        return z, errors, warnings
    opf_path = rootfile.get("full-path")
    if opf_path not in names:
        errors.append(f"package document {opf_path} not found")
        return z, errors, warnings
    opf_dir = posixpath.dirname(opf_path)
    opf = ET.fromstring(z.read(opf_path))

    version = opf.get("version", "")
    if not version.startswith("3"):
        warnings.append(f"package version is {version or 'missing'}; EPUB 3 expected")
    md = opf.find("opf:metadata", NS)
    if md is None:
        errors.append("OPF has no metadata element")
        md = ET.Element("empty")
    for tag in ("identifier", "title", "language"):
        el = md.find(f"dc:{tag}", NS)
        if el is None or not (el.text or "").strip():
            errors.append(f"metadata missing dc:{tag}")
    uid = opf.get("unique-identifier")
    if uid and md.find(f"dc:identifier[@id='{uid}']", NS) is None:
        errors.append(f"unique-identifier '{uid}' does not match a dc:identifier id")
    modified = [m for m in md.findall("opf:meta", NS) if m.get("property") == "dcterms:modified"]
    if not modified:
        errors.append("metadata missing meta property=dcterms:modified")
    elif not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", (modified[0].text or "").strip()):
        errors.append("dcterms:modified must look like 2026-01-31T12:00:00Z")
    if not any(m.get("property", "").startswith("schema:access") for m in md.findall("opf:meta", NS)):
        warnings.append("no schema.org accessibility metadata (accessMode, accessibilityFeature, ...)")

    manifest = {}
    has_nav = False
    for item in opf.findall("opf:manifest/opf:item", NS):
        href = posixpath.normpath(posixpath.join(opf_dir, unquote(item.get("href", ""))))
        manifest[item.get("id")] = (href, item.get("media-type", ""))
        if "nav" in (item.get("properties") or "").split():
            has_nav = True
        if href not in names:
            errors.append(f"manifest item {item.get('id')} -> {href} missing from zip")
    if not has_nav:
        errors.append("no manifest item with properties=\"nav\" (EPUB 3 navigation document)")

    spine = opf.findall("opf:spine/opf:itemref", NS)
    if not spine:
        errors.append("spine is empty")
    for ref in spine:
        if ref.get("idref") not in manifest:
            errors.append(f"spine itemref {ref.get('idref')} not in manifest")

    listed = {h for h, _ in manifest.values()}
    for n in names:
        if n in ("mimetype", opf_path) or n.startswith("META-INF/") or n.endswith("/"):
            continue
        if n not in listed:
            warnings.append(f"{n} is in the zip but not in the manifest")

    for href, mt in manifest.values():
        if mt != "application/xhtml+xml" or href not in names:
            continue
        try:
            doc = ET.fromstring(z.read(href))
        except ET.ParseError as exc:
            errors.append(f"{href} is not well-formed XHTML: {exc}")
            continue
        base = posixpath.dirname(href)
        for el in doc.iter():
            for attr in ("href", "src"):
                val = el.get(attr)
                if not val or REMOTE.match(val) or val.startswith("#"):
                    continue
                target = posixpath.normpath(posixpath.join(base, unquote(urldefrag(val)[0])))
                if target not in names:
                    errors.append(f"{href}: broken {attr} -> {val}")
            if el.tag == f"{{{NS['x']}}}img" and el.get("alt") is None:
                warnings.append(f"{href}: <img src={el.get('src')}> has no alt attribute")
    return z, errors, warnings


def main():
    ap = argparse.ArgumentParser(description="Offline EPUB 3 sanity check")
    ap.add_argument("epub")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    z, errors, warnings = check(args.epub)
    if z is None:
        print(f"error: {errors[0]}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps({"errors": errors, "warnings": warnings}, indent=2))
    else:
        for e in errors:
            print(f"ERROR   {e}")
        for w in warnings:
            print(f"WARNING {w}")
        print(f"{len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
