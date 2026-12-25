#!/usr/bin/env python3
"""Convert transcription segments or words (JSON) into SRT or WebVTT captions.

Usage:
    python3 segments_to_subtitles.py segments.json [--format srt|vtt] [--max-chars 42]
                                     [--max-lines 2] [--max-duration 6]

Input: a JSON list of {"start": float, "end": float, "text"|"word": str}, or an object
with a "segments" or "words" list (OpenAI verbose_json/diarized_json, faster-whisper dumps).
Words are regrouped into captions; long segments are split by character budget with times
interpolated by character position. Writes to stdout. Exits 1 on invalid or overlapping times.
"""
import argparse
import json
import sys
import textwrap


def load_items(path):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, dict):
        data = data.get("words") or data.get("segments") or []
    items = []
    for i, d in enumerate(data):
        text = (d.get("text") if d.get("text") is not None else d.get("word", "")).strip()
        start, end = float(d["start"]), float(d["end"])
        speaker = d.get("speaker")
        items.append({"start": start, "end": end, "text": text, "speaker": speaker, "i": i})
    return items


def split_long(item, budget, max_duration):
    """Split one segment into words with times interpolated by character position, then regroup."""
    words = item["text"].split()
    if not words:
        return []
    total = sum(len(w) + 1 for w in words)
    dur = item["end"] - item["start"]
    synthetic, pos = [], 0
    for w in words:
        start = item["start"] + dur * pos / total
        pos += len(w) + 1
        synthetic.append({"start": start, "end": item["start"] + dur * pos / total,
                          "text": w, "speaker": item["speaker"]})
    return group_words(synthetic, budget, max_duration)


def group_words(items, budget, max_duration):
    cues, cur = [], []
    for w in items:
        text = " ".join(x["text"] for x in cur + [w])
        too_long = len(text) > budget
        too_slow = cur and w["end"] - cur[0]["start"] > max_duration
        speaker_change = cur and w["speaker"] != cur[-1]["speaker"]
        sentence_end = cur and cur[-1]["text"].endswith((".", "?", "!")) and len(text) > budget // 2
        if cur and (too_long or too_slow or speaker_change or sentence_end):
            cues.append(cur)
            cur = []
        cur.append(w)
    if cur:
        cues.append(cur)
    return [{"start": c[0]["start"], "end": c[-1]["end"], "text": " ".join(x["text"] for x in c),
             "speaker": c[0]["speaker"]} for c in cues]


def ts(seconds, sep):
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path")
    ap.add_argument("--format", choices=["srt", "vtt"], default="srt")
    ap.add_argument("--max-chars", type=int, default=42, help="characters per line")
    ap.add_argument("--max-lines", type=int, default=2)
    ap.add_argument("--max-duration", type=float, default=6.0, help="seconds per cue")
    args = ap.parse_args()

    try:
        items = load_items(args.path)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"error: cannot read input: {exc}", file=sys.stderr)
        return 1
    errors = [f"item {x['i']}: end before start" for x in items if x["end"] < x["start"]]
    ordered = sorted(items, key=lambda x: x["start"])
    for a, b in zip(ordered, ordered[1:]):
        if b["start"] < a["end"] - 0.05 and a["speaker"] == b["speaker"]:
            errors.append(f"items {a['i']} and {b['i']} overlap ({a['end']:.2f} > {b['start']:.2f})")
    if errors:
        for e in errors[:20]:
            print(f"error: {e}", file=sys.stderr)
        return 1

    budget = args.max_chars * args.max_lines
    is_words = all(len(x["text"].split()) <= 1 for x in ordered)
    if is_words:
        cues = group_words([x for x in ordered if x["text"]], budget, args.max_duration)
    else:
        cues = [c for x in ordered for c in split_long(x, budget, args.max_duration)]

    out = ["WEBVTT", ""] if args.format == "vtt" else []
    sep = "." if args.format == "vtt" else ","
    for n, c in enumerate(cues, start=1):
        text = c["text"]
        if c["speaker"] and args.format == "vtt":
            text = f"<v {c['speaker']}>{text}"
        elif c["speaker"]:
            text = f"[{c['speaker']}] {text}"
        lines = textwrap.wrap(text, width=args.max_chars) or [""]
        if args.format == "srt":
            out.append(str(n))
        out.append(f"{ts(c['start'], sep)} --> {ts(c['end'], sep)}")
        out.extend(lines)
        out.append("")
    sys.stdout.write("\n".join(out))
    print(f"{len(cues)} cues written", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
