---
name: ios-app-store-release
description: Takes an iOS app from archive to App Store - certificates and provisioning with automatic or manual signing, App Store Connect API keys, xcodebuild archive and exportArchive with ExportOptions.plist, Info.plist and privacy manifest preflight, TestFlight internal and external testing, App Review guideline traps, phased release and expedited fixes. Use when signing fails, preparing a TestFlight build, a build is stuck in processing or rejected at upload, answering an App Review rejection, or planning a production release.
license: MIT
---

# iOS App Store release

Done well means: the archive is signed reproducibly (not "it works on my Mac"), the
build passes upload validation the first time, testers get it through TestFlight before
users do, review sees a complete app with working demo access, and production rolls out
in phases with someone watching crashes.

## Release gates

Uploading, submitting for review and releasing are outward-facing actions under the
user's developer account. Prepare everything, then ask for explicit confirmation before:
uploading a build, submitting for review, releasing to users, or changing phased release.

## Inspect first

```bash
cat AGENTS.md 2>/dev/null
xcodebuild -version                                  # uploads need Xcode 26+ (iOS 26 SDK) since 28 Apr 2026
xcodebuild -list -project App.xcodeproj
xcodebuild -showBuildSettings -scheme App -configuration Release | \
  grep -E 'PRODUCT_BUNDLE_IDENTIFIER|MARKETING_VERSION|CURRENT_PROJECT_VERSION|CODE_SIGN_STYLE|DEVELOPMENT_TEAM|PROVISIONING_PROFILE'
security find-identity -v -p codesigning             # installed signing identities
ls fastlane/ 2>/dev/null                             # existing automation: use mobile-ci-fastlane
```

The minimum Xcode/SDK for uploads rises every spring; check Apple's upcoming
requirements page when a new year's cycle starts. The deployment target can stay lower.

## Signing

| Situation | Choose |
|---|---|
| Single developer or small team, Xcode Cloud, or local releases | Automatic signing (`CODE_SIGN_STYLE = Automatic`) with `-allowProvisioningUpdates` |
| CI with several apps/extensions and shared certificates | Manual signing, profiles managed by fastlane match or an equivalent store |
| Enterprise / ad hoc distribution | Separate profiles and export method; never mix with App Store profiles |

- Each target (app, widget, notification service extension, watch app) needs its own
  App ID and profile with matching entitlements. A missing extension profile is the most
  common export failure.
- Capabilities (push, App Groups, Associated Domains, iCloud) must be enabled on the App
  ID and present in the `.entitlements` file; mismatches fail at export or upload.
- Use an App Store Connect API key (`.p8`, key ID, issuer ID) for CLI and CI auth. Store
  it in the CI secret store; never commit it or print it.

## Version and build numbers

- `MARKETING_VERSION` (CFBundleShortVersionString): what users see, `2.4.0`.
- `CURRENT_PROJECT_VERSION` (CFBundleVersion): must increase for every upload of the
  same version. Use CI run number or `agvtool next-version -all` (requires
  `VERSIONING_SYSTEM = apple-generic`).

## Archive and upload

```bash
xcodebuild archive \
  -scheme App -configuration Release \
  -destination 'generic/platform=iOS' \
  -archivePath build/App.xcarchive \
  -allowProvisioningUpdates \
  -authenticationKeyPath "$ASC_KEY_PATH" \
  -authenticationKeyID "$ASC_KEY_ID" \
  -authenticationKeyIssuerID "$ASC_ISSUER_ID"
```

`ExportOptions.plist`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>method</key><string>app-store-connect</string>
  <key>destination</key><string>export</string>   <!-- "upload" sends straight to App Store Connect -->
  <key>teamID</key><string>ABCDE12345</string>
  <key>signingStyle</key><string>automatic</string>
  <key>uploadSymbols</key><true/>
  <key>manageAppVersionAndBuildNumber</key><false/>
</dict>
</plist>
```

```bash
xcodebuild -exportArchive -archivePath build/App.xcarchive \
  -exportOptionsPlist ExportOptions.plist -exportPath build/export \
  -allowProvisioningUpdates -authenticationKeyPath "$ASC_KEY_PATH" \
  -authenticationKeyID "$ASC_KEY_ID" -authenticationKeyIssuerID "$ASC_ISSUER_ID"
