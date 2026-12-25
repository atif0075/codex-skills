---
name: mobile-deep-links
description: Sets up and debugs iOS universal links, Android App Links, custom URL schemes and deferred deep links - apple-app-site-association and assetlinks.json hosting, associated domains entitlements, autoVerify intent filters, Play App Signing fingerprints, a single in-app URL router, and post-install attribution after Firebase Dynamic Links shut down. Includes a validator script for both association files. Use when links open the browser instead of the app, when adding a new linkable path, or when replacing Dynamic Links.
license: MIT
---

# Mobile deep links

Done well means: every shareable https URL opens the right screen in the installed app on
both platforms, falls back to a working web page when the app is absent, survives install
when that matters, and is parsed by one router that treats the URL as untrusted input.

## Before changing anything

1. Read `AGENTS.md`, then find the current link handling: SwiftUI `.onOpenURL`, scene
   delegate `scene(_:continue:)`, Android intent filters in `AndroidManifest.xml`, Expo or
   React Navigation linking config, and any third-party SDK (Branch, AppsFlyer, Adjust).
2. List every domain and path the product shares (emails, SMS, QR codes, marketing pages).
3. Fetch the live association files (needs network) and run the validator below.
4. Collect identities: Apple Team ID and bundle ID per target; Android application ID and
   the SHA-256 of the Play App Signing key from Play Console > Test and release > App
   integrity, plus upload and debug keys if those builds must verify.

## Choose the mechanism

| Need | Use | Avoid |
|---|---|---|
| Links shared on the web, email, SMS | Universal links + App Links on https | Custom schemes (no verification, any app can claim them) |
| OAuth redirect back into the app | `ASWebAuthenticationSession` callback scheme / Android App Link or claimed https redirect | Embedded web views |
| App-to-app handoff you control | Custom scheme as a secondary path | Relying on it from untrusted sources |
| Open the right screen after a fresh install | Deferred deep link (see below) | Device fingerprinting |

## iOS universal links

Serve `https://<domain>/.well-known/apple-app-site-association` with HTTP 200, no
redirects, `Content-Type: application/json`, no file extension, under 128 KB.

```json
{
  "applinks": {
    "details": [
      {
        "appIDs": ["ABCDE12345.com.example.shop"],
        "components": [
          { "/": "/account/delete*", "exclude": true, "comment": "web only" },
          { "/": "/p/*" },
          { "/": "/orders/*", "?": { "ref": "?*" } }
        ]
      }
    ]
  }
}
```

- Components are evaluated in order; put `exclude` rules before broader includes.
- Add `applinks:example.com` (and `applinks:www.example.com` if used) to the
  `com.apple.developer.associated-domains` entitlement of the app target.
- Apple fetches the file through its CDN, not from the device, so changes can take hours
  to appear and the CDN must be able to reach the host (no IP allowlists, no auth). For
  staging, use `applinks:staging.example.com?mode=developer` on devices with Associated
  Domains Development enabled in Developer settings.
- Handle the link in SwiftUI with `.onOpenURL { router.open($0) }`, or in UIKit via
  `NSUserActivityTypeBrowsingWeb` in both `scene(_:willConnectTo:options:)` (cold start)
  and `scene(_:continue:)` (warm).

## Android App Links

```xml
<intent-filter android:autoVerify="true">
    <action android:name="android.intent.action.VIEW" />
    <category android:name="android.intent.category.DEFAULT" />
    <category android:name="android.intent.category.BROWSABLE" />
    <data android:scheme="https" android:host="example.com" android:pathPrefix="/p/" />
</intent-filter>
```

Serve `https://example.com/.well-known/assetlinks.json`:

```json
[{
  "relation": ["delegate_permission/common.handle_all_urls"],
  "target": {
    "namespace": "android_app",
    "package_name": "com.example.shop",
    "sha256_cert_fingerprints": ["<Play App Signing key SHA-256>", "<upload or debug key SHA-256>"]
  }
}]
```

