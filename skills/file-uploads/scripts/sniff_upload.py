#!/usr/bin/env python3
"""Identify uploaded files by their leading bytes and check them against an allow-list.

Usage:
  python3 sniff_upload.py FILE [FILE ...] [--allow png,jpeg,pdf] [--max-bytes 10485760]

For each file prints: path, detected type, size, extension, verdict.
Exits 1 if any file is unknown, not allowed, too large, or its extension disagrees
with its content. Standard library only.
"""
import argparse
import os
import sys

# (type, offset, signature bytes)
SIGNATURES = [
    ("png", 0, b"\x89PNG\r\n\x1a\n"),
    ("jpeg", 0, b"\xff\xd8\xff"),
    ("gif", 0, b"GIF87a"),
    ("gif", 0, b"GIF89a"),
    ("pdf", 0, b"%PDF-"),
    ("zip", 0, b"PK\x03\x04"),          # also docx, xlsx, pptx, jar, apk
    ("gzip", 0, b"\x1f\x8b"),
    ("exe", 0, b"MZ"),                    # Windows PE
    ("elf", 0, b"\x7fELF"),
    ("macho", 0, b"\xcf\xfa\xed\xfe"),
    ("macho", 0, b"\xfe\xed\xfa\xcf"),
]

EXTENSIONS = {
    "png": {".png"},
    "jpeg": {".jpg", ".jpeg"},
    "gif": {".gif"},
    "webp": {".webp"},
    "pdf": {".pdf"},
    "zip": {".zip", ".docx", ".xlsx", ".pptx"},
    "gzip": {".gz", ".tgz"},
    "mp4": {".mp4", ".m4v", ".mov"},
    "heic": {".heic", ".heif"},
    "svg": {".svg"},
    "html": {".html", ".htm"},
}

# Types that execute code or script in a browser or OS: never accept by default.
DANGEROUS = {"exe", "elf", "macho", "html", "svg"}


def detect(head: bytes) -> str:
    for kind, off, sig in SIGNATURES:
        if head[off:off + len(sig)] == sig:
            return kind
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    if head[4:8] == b"ftyp":
        brand = head[8:12]
        if brand in (b"heic", b"heix", b"mif1", b"msf1", b"hevc"):
            return "heic"
        return "mp4"
    text = head.lstrip(b"\xef\xbb\xbf \t\r\n").lower()
    if text.startswith(b"<svg") or (text.startswith(b"<?xml") and b"<svg" in text):
        return "svg"
    if text.startswith((b"<!doctype html", b"<html", b"<script")):
        return "html"
    return "unknown"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--allow", default="png,jpeg,gif,webp,pdf",
                    help="comma-separated detected types to accept (default: %(default)s)")
    ap.add_argument("--max-bytes", type=int, default=10 * 1024 * 1024)
    args = ap.parse_args()
    allow = {a.strip() for a in args.allow.split(",") if a.strip()}

    failed = False
    for path in args.files:
        try:
            size = os.path.getsize(path)
            with open(path, "rb") as fh:
                head = fh.read(512)
        except OSError as exc:
            print(f"{path}\tERROR\t{exc}")
            failed = True
            continue
        kind = detect(head)
        ext = os.path.splitext(path)[1].lower()
        problems = []
        if kind == "unknown":
            problems.append("unrecognised content")
        elif kind not in allow:
            problems.append(f"type {kind} not in allow-list")
        if kind in DANGEROUS and kind in allow:
            problems.append(f"{kind} is executable or scriptable; serve only as attachment from a separate origin")
        if kind in EXTENSIONS and ext and ext not in EXTENSIONS[kind]:
            problems.append(f"extension {ext} does not match content {kind}")
        if size > args.max_bytes:
            problems.append(f"size {size} exceeds {args.max_bytes}")
        if size == 0:
            problems.append("empty file")
        verdict = "OK" if not problems else "REJECT: " + "; ".join(problems)
        print(f"{path}\t{kind}\t{size}B\t{ext or '-'}\t{verdict}")
        failed = failed or bool(problems)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
