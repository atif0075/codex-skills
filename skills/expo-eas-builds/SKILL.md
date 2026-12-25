---
name: expo-eas-builds
description: Configures and runs Expo Application Services - eas.json build profiles, EAS Build for development, preview and store binaries, EAS Submit to App Store Connect and Google Play, EAS Update over-the-air releases with channels, branches, runtimeVersion policies, percentage rollouts and rollbacks, plus EAS environment variables and CI tokens. Use when setting up eas.json, shipping a TestFlight or Play internal build, publishing or rolling back an OTA update, or debugging an update that devices never receive.
license: MIT
---

# EAS Build, Submit and Update

Done well means: each binary comes from a named profile with a fixed channel and
environment, OTA updates only ever reach binaries with a matching native runtime, and
every production publish has a rollout plan and a tested rollback.

## Inspect first

```bash
cat AGENTS.md 2>/dev/null
cat eas.json
npx expo config --type public | grep -iE 'runtimeVersion|updates|version'
npx eas-cli@latest whoami          # needs network and a logged-in account or EXPO_TOKEN
```

EAS commands talk to Expo's servers. In a sandbox with network off, prepare config and
commands, then ask the user to run them or approve network access.

## Profiles

```json
{
  "cli": { "version": ">= 16.0.0", "appVersionSource": "remote" },
  "build": {
    "base": { "node": "22.14.0" },
    "development": {
      "extends": "base",
      "developmentClient": true,
      "distribution": "internal",
      "environment": "development",
      "channel": "development"
    },
    "preview": {
      "extends": "base",
      "distribution": "internal",
      "environment": "preview",
      "channel": "preview",
      "android": { "buildType": "apk" }
    },
    "production": {
      "extends": "base",
      "environment": "production",
      "channel": "production",
      "autoIncrement": true
    }
  },
  "submit": {
    "production": {
      "ios": { "ascAppId": "1234567890" },
      "android": { "track": "internal", "releaseStatus": "draft" }
    }
  }
}
```

- `appVersionSource: "remote"` plus `autoIncrement` lets EAS own build numbers
  (`buildNumber` / `versionCode`), so two machines never upload the same number. Seed it
  once with `eas build:version:set` if the store already has higher numbers.
- `distribution: "internal"` produces ad hoc / APK builds for testers; iOS internal builds
  need registered devices (`eas device:create`).
- Keep `channel` in the build profile. The channel is baked into the binary and decides
  which updates it can receive.

## Environment variables and secrets

```bash
eas env:create --environment production --name SENTRY_AUTH_TOKEN --value "..." --visibility secret
eas env:list --environment preview
eas env:pull --environment development        # writes .env.local for local dev
```

- `EXPO_PUBLIC_*` values are inlined into the JS bundle and visible to anyone; use them
  only for public config. Build-time secrets (Sentry upload tokens, private registry
  tokens) use `secret` visibility and no `EXPO_PUBLIC_` prefix.
- For EAS Update, the same `--environment` must be passed when publishing, or the update
  bundle is built with different values from the binary.
- Never print secret values in logs or reports; do not paste them into chat.

## Builds

| Goal | Command |
|---|---|
| Dev client for simulators/devices | `eas build -p ios --profile development` |
| Tester build | `eas build -p all --profile preview` |
| Store build | `eas build -p all --profile production` |
| Store build, then submit | `eas build -p ios --profile production --auto-submit` |
| Reproduce a cloud failure locally | `eas build -p android --profile production --local` |
| CI (non-interactive) | `EXPO_TOKEN=... eas build -p all --profile production --non-interactive --no-wait` |

- Let EAS manage iOS credentials unless the team already has a certificate process
  (`eas credentials` to inspect). Android: back up the upload keystore before anything else;
  losing it means a Play upload-key reset.
- Cloud build failing? Open the build log phase that failed (install, prebuild, pods,
  Gradle, Xcode). Most failures reproduce with `npx expo prebuild --clean` plus a local
  native build.
- EAS Workflows (`.eas/workflows/*.yml`) can chain fingerprint, build, submit and update
  jobs on Expo's runners; GitHub Actions with `expo/expo-github-action` is the other common route.