- Every host in every `autoVerify` filter must verify; one failing host historically
  disabled verification for the whole app, so keep link hosts in a dedicated filter.
- Since Android 12, unverified https links open in the browser, not a chooser. A missing
  Play signing fingerprint is the top cause of "works from Android Studio, not from Play".
- Read the URI in `onCreate` and `onNewIntent` (or Compose Navigation `deepLinks`), and
  set `launchMode` so a second link does not stack duplicate activities.

## One router

Parse every entry point (universal link, App Link, scheme, notification payload, widget
URL, shortcut) into a typed route, then navigate. Nothing else interprets URLs.

```swift
enum Route: Equatable { case product(id: String), order(id: String), home }

func route(for url: URL) -> Route {
    let parts = url.pathComponents.filter { $0 != "/" }
    switch (parts.first, parts.dropFirst().first) {
    case ("p", let id?) where id.range(of: #"^[A-Za-z0-9_-]{1,64}$"#, options: .regularExpression) != nil:
        return .product(id: id)
    case ("orders", let id?): return .order(id: id)
    default: return .home
    }
}
```

- Validate IDs and parameters; unknown paths go home or to a web fallback, never crash.
- A link never performs a state-changing action by itself (payments, deletes, follows).
  Navigate to a screen and let the user confirm.
- If the route needs login, store the pending route, authenticate, then resume it.
- Keep the route table shared with the web so the same URL renders on both.

## Deferred deep links

Firebase Dynamic Links was shut down in August 2025; any `*.page.link` URL is dead.

| Option | When |
|---|---|
| Attribution provider (Branch, AppsFlyer OneLink, Adjust) | Marketing needs campaign attribution across both stores |
| Android Play Install Referrer API | Pass a route in the Play Store `referrer` parameter; read once on first launch; deterministic |
| iOS first-launch handoff | No deterministic API. Ask the user to tap "Continue" on a web page that sets a short-lived code, or use App Clips for instant flows |

Do not fingerprint devices (IP plus user agent) yourself; it violates Apple's tracking rules
without ATT consent and is unreliable. Clipboard reads trigger a visible paste prompt on iOS.

## Validator script

```bash
python3 scripts/check_link_files.py aasa https://example.com/.well-known/apple-app-site-association --app-id ABCDE12345.com.example.shop
python3 scripts/check_link_files.py assetlinks https://example.com/.well-known/assetlinks.json --package com.example.shop --sha256 14:6D:...:E5
python3 scripts/check_link_files.py aasa web/public/.well-known/apple-app-site-association   # local file, offline
```

It refuses redirects, checks status and Content-Type, validates structure, app ID and
fingerprint formats, and warns about exclude ordering and single-fingerprint asset links.
Exit code 1 means a blocking error.

## Device checks

```bash
# Android: state of verification for each host, then force a re-check
adb shell pm get-app-links com.example.shop
adb shell pm verify-app-links --re-verify com.example.shop
adb shell am start -W -a android.intent.action.VIEW -d "https://example.com/p/42" com.example.shop

# iOS simulator: open a URL as if tapped
xcrun simctl openurl booted "https://example.com/p/42"
```

On iOS devices, test from Notes or Messages: typing the URL into Safari's address bar, or
tapping a same-domain link inside Safari, intentionally stays in the browser.

## Gotchas

- Long-press "Open in Safari" on a universal link makes iOS remember that choice for the
  domain; the user restores it from the banner at the top of the page.
- In-app browsers (social apps) often block universal links; give the web fallback an
  "Open in app" button pointing at the same https URL.
- Sub-domains need their own entries and their own hosted files.
- Changing a CDN, WAF or redirect rule on the marketing site can silently break links;
  add the validator to the web deploy pipeline.

## Output

```markdown
**Domains:** <host -> AASA ok/err, assetlinks ok/err>
**Routes:** <URL pattern -> screen, auth needed, web fallback>
**Deferred:** <provider or referrer approach>
**Tested:** <platform, entry point (Notes, Gmail, QR), cold/warm> -> opened screen
```
