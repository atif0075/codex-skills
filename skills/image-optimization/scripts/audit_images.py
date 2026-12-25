#!/usr/bin/env python3
"""Audit a folder of web images: size, pixel dimensions, bytes per pixel, format.

Standard library only. Reads image headers (PNG, JPEG, GIF, WebP) to get dimensions
without decoding. Flags files that are heavy, oversized, or use a legacy format.

Usage:
  python3 audit_images.py <dir> [--max-kb 200] [--max-dim 2560] [--fail]

Exit code 1 with --fail when any file is flagged; 2 on bad arguments.
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".svg"}


def png_dims(b: bytes):
    if b[:8] == b"\x89PNG\r\n\x1a\n" and b[12:16] == b"IHDR":
        return struct.unpack(">II", b[16:24])
    return None


def gif_dims(b: bytes):
    if b[:6] in (b"GIF87a", b"GIF89a"):
        return struct.unpack("<HH", b[6:10])
    return None


def webp_dims(b: bytes):
    if b[:4] != b"RIFF" or b[8:12] != b"WEBP":
        return None
    chunk = b[12:16]
    if chunk == b"VP8X":
        w = int.from_bytes(b[24:27], "little") + 1
        h = int.from_bytes(b[27:30], "little") + 1
        return w, h
    if chunk == b"VP8 ":
        w, h = struct.unpack("<HH", b[26:30])
        return w & 0x3FFF, h & 0x3FFF
    if chunk == b"VP8L":
        v = int.from_bytes(b[21:25], "little")
        return (v & 0x3FFF) + 1, ((v >> 14) & 0x3FFF) + 1
    return None


def jpeg_dims(path: Path):
    with path.open("rb") as f:
        if f.read(2) != b"\xff\xd8":
            return None
        while True:
            byte = f.read(1)
            while byte and byte != b"\xff":
                byte = f.read(1)
            while byte == b"\xff":
                byte = f.read(1)
            if not byte:
                return None
            marker = byte[0]
            if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                continue
            seg = f.read(2)
            if len(seg) < 2:
                return None
            length = struct.unpack(">H", seg)[0]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                data = f.read(5)
                h, w = struct.unpack(">HH", data[1:5])
                return w, h
            f.seek(length - 2, 1)


def dims(path: Path):
    ext = path.suffix.lower()
    if ext in (".jpg", ".jpeg"):
        return jpeg_dims(path)
    if ext in (".svg", ".avif"):
        return None
    head = path.open("rb").read(64)
    return png_dims(head) or gif_dims(head) or webp_dims(head)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("root", type=Path)
    ap.add_argument("--max-kb", type=float, default=200.0, help="flag files larger than this")
    ap.add_argument("--max-dim", type=int, default=2560, help="flag images wider or taller than this")
    ap.add_argument("--fail", action="store_true", help="exit 1 when anything is flagged")
    a = ap.parse_args()
    if not a.root.is_dir():
        print(f"not a directory: {a.root}", file=sys.stderr)
        return 2

    rows = []
    for p in a.root.rglob("*"):
        if p.is_file() and p.suffix.lower() in EXTS and "node_modules" not in p.parts:
            size = p.stat().st_size
            try:
                d = dims(p)
            except (OSError, struct.error):
                d = None
            flags = []
            if size > a.max_kb * 1024:
                flags.append("heavy")
            if d and max(d) > a.max_dim:
                flags.append("oversized")
            bpp = None
            if d and d[0] * d[1] > 0:
                bpp = size * 8 / (d[0] * d[1])
                if p.suffix.lower() in (".jpg", ".jpeg", ".webp") and bpp > 2.0 and size > 50 * 1024:
                    flags.append("low-compression")
            if p.suffix.lower() in (".png", ".gif") and size > 100 * 1024:
                flags.append("legacy-format?")
            rows.append((size, p, d, bpp, flags))

    rows.sort(key=lambda r: r[0], reverse=True)
    total = sum(r[0] for r in rows)
    print(f"{'KB':>9}  {'WxH':>11}  {'bpp':>5}  flags / file")
    for size, p, d, bpp, flags in rows:
        wh = f"{d[0]}x{d[1]}" if d else "-"
        b = f"{bpp:.2f}" if bpp is not None else "-"
        print(f"{size / 1024:9.1f}  {wh:>11}  {b:>5}  {','.join(flags) or '.'}  {p.relative_to(a.root)}")
    flagged = [r for r in rows if r[4]]
    print(f"\n{len(rows)} images, {total / 1024 / 1024:.2f} MB total, {len(flagged)} flagged")
    return 1 if (a.fail and flagged) else 0


if __name__ == "__main__":
    sys.exit(main())
