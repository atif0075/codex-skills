---
name: android-play-release
description: Ships Android apps to Google Play - release signing with an upload key and Play App Signing, Android App Bundles built with Gradle, versionCode rules, R8 mapping and native symbols, 16 KB page-size checks for native libraries, bundletool testing, internal, closed, open and production tracks with staged rollouts, the new-account testing requirement, and Play Console policy declarations such as Data safety and sensitive permissions. Use when preparing a Play release, setting up signing, a bundle is rejected on upload, a policy warning arrives, or planning a staged rollout.
license: MIT
---

# Google Play release

Done well means: the bundle is signed with the upload key from a secret store, it passes
Play's checks on first upload (target API, 16 KB alignment, permissions declared), it
reaches testers on a test track before production, and production goes out as a staged
rollout someone is watching.

## Release gates

Uploading to Play, promoting a release, changing rollout percentage, halting a rollout
and submitting policy declarations all act on the user's live developer account. Prepare
the build and the notes, then get explicit confirmation before each of those steps.

## Inspect first

```bash
cat AGENTS.md 2>/dev/null
grep -nE 'applicationId|versionCode|versionName|targetSdk|minSdk|signingConfig|isMinifyEnabled|debugSymbolLevel' \
  app/build.gradle.kts
grep -n '<uses-permission\|foregroundServiceType' app/src/main/AndroidManifest.xml
ls fastlane/ .github/workflows/ 2>/dev/null
```

## Requirements that block uploads

| Requirement | Current rule | Check |
|---|---|---|
| Format | New apps must ship Android App Bundles (`.aab`) | `./gradlew bundleRelease` |
| Target API | Raised every year at the end of August (API 35 from 31 Aug 2025); check Play's current floor | `targetSdk` in Gradle |
| 16 KB page size | Since 1 Nov 2025, new apps and updates targeting Android 15+ need 16 KB-compatible native libraries | `python3 scripts/check_16kb_alignment.py app.aab` |
| versionCode | Strictly greater than every code ever uploaded for the package, max 2100000000 | Gradle / CI number |
| Signing | Upload key registered with Play App Signing | `keytool -printcert -jarfile app.aab` |

## Signing

Play App Signing holds the app signing key; you sign uploads with an upload key.

```bash
keytool -genkeypair -v -keystore upload.jks -alias upload \
  -keyalg RSA -keysize 2048 -validity 10000
```

```kotlin
// app/build.gradle.kts
android {
    signingConfigs {
        create("release") {
            storeFile = System.getenv("UPLOAD_KEYSTORE")?.let { file(it) }
            storePassword = System.getenv("UPLOAD_KEYSTORE_PASSWORD")
            keyAlias = System.getenv("UPLOAD_KEY_ALIAS")
            keyPassword = System.getenv("UPLOAD_KEY_PASSWORD")
        }
    }
    buildTypes {
        release {
            signingConfig = signingConfigs.getByName("release")
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            ndk { debugSymbolLevel = "FULL" }      // only if the app ships native code
        }
    }
}
```

- Keystores and passwords live in the CI secret store or a local `keystore.properties`
  that is gitignored. Never commit them, never echo them in logs, never paste them in chat.
- Back up the upload keystore. If it is lost or leaked, the account owner requests an
  upload key reset in Play Console; that is slow, so prevent it.
- Generating keys and editing signing config is local work; registering or resetting
  keys in Play Console is the user's action.

## Build and test the bundle

```bash
./gradlew clean bundleRelease
python3 scripts/check_16kb_alignment.py app/build/outputs/bundle/release/app-release.aab
keytool -printcert -jarfile app/build/outputs/bundle/release/app-release.aab   # upload cert, not debug

# Install what Play would deliver to a connected device (bundletool from Maven/GitHub releases)
bundletool build-apks --bundle=app/build/outputs/bundle/release/app-release.aab \
  --output=build/app.apks --connected-device \
  --ks="$UPLOAD_KEYSTORE" --ks-key-alias=upload --ks-pass=env:UPLOAD_KEYSTORE_PASSWORD
bundletool install-apks --apks=build/app.apks
```

