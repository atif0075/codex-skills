#!/usr/bin/env python3
"""Count SMS segments for a message the way carriers bill it.

Usage:
  python3 sms_segments.py "Your code is 123456"
  python3 sms_segments.py --file template.txt [--max-segments 2]
  echo "text" | python3 sms_segments.py -
  python3 sms_segments.py --self-test

Reports the encoding (GSM-7 or UCS-2), billable characters, segment count, and the characters
that forced UCS-2. Exits 1 when --max-segments is exceeded, so it can gate CI on templates.
"""
import argparse
import sys

GSM_BASIC = set(
    "@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?"
    "¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà"
)
GSM_EXTENDED = set("^{}\\[~]|€\f")  # each costs two septets (escape + char)


def analyse(text: str) -> dict:
    non_gsm = sorted({c for c in text if c not in GSM_BASIC and c not in GSM_EXTENDED})
    if not non_gsm:
        units = sum(2 if c in GSM_EXTENDED else 1 for c in text)
        single, multi, encoding = 160, 153, "GSM-7"
    else:
        # UCS-2 counts UTF-16 code units: emoji and other astral characters take two.
        units = len(text.encode("utf-16-le")) // 2
        single, multi, encoding = 70, 67, "UCS-2"
    segments = 0 if units == 0 else (1 if units <= single else -(-units // multi))
    return {
        "encoding": encoding,
        "units": units,
        "segments": segments,
        "per_segment": single if segments <= 1 else multi,
        "non_gsm_chars": non_gsm,
    }


def self_test() -> int:
    cases = [
        ("a" * 160, "GSM-7", 1),
        ("a" * 161, "GSM-7", 2),
        ("a" * 306, "GSM-7", 2),
        ("a" * 307, "GSM-7", 3),
        ("[" * 80, "GSM-7", 1),            # 160 septets
        ("é" * 10, "GSM-7", 1),            # é is in the basic GSM set
        ("ü" + "a" * 69, "GSM-7", 1),
        ("ú" + "a" * 69, "UCS-2", 1),      # ú is not GSM: 70 units, still 1 segment
        ("ú" + "a" * 70, "UCS-2", 2),
        ("\U0001F600" * 35, "UCS-2", 1),   # 70 UTF-16 units
        ("", "GSM-7", 0),
    ]
    passed = 0
    for text, enc, segs in cases:
        r = analyse(text)
        ok = r["encoding"] == enc and r["segments"] == segs
        passed += ok
        if not ok:
            print(f"FAIL: {text[:12]!r}... expected {enc}/{segs}, got {r['encoding']}/{r['segments']}")
    print(f"self-test: {passed}/{len(cases)} checks passed")
    return 0 if passed == len(cases) else 1


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("text", nargs="?", help="message text, or - to read stdin")
    p.add_argument("--file", help="read the message from a UTF-8 file")
    p.add_argument("--max-segments", type=int, help="exit 1 if the message needs more segments")
    p.add_argument("--self-test", action="store_true")
    a = p.parse_args()
    if a.self_test:
        return self_test()
    if a.file:
        with open(a.file, encoding="utf-8") as fh:
            text = fh.read().rstrip("\n")
    elif a.text == "-":
        text = sys.stdin.read().rstrip("\n")
    elif a.text is not None:
        text = a.text
    else:
        p.print_usage(sys.stderr)
        return 2
    r = analyse(text)
    print(f"encoding: {r['encoding']}")
    print(f"units: {r['units']} (limit {r['per_segment']} per segment)")
    print(f"segments: {r['segments']}")
    if r["non_gsm_chars"]:
        shown = " ".join(f"{c!r}(U+{ord(c):04X})" for c in r["non_gsm_chars"][:20])
        print(f"forced UCS-2 by: {shown}")
    if a.max_segments is not None and r["segments"] > a.max_segments:
        print(f"FAIL: {r['segments']} segments exceeds limit of {a.max_segments}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
