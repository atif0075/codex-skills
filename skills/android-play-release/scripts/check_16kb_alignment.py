#!/usr/bin/env python3
"""Check native libraries for Android 16 KB page-size compatibility.

Usage:
  python3 check_16kb_alignment.py <app.aab | app.apk | lib.so | directory> [...]

For every 64-bit ELF shared library (arm64-v8a, x86_64) it reads the program headers
and requires each PT_LOAD segment alignment to be at least 16 KB (2**14). For APKs it
also checks that uncompressed .so entries start on a 16 KB boundary inside the zip
(zipalign -P 16). 32-bit libraries are reported but not failed. Exits 1 on any failure.
Standard library only.
"""
from __future__ import annotations

import struct
import sys
import zipfile
from pathlib import Path

PAGE = 16 * 1024
PT_LOAD = 1


def load_alignments(data: bytes) -> tuple[int, list[int]] | None:
    """Return (bits, [p_align of each PT_LOAD]) or None if not an ELF file."""
    if len(data) < 64 or data[:4] != b"\x7fELF":
        return None
    bits = {1: 32, 2: 64}.get(data[4])
    endian = {1: "<", 2: ">"}.get(data[5])
    if bits is None or endian is None:
        return None
    if bits == 64:
        phoff, = struct.unpack_from(endian + "Q", data, 0x20)
        phentsize, phnum = struct.unpack_from(endian + "HH", data, 0x36)
    else:
        phoff, = struct.unpack_from(endian + "I", data, 0x1C)
        phentsize, phnum = struct.unpack_from(endian + "HH", data, 0x2A)
    aligns = []
    for i in range(phnum):
        off = phoff + i * phentsize
        if off + phentsize > len(data):
            break
        p_type, = struct.unpack_from(endian + "I", data, off)
        if p_type != PT_LOAD:
            continue
        if bits == 64:
            p_align, = struct.unpack_from(endian + "Q", data, off + 0x30)
        else:
            p_align, = struct.unpack_from(endian + "I", data, off + 0x1C)
        aligns.append(p_align)
    return bits, aligns


def zip_data_offset(fh, info: zipfile.ZipInfo) -> int:
    fh.seek(info.header_offset)
    header = fh.read(30)
    name_len, extra_len = struct.unpack("<HH", header[26:30])
    return info.header_offset + 30 + name_len + extra_len


def check_elf(label: str, data: bytes, results: list) -> None:
    parsed = load_alignments(data)
    if parsed is None:
        results.append(("SKIP", label, "not an ELF file"))
        return
    bits, aligns = parsed
    worst = min(aligns) if aligns else 0
    if bits == 32:
        results.append(("INFO", label, f"32-bit library, min LOAD align {worst} (not required)"))
    elif worst >= PAGE:
        results.append(("OK", label, f"min LOAD align {worst}"))
    else:
        results.append(("FAIL", label, f"min LOAD align {worst} < {PAGE}: rebuild with NDK r28+ "
                                       "or -Wl,-z,max-page-size=16384, or update the SDK that ships it"))


def check_archive(path: Path, results: list) -> None:
    is_apk = path.suffix == ".apk"
    with zipfile.ZipFile(path) as z, open(path, "rb") as fh:
        libs = [i for i in z.infolist() if i.filename.endswith(".so") and "/lib/" in "/" + i.filename]
        if not libs:
            results.append(("INFO", str(path), "no native libraries found"))
        for info in libs:
            label = f"{path.name}:{info.filename}"
            data = z.read(info)
            check_elf(label, data, results)
            parsed = load_alignments(data)
            if is_apk and parsed and parsed[0] == 64 and info.compress_type == zipfile.ZIP_STORED:
                offset = zip_data_offset(fh, info)
                if offset % PAGE:
                    results.append(("FAIL", label, f"stored at zip offset {offset}, not 16 KB aligned "
                                                   "(use zipalign -P 16 / AGP 8.5.1+)"))


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    results: list = []
    for arg in argv:
        p = Path(arg)
        if p.is_dir():
            for so in sorted(p.rglob("*.so")):
                check_elf(str(so), so.read_bytes(), results)
        elif p.suffix in (".apk", ".aab", ".zip"):
            check_archive(p, results)
        elif p.is_file():
            check_elf(str(p), p.read_bytes(), results)
        else:
            results.append(("FAIL", arg, "not found"))
    for status, label, msg in results:
        print(f"{status:5} {label}  {msg}")
    failures = sum(1 for r in results if r[0] == "FAIL")
    print(f"RESULT: {'FAIL' if failures else 'OK'} ({failures} failing of {len(results)} checked)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