The script reads every native library in an AAB, APK, directory or single `.so`, fails
64-bit libraries whose `PT_LOAD` alignment is under 16 KB, and for APKs also fails
uncompressed 64-bit libraries that are not 16 KB aligned in the zip. Fixes: NDK r28+
(16 KB by default), `-Wl,-z,max-page-size=16384` for older NDKs, AGP 8.5.1+ for zip
alignment, and updated versions of SDKs that ship prebuilt `.so` files (the usual
culprits). Test on the Android 15+ 16 KB emulator image.

Smoke-test the release build: R8 removes classes used only via reflection (JSON models,
DI), and crashes there show up only in release.

## Tracks

| Track | Audience | Review | Use for |
|---|---|---|---|
| Internal testing | Up to 100 testers by email list | Fast, usually minutes | Every release candidate |
| Closed testing | Lists or Google Groups | Standard review | Beta programmes, required pre-launch testing |
| Open testing | Anyone with the listing link | Standard review | Public beta |
| Production | Everyone in selected countries | Standard review | Staged rollout |

New personal developer accounts (created after 13 Nov 2023) must run a closed test with
at least 12 opted-in testers for 14 consecutive days before they can apply for production
access. Plan this into the first launch date.

## Staged rollout

```
- [ ] Release candidate on internal track, smoke-tested on low-end and latest Android
- [ ] Release notes per language (500 chars each)
- [ ] Policy declarations current (below)
- [ ] Promote to production at 5-10% (user confirmed)
- [ ] Watch Android vitals: user-perceived crash rate and ANR rate vs previous release
      (Play's bad-behaviour thresholds: 1.09% crashes, 0.47% ANRs overall)
- [ ] Increase 10% -> 25% -> 50% -> 100% over days, each step confirmed
- [ ] Halt the rollout if vitals regress; fix with a higher versionCode
```

Halting stops new installs of the release; users who already updated keep it. There is
no rollback to a lower versionCode: ship a fixed build.

## Automating uploads

Use the Play Developer API through one tool: Gradle Play Publisher
(`com.github.triplet.play`, `./gradlew publishReleaseBundle`), fastlane `supply`
(`$mobile-ci-fastlane`), or a CI action. The service account needs only the release
permissions for this app. Default automation to the internal track; promotion to
production stays a human decision.

## Policy declarations in Play Console

| Trigger in the app | Declaration |
|---|---|
| Any data collected or shared (including by SDKs: analytics, ads, crash) | Data safety form matching actual SDK behaviour |
| Accounts can be created | In-app account deletion plus a web link for deletion requests |
| `ACCESS_BACKGROUND_LOCATION`, SMS/Call Log, `QUERY_ALL_PACKAGES`, `MANAGE_EXTERNAL_STORAGE` | Permission declaration form with core-use justification and video |
| Foreground services (targetSdk 34+) | `foregroundServiceType` in manifest plus FGS declaration |
| `READ_MEDIA_IMAGES` / `READ_MEDIA_VIDEO` | Allowed only for core broad-access use; otherwise use the Android photo picker |
| Ads SDK present | "Contains ads" declaration |
| Children in target audience | Families policy requirements and certified ad SDKs |

Removing a sensitive permission you do not need is faster than any declaration. Draft
declaration answers for the user to review; they submit them.

## Gotchas

- `versionCode` collisions across flavors or ABI splits: derive codes deterministically
  (e.g. base code times 10 plus variant digit) and never reuse one, even for a failed upload.
- Debug-signed bundles are rejected; check the certificate before uploading.
- Merged manifest permissions come from libraries too. Inspect
  `app/build/intermediates/merged_manifests/` (or the Merged Manifest tab) and remove
  unwanted ones with `tools:node="remove"`.
- Upload R8 mapping for the exact build: mapping is embedded in the AAB; builds rebuilt
  later produce different mappings.
- Changing `applicationId` creates a different app on Play; it is not a rename.

## Report template

```markdown
**Build:** com.acme.app 2.4.0 (versionCode 20400), targetSdk 35, minSdk 24
**Checks:** check_16kb_alignment.py OK (6 arm64/x86_64 libs); upload cert SHA-256 matches Play; release smoke test on Pixel 8 + Galaxy A15
**Track:** internal (uploaded after confirmation); production rollout plan 10% -> 25% -> 50% -> 100%
**Policy:** Data safety updated for new crash SDK; READ_MEDIA_IMAGES removed in favour of photo picker
**Open items:** awaiting go-ahead to promote to production
```