## Submit

```bash
eas submit -p ios --latest --profile production       # App Store Connect -> TestFlight
eas submit -p android --latest --profile production   # Play track from eas.json
```

Submitting uploads to the store under the user's account. Confirm with the user before
running submit, and before changing any Android track to `production` or `releaseStatus`
to `completed`. iOS uses an App Store Connect API key; Android needs a Google service
account JSON with release permissions. Store-side release steps belong to
`$ios-app-store-release` and `$android-play-release`.

## OTA updates

### runtimeVersion is the safety interlock

An update is delivered only to binaries whose `runtimeVersion` matches exactly.

| Policy | Runtime changes when | Choose when |
|---|---|---|
| `{ "policy": "fingerprint" }` | Any native-affecting input changes (deps, plugins, config) | Default: safest automatic option |
| `{ "policy": "appVersion" }` | You bump `version` | Team reliably bumps version on native change |
| Fixed string `"1.4.0"` | You edit it | Bare projects with their own process |

`eas fingerprint:compare` shows what changed between two builds. If the fingerprint
changed, the change needs a new binary, not an update.

### What an update may contain

JS, styles, images and other assets. Not: new native modules, permission strings, app
icon, splash, bundle ID, entitlements, or SDK upgrades. Updates must also stay within store
rules on downloaded code: bug fixes and incremental features, not a different app.

### Publish, roll out, roll back

```bash
eas update --channel production --environment production \
  --message "Fix checkout total rounding" --rollout-percentage 10
eas update:edit                         # raise the rollout percentage
eas update:revert-update-rollout        # abandon a rollout in progress
eas update:rollback                     # roll a branch back to a previous or the embedded update
eas update:list --branch production
```

Production publishes are outward-facing: confirm channel, message and rollout percentage
with the user first. Start at 10% or less, watch crash and error rates for the new update
group, then raise.

Check the app actually applies updates: by default `expo-updates` fetches on launch and
applies on the *next* cold start. For critical fixes, call `Updates.checkForUpdateAsync()`,
`Updates.fetchUpdateAsync()`, then prompt and `Updates.reloadAsync()`.

## Debugging "the update never arrives"

```
- [ ] Binary's channel (build profile) matches the channel you published to
- [ ] Channel points at the branch you published (eas channel:view production)
- [ ] runtimeVersion of the update equals the binary's (eas update:list shows both)
- [ ] Platform included (did you publish with -p ios only?)
- [ ] App was cold-started twice (download, then apply)
- [ ] Not a debug/dev build: development builds load from the dev server, not EAS Update
- [ ] expo-updates is installed and updates.url is in the resolved config
```

## Gotchas

- Bumping a native dependency and publishing an OTA update with `appVersion` policy but
  no version bump crashes old binaries on launch. Prefer the fingerprint policy.
- `autoIncrement` with `appVersionSource: "local"` writes to app.json in CI; the change is
  lost unless committed. Use remote versioning.
- Preview builds on the `production` channel receive production updates (and vice
  versa). Never share channels between tester and store builds.
- An update published from a dirty working tree ships uncommitted code. Require a clean
  `git status` before `eas update` in production.
- Android APKs from `buildType: apk` cannot be uploaded to Play; production must be AAB.

## Verification

- `eas build:list --limit 5` shows the expected profile, channel and runtime per build.
- Install the preview build, publish a visible change to `preview`, cold-start twice,
  confirm it appears. Then `eas update:rollback` and confirm it disappears.
- For production updates, compare error rate of the new update group against the
  previous one before raising the rollout above the first step.

## Report template

```markdown
**Profile:** production (channel production, environment production, runtime fingerprint a1b2c3)
**Builds:** iOS 2.4.0 (312) and Android 2.4.0 (10312), EAS build IDs ...
**Submitted:** iOS to TestFlight; Android to internal track as draft (user confirmed)
**Update:** "Fix checkout total rounding", 10% rollout, group ID ...
**Rollback plan:** eas update:revert-update-rollout, tested on preview channel
```
