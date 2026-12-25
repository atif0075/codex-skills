#!/usr/bin/env python3
"""Two-pass EBU R128 loudness normalisation with ffmpeg's loudnorm filter.

Pass 1 measures the input; pass 2 applies a linear gain using the measured values, which
avoids the pumping that single-pass (dynamic) loudnorm can cause. Prints before/after
integrated loudness and true peak, and exits non-zero if the result misses the target.

Usage:
    python3 loudnorm_2pass.py IN OUT [--target -16] [--tp -1.5] [--lra 11]
                              [--codec aac|libmp3lame|pcm_s16le|flac] [--bitrate 192k]
Requires: ffmpeg on PATH. Video streams in IN are copied unchanged.
Exit codes: 0 = within 1 LU of target, 1 = outside tolerance, 2 = ffmpeg/usage error.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys


def run(cmd: list[str]) -> str:
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        sys.stderr.write(p.stderr[-2000:])
        raise SystemExit(2)
    return p.stderr


def measure(path: str, target: float, tp: float, lra: float) -> dict:
    err = run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-vn",
               "-af", f"loudnorm=I={target}:TP={tp}:LRA={lra}:print_format=json",
               "-f", "null", "-"])
    blocks = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", err, re.S)
    if not blocks:
        sys.stderr.write("could not find loudnorm JSON in ffmpeg output\n")
        raise SystemExit(2)
    return json.loads(blocks[-1])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--target", type=float, default=-16.0, help="integrated LUFS")
    ap.add_argument("--tp", type=float, default=-1.5, help="true peak ceiling, dBTP")
    ap.add_argument("--lra", type=float, default=11.0, help="loudness range target, LU")
    ap.add_argument("--codec", default="aac")
    ap.add_argument("--bitrate", default="192k")
    ap.add_argument("--sample-rate", default="48000")
    args = ap.parse_args(argv)
    if shutil.which("ffmpeg") is None:
        sys.stderr.write("ffmpeg not found on PATH\n")
        return 2

    m = measure(args.src, args.target, args.tp, args.lra)
    print(f"input:  {float(m['input_i']):6.2f} LUFS  TP {float(m['input_tp']):6.2f} dBTP  "
          f"LRA {float(m['input_lra']):5.2f} LU")
    flt = (f"loudnorm=I={args.target}:TP={args.tp}:LRA={args.lra}"
           f":measured_I={m['input_i']}:measured_TP={m['input_tp']}"
           f":measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}"
           f":offset={m['target_offset']}:linear=true:print_format=summary")
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-y", "-i", args.src, "-map", "0",
           "-c:v", "copy", "-af", flt, "-ar", args.sample_rate, "-c:a", args.codec]
    if not args.codec.startswith("pcm") and args.codec != "flac":
        cmd += ["-b:a", args.bitrate]
    run(cmd + [args.dst])

    out = measure(args.dst, args.target, args.tp, args.lra)
    got_i, got_tp = float(out["input_i"]), float(out["input_tp"])
    print(f"output: {got_i:6.2f} LUFS  TP {got_tp:6.2f} dBTP  LRA {float(out['input_lra']):5.2f} LU")
    ok = abs(got_i - args.target) <= 1.0 and got_tp <= args.tp + 0.5
    if not ok:
        print("outside tolerance: input may be too dynamic for linear mode "
              "(loudnorm falls back to dynamic) or peaks limit the gain", file=sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
