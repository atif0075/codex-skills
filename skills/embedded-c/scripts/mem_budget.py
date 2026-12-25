#!/usr/bin/env python3
"""Report flash and RAM use of a firmware ELF against a budget.

Reads PT_LOAD program headers directly (no binutils needed):
  flash = file bytes of segments whose load address (LMA) is in the flash region
  ram   = memory bytes of segments whose run address (VMA) is in the RAM region
so initialised .data counts in both, as it does on the chip.

Usage:
  python3 mem_budget.py app.elf --flash 0x08000000:512K --ram 0x20000000:128K \
      [--max-flash-pct 90] [--max-ram-pct 85] [--sections 10]

Exit code 0 when within budget, 1 when over budget, 2 on bad input.
"""
import argparse
import struct
import sys

PT_LOAD = 1
SHF_ALLOC = 0x2
SHT_NOBITS = 8


def parse_region(text):
    try:
        base, size = text.split(":")
        mult = 1
        s = size.strip().upper()
        if s.endswith("K"):
            mult, s = 1024, s[:-1]
        elif s.endswith("M"):
            mult, s = 1024 * 1024, s[:-1]
        return int(base, 0), int(s, 0) * mult
    except ValueError:
        raise argparse.ArgumentTypeError(f"region must look like 0x08000000:512K, got {text!r}")


def read_elf(path):
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] != b"\x7fELF":
        raise ValueError("not an ELF file")
    is64 = data[4] == 2
    end = "<" if data[5] == 1 else ">"
    if is64:
        hdr = struct.unpack_from(end + "HHIQQQIHHHHHH", data, 16)
        _, _, _, _, phoff, shoff, _, _, phentsize, phnum, shentsize, shnum, shstrndx = hdr
    else:
        hdr = struct.unpack_from(end + "HHIIIIIHHHHHH", data, 16)
        _, _, _, _, phoff, shoff, _, _, phentsize, phnum, shentsize, shnum, shstrndx = hdr

    segments = []
    for i in range(phnum):
        off = phoff + i * phentsize
        if is64:
            p_type, _, _, vaddr, paddr, filesz, memsz, _ = struct.unpack_from(end + "IIQQQQQQ", data, off)
        else:
            p_type, _, vaddr, paddr, filesz, memsz, _, _ = struct.unpack_from(end + "IIIIIIII", data, off)
        if p_type == PT_LOAD:
            segments.append((vaddr, paddr, filesz, memsz))

    sections = []
    if shoff and shnum:
        raw = []
        for i in range(shnum):
            off = shoff + i * shentsize
            if is64:
                name, stype, flags, addr, _, size = struct.unpack_from(end + "IIQQQQ", data, off)
            else:
                name, stype, flags, addr, _, size = struct.unpack_from(end + "IIIIII", data, off)
            raw.append((name, stype, flags, addr, size))
        strtab_off = None
        if shstrndx < len(raw):
            idx = shoff + shstrndx * shentsize
            strtab_off = struct.unpack_from(end + ("Q" if is64 else "I"), data, idx + (24 if is64 else 16))[0]
        for name, stype, flags, addr, size in raw:
            if not flags & SHF_ALLOC or size == 0:
                continue
            label = "?"
            if strtab_off is not None:
                start = strtab_off + name
                label = data[start:data.index(b"\0", start)].decode(errors="replace")
            sections.append((label, addr, size, stype == SHT_NOBITS))
    return segments, sections


def within(addr, region):
    base, size = region
    return base <= addr < base + size


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("elf")
    ap.add_argument("--flash", type=parse_region, required=True)
    ap.add_argument("--ram", type=parse_region, required=True)
    ap.add_argument("--max-flash-pct", type=float, default=90.0)
    ap.add_argument("--max-ram-pct", type=float, default=85.0)
    ap.add_argument("--sections", type=int, default=10, help="show the N largest sections")
    args = ap.parse_args()

    try:
        segments, sections = read_elf(args.elf)
    except (OSError, ValueError, struct.error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    flash = sum(f for v, p, f, m in segments if within(p, args.flash))
    ram = sum(m for v, p, f, m in segments if within(v, args.ram))
    fpct = 100.0 * flash / args.flash[1]
    rpct = 100.0 * ram / args.ram[1]

    print(f"flash: {flash:>9,} / {args.flash[1]:,} B  ({fpct:5.1f} %, limit {args.max_flash_pct:.0f} %)")
    print(f"ram:   {ram:>9,} / {args.ram[1]:,} B  ({rpct:5.1f} %, limit {args.max_ram_pct:.0f} %)")
    print("       (ram is static only: .data + .bss + reserved stack/heap sections)")

    if sections and args.sections > 0:
        print(f"\nlargest {args.sections} allocated sections:")
        for label, addr, size, nobits in sorted(sections, key=lambda s: -s[2])[: args.sections]:
            where = "ram" if within(addr, args.ram) else "flash" if within(addr, args.flash) else "other"
            kind = "nobits" if nobits else "data"
            print(f"  {label:<24} 0x{addr:08x} {size:>9,} B  {where:<5} {kind}")

    over = []
    if fpct > args.max_flash_pct:
        over.append("flash")
    if rpct > args.max_ram_pct:
        over.append("ram")
    if over:
        print(f"\nOVER BUDGET: {', '.join(over)}")
        return 1
    print("\nwithin budget")
    return 0


if __name__ == "__main__":
    sys.exit(main())
