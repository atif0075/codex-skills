#!/usr/bin/env python3
"""Create or verify an OTA release manifest for a firmware image.

create: hash the image and write a JSON manifest (version, size, sha256, hardware,
        minimum version allowed to install it, security counter, rollout percentage).
verify: re-hash the image, check size and digest, and refuse a downgrade relative to
        the version currently on the device (or a security counter below the device's).

This script does not sign anything. Sign the image with your bootloader's tool
(imgtool, espsecure, a KMS) and sign the manifest separately; then the device checks
both signatures before trusting any field here.

Usage:
  python3 ota_manifest.py create build/app.bin --version 1.4.0 --hw rev-b \
      [--min-version 1.2.0] [--security-counter 3] [--rollout 5] [--url https://...] \
      [-o manifest.json]
  python3 ota_manifest.py verify build/app.bin manifest.json --current 1.3.2 \
      [--current-counter 3] [--hw rev-b]

Exit codes: 0 ok, 1 verification failed, 2 bad input.
"""
import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone

SEMVER = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$")


def parse_version(text):
    m = SEMVER.match(text)
    if not m:
        raise ValueError(f"not a semantic version: {text!r}")
    major, minor, patch, pre = m.groups()
    # A release sorts after any pre-release of the same version.
    pre_key = (1,) if pre is None else (0,) + tuple(
        (0, int(p), "") if p.isdigit() else (1, 0, p) for p in pre.split(".")
    )
    return (int(major), int(minor), int(patch), pre_key)


def digest(path):
    h = hashlib.sha256()
    size = 0
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
            size += len(chunk)
    return size, h.hexdigest()


def cmd_create(a):
    parse_version(a.version)
    if a.min_version:
        if parse_version(a.min_version) > parse_version(a.version):
            raise ValueError("--min-version is newer than --version")
    if not 0 < a.rollout <= 100:
        raise ValueError("--rollout must be in 1..100")
    size, sha = digest(a.image)
    if size == 0:
        raise ValueError("image is empty")
    manifest = {
        "schema": 1,
        "version": a.version,
        "hardware": a.hw,
        "size": size,
        "sha256": sha,
        "min_version": a.min_version,
        "security_counter": a.security_counter,
        "rollout_percent": a.rollout,
        "url": a.url,
        "created": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    text = json.dumps(manifest, indent=2) + "\n"
    if a.output:
        with open(a.output, "w", encoding="utf-8") as fh:
            fh.write(text)
        print(f"wrote {a.output}: {a.version} {size} B sha256={sha[:16]}...")
    else:
        sys.stdout.write(text)
    return 0


def cmd_verify(a):
    with open(a.manifest, encoding="utf-8") as fh:
        m = json.load(fh)
    failures = []
    size, sha = digest(a.image)
    if size != m.get("size"):
        failures.append(f"size {size} != manifest {m.get('size')}")
    if sha != m.get("sha256"):
        failures.append("sha256 mismatch")
    if a.hw and m.get("hardware") != a.hw:
        failures.append(f"hardware {m.get('hardware')!r} does not match device {a.hw!r}")
    new = parse_version(m["version"])
    if a.current:
        cur = parse_version(a.current)
        if new <= cur:
            failures.append(f"version {m['version']} is not newer than current {a.current} (downgrade or reinstall)")
        if m.get("min_version") and cur < parse_version(m["min_version"]):
            failures.append(f"device {a.current} is below min_version {m['min_version']}: needs an intermediate release")
    if a.current_counter is not None and m.get("security_counter", 0) < a.current_counter:
        failures.append(f"security_counter {m.get('security_counter')} below device counter {a.current_counter}")
    for f in failures:
        print(f"FAIL  {f}")
    if failures:
        return 1
    print(f"OK    {m['version']} for {m.get('hardware')}: {size} B, sha256 matches")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create")
    c.add_argument("image")
    c.add_argument("--version", required=True)
    c.add_argument("--hw", required=True, help="hardware revision this image targets")
    c.add_argument("--min-version", help="oldest installed version allowed to jump to this one")
    c.add_argument("--security-counter", type=int, default=0)
    c.add_argument("--rollout", type=int, default=100, help="percent of fleet, 1..100")
    c.add_argument("--url")
    c.add_argument("-o", "--output")
    v = sub.add_parser("verify")
    v.add_argument("image")
    v.add_argument("manifest")
    v.add_argument("--current", help="version installed on the device")
    v.add_argument("--current-counter", type=int, help="device anti-rollback counter")
    v.add_argument("--hw")
    a = ap.parse_args()
    try:
        return cmd_create(a) if a.cmd == "create" else cmd_verify(a)
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