```

Export first, run the preflight below, then upload: after confirmation, rerun the export
with `destination` set to `upload`, or use the Transporter app. Older Xcode used method
`app-store`; current Xcode names it `app-store-connect`.

Archiving needs macOS with Xcode; uploading needs network. In a sandbox, prepare the
commands and ask the user to run or approve them.

## Preflight

```bash
python3 scripts/preflight_plist.py build/export/App.ipa --previous-build 311 --expect-version 2.4.0
```

The script reads the built Info.plist and checks: bundle ID resolved, version and build
format, build number greater than the last upload, export-compliance key present, usage
description strings not empty or placeholders, arbitrary-loads ATS exceptions, and a
`PrivacyInfo.xcprivacy` in the app bundle. It exits 1 on errors. Also check by hand:

- Privacy manifest: declares required-reason APIs your code and SDKs use
  (`UserDefaults`, file timestamps, system boot time, disk space). Third-party SDKs on
  Apple's list must ship their own signed manifests.
- `ITSAppUsesNonExemptEncryption = NO` if the app only uses OS-provided HTTPS/crypto.
- App Privacy answers in App Store Connect match what the app and its SDKs collect.
- Age rating questionnaire answered in its current form.

## TestFlight

| Group | Limit | Review | Use for |
|---|---|---|---|
| Internal | up to 100 App Store Connect users | none | Team smoke tests within minutes of processing |
| External | up to 10,000 by email or public link | Beta App Review for the first build of a version | Customers, beta programme |

Builds expire after 90 days. Provide "What to Test" notes per build. Processing usually
takes minutes; if a build disappears or shows "Invalid Binary", check the email from App
Store Connect for the exact ITMS error.

## App Review traps

| Guideline area | What gets rejected | Prevent it |
|---|---|---|
| 2.1 App completeness | Crashes, placeholder content, broken links, login reviewers cannot pass | Demo account with sample data in review notes; test on a clean install |
| 2.3 Accurate metadata | Screenshots not showing the app in use, keyword stuffing | Real UI screenshots for each required device size |
| 3.1.1 In-app purchase | Digital goods sold outside IAP where not permitted | Follow current storefront rules; see `$in-app-purchases` |
| 4.8 Login services | Third-party social login without a privacy-focused alternative | Offer Sign in with Apple or an equivalent option |
| 5.1.1 Data collection | Permission prompts without clear purpose; forced sign-in for non-account features | Explain benefit in usage strings; allow guest use where possible |
| 5.1.1(v) Account deletion | Account creation without in-app deletion | Provide in-app account deletion that actually deletes |
| 4.2 Minimum functionality | Thin web wrappers | Native value beyond the website |

Responding to a rejection: quote the guideline, fix the issue or explain precisely in
Resolution Center why the app complies, and attach a screen recording when behaviour is
the question. Draft the reply for the user; do not send it without their approval.

## Production release

```
- [ ] Build N passed internal TestFlight on oldest and newest supported iOS
- [ ] Release notes, screenshots and privacy answers updated in App Store Connect
- [ ] Submitted for review (user confirmed)
- [ ] Release mode chosen: manual release after approval is safest
- [ ] Phased release on (7 days: 1%, 2%, 5%, 10%, 20%, 50%, 100%)
- [ ] Crash-free sessions and key metrics watched for 24-48 h at each step
- [ ] Pause phased release if crash rate rises (can pause, total up to 30 days)
```

Phased release only affects automatic updates; anyone can download the new version
manually. For a critical bug after release, ship a fixed build and request an expedited
review with a factual explanation; do not rely on it being granted.

## Gotchas

- Bitcode is gone; any `ENABLE_BITCODE = YES` leftovers or old SDK flags should be removed.
- Upload fails with "Missing Purpose String" when a linked SDK references a protected API:
  the key is needed even if your code never calls it.
- An expired distribution certificate breaks only new builds; shipped apps keep working.
  Revoking it does not remove apps from sale, but it does invalidate profiles using it.
- Missing dSYMs mean unsymbolicated crash reports; keep `uploadSymbols` on and archive
  the `.xcarchive` for each release.
- Build numbers are per marketing version in App Store Connect but must still be unique
  per upload; reusing one fails after a long upload.

## Report template

```markdown
**Build:** App 2.4.0 (312), Xcode 26.1, iOS deployment target 17.0
**Signing:** automatic, team ABCDE12345, API key auth; 3 targets (app, widget, notification ext)
**Preflight:** preflight_plist.py OK; privacy manifest present; encryption exempt
**TestFlight:** internal group "Core" (uploaded after user confirmation)
**Next:** external beta review, then submit 2.4.0 with phased release (awaiting go-ahead)
```
