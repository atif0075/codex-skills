#!/usr/bin/env python3
"""Pre-upload checks for an iOS build's Info.plist and privacy manifest.

Usage:
  python3 preflight_plist.py <App.ipa | App.xcarchive | App.app | Info.plist>
                             [--previous-build N] [--expect-version X.Y.Z]

Reads the built Info.plist (binary or XML) with plistlib, checks the fields App Store
Connect and App Review most often reject, and exits 1 if any ERROR is found.
Standard library only.
"""
from __future__ import annotations

import argparse
import plistlib
import re
import sys
import zipfile
from pathlib import Path

# Usage-description keys that, when present, must be meaningful.
USAGE_KEYS = [
    "NSCameraUsageDescription", "NSMicrophoneUsageDescription",
    "NSPhotoLibraryUsageDescription", "NSPhotoLibraryAddUsageDescription",
    "NSLocationWhenInUseUsageDescription", "NSLocationAlwaysAndWhenInUseUsageDescription",
    "NSContactsUsageDescription", "NSCalendarsFullAccessUsageDescription",
    "NSCalendarsWriteOnlyAccessUsageDescription", "NSRemindersFullAccessUsageDescription",
    "NSBluetoothAlwaysUsageDescription", "NSFaceIDUsageDescription",
    "NSMotionUsageDescription", "NSHealthShareUsageDescription",
    "NSHealthUpdateUsageDescription", "NSSpeechRecognitionUsageDescription",
    "NSUserTrackingUsageDescription", "NSLocalNetworkUsageDescription",
]
PLACEHOLDER = re.compile(r"^(todo|tbd|test|usage|description|\$\(.*\)|lorem.*)$", re.I)


def load(target: Path) -> tuple[dict, bool | None]:
    """Return (info_plist, has_privacy_manifest or None if unknown)."""
    if target.suffix == ".ipa":
        with zipfile.ZipFile(target) as z:
            names = z.namelist()
            info = [n for n in names if re.fullmatch(r"Payload/[^/]+\.app/Info\.plist", n)]
            if not info:
                raise SystemExit("ERROR: no Payload/*.app/Info.plist inside the ipa")
            app_dir = info[0].rsplit("/", 1)[0] + "/"
            has_manifest = f"{app_dir}PrivacyInfo.xcprivacy" in names
            return plistlib.loads(z.read(info[0])), has_manifest
    if target.suffix == ".xcarchive":
        apps = list((target / "Products" / "Applications").glob("*.app"))
        if not apps:
            raise SystemExit("ERROR: no Products/Applications/*.app in the archive")
        target = apps[0]
    if target.suffix == ".app":
        with open(target / "Info.plist", "rb") as f:
            return plistlib.load(f), (target / "PrivacyInfo.xcprivacy").exists()
    with open(target, "rb") as f:
        return plistlib.load(f), None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("target", type=Path)
    ap.add_argument("--previous-build", help="last build number uploaded for this version")
    ap.add_argument("--expect-version", help="marketing version you intend to ship")
    args = ap.parse_args()

    info, has_manifest = load(args.target)
    errors: list[str] = []
    warnings: list[str] = []

    bundle_id = info.get("CFBundleIdentifier", "")
    version = str(info.get("CFBundleShortVersionString", ""))
    build = str(info.get("CFBundleVersion", ""))

    if not bundle_id or "$(" in bundle_id:
        errors.append(f"CFBundleIdentifier unresolved: {bundle_id!r}")
    if not re.fullmatch(r"\d+(\.\d+){0,2}", version):
        errors.append(f"CFBundleShortVersionString must be 1-3 dot-separated integers, got {version!r}")
    if not re.fullmatch(r"\d+(\.\d+){0,2}", build):
        errors.append(f"CFBundleVersion must be 1-3 dot-separated integers, got {build!r}")
    if args.expect_version and version != args.expect_version:
        errors.append(f"version is {version}, expected {args.expect_version}")
    if args.previous_build and re.fullmatch(r"\d+(\.\d+){0,2}", build):
        cur = tuple(int(p) for p in build.split("."))
        prev = tuple(int(p) for p in args.previous_build.split("."))
        if cur <= prev:
            errors.append(f"build {build} is not greater than previous build {args.previous_build}")

    if "ITSAppUsesNonExemptEncryption" not in info:
        warnings.append("ITSAppUsesNonExemptEncryption missing: every upload will ask the export-compliance question")

    for key in USAGE_KEYS:
        if key in info:
            text = str(info[key]).strip()
            if not text or PLACEHOLDER.match(text):
                errors.append(f"{key} is empty or a placeholder: {text!r}")
            elif len(text) < 25:
                warnings.append(f"{key} is very short ({text!r}); App Review expects the user benefit explained")

    ats = info.get("NSAppTransportSecurity", {})
    if isinstance(ats, dict) and ats.get("NSAllowsArbitraryLoads"):
        warnings.append("NSAllowsArbitraryLoads is true: be ready to justify it in review")

    if has_manifest is False:
        warnings.append("PrivacyInfo.xcprivacy not found in the app bundle (required-reason APIs need one)")
    elif has_manifest is None:
        warnings.append("privacy manifest not checked (pass the .app, .ipa or .xcarchive to check it)")

    print(f"{bundle_id}  version {version} ({build})  min OS {info.get('MinimumOSVersion', '?')}")
    for w in warnings:
        print(f"WARN:  {w}")
    for e in errors:
        print(f"ERROR: {e}")
    print("RESULT:", "FAIL" if errors else "OK", f"({len(errors)} errors, {len(warnings)} warnings)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
