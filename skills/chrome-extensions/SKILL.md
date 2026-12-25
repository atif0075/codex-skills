---
name: chrome-extensions
description: Builds and reviews Chrome Manifest V3 extensions - manifest.json, an event-driven background service worker that survives termination, content scripts in isolated or main world, message passing, chrome.storage, minimal and optional permissions, declarativeNetRequest, side panels, offscreen documents, and Playwright testing - with a bundled manifest linter. Use when creating a browser extension, migrating from Manifest V2, debugging a service worker that loses state or a content script that cannot reach the page, or preparing a Chrome Web Store submission.
license: MIT
---

# Chrome extensions (Manifest V3)

A shippable extension requests the fewest permissions that make it work, keeps no state
in service-worker globals, registers every listener synchronously at startup, ships all
code in the package (no remote scripts), and has been loaded unpacked, exercised, and
linted before anyone talks about the Web Store.

## Before writing code

1. Read `AGENTS.md` and `package.json`. Note the tooling: plain files, WXT, Plasmo, or
   Vite with CRXJS. With a bundler, the manifest may be generated (WXT builds it from
   `wxt.config.ts` and entrypoint files); edit the source, then lint the built output.
2. Write down the single purpose (the Web Store requires one) and the user-visible
   surfaces: toolbar popup, side panel, options page, context menu, content UI.
3. For each feature, write the minimum permission it needs (table below) before coding.
4. Lint the manifest whenever it changes:

```bash
python3 scripts/check_manifest.py <extension-dir-or-dist>
```

   It flags MV2 leftovers (`browser_action`, `background.scripts`, string CSP), host
   patterns in `permissions`, `webRequestBlocking`, missing referenced files, remote
   code URLs, broad host access, sensitive permissions, and Web Store length limits.
   Exit 1 means errors remain.

## Manifest skeleton

```json
{
  "manifest_version": 3,
  "name": "Page Notes",
  "version": "1.0.0",
  "description": "Attach private notes to any page and find them again later.",
  "icons": { "16": "icons/16.png", "48": "icons/48.png", "128": "icons/128.png" },
  "action": { "default_title": "Page Notes", "default_popup": "popup.html" },
  "background": { "service_worker": "background.js", "type": "module" },
  "permissions": ["storage", "activeTab", "scripting", "contextMenus"],
  "optional_host_permissions": ["https://*/*"],
  "commands": {
    "_execute_action": { "suggested_key": { "default": "Ctrl+Shift+Y", "mac": "Command+Shift+Y" } }
  }
}
```

## Permissions: ask for less

| Feature | Minimum permission |
|---|---|
| Act on the current tab after the user clicks the icon, shortcut or menu | `activeTab` (+ `scripting` to inject) |
| Always run on specific sites | `content_scripts.matches` / `host_permissions` for those hosts only |
| Run on any site the user chooses | `optional_host_permissions` + `chrome.permissions.request()` from a user gesture |
| Persist settings or data | `storage` |
| Block or modify requests | `declarativeNetRequest` (static rulesets or dynamic rules), not `webRequest` |
| Periodic work | `alarms` (minimum period 30 seconds) |
| Read tab URLs in the background | `tabs` only if `activeTab` cannot do it |

Broad host access (`<all_urls>`, `*://*/*`) triggers longer Web Store review and an
alarming install prompt. Adding a permission in an update can disable the extension for
existing users until they accept: treat new permissions as a breaking change.

## Service worker rules

The background service worker stops after about 30 seconds without events and restarts
on the next event. Consequences:

```js
// background.js
// 1. Register listeners at top level, synchronously. Not inside async callbacks or promises.
chrome.runtime.onInstalled.addListener(async ({ reason }) => {
  if (reason === 'install') await chrome.storage.local.set({ notes: {} });
  chrome.contextMenus.create({ id: 'add-note', title: 'Add note to page', contexts: ['page'] });
});

chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  if (info.menuItemId !== 'add-note' || !tab?.id) return;
  await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ['content/note-ui.js'] });
});

// 2. Async replies: return true and call sendResponse later.
chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg.type === 'get-notes') {
    chrome.storage.local.get('notes').then(({ notes }) => sendResponse(notes?.[msg.url] ?? []));
    return true;
  }
});

// 3. No state in globals. Use chrome.storage.session for ephemeral state.
async function setBusy(tabId, busy) {
  await chrome.storage.session.set({ [`busy:${tabId}`]: busy });
}
```

- `setTimeout`/`setInterval` longer than the worker's lifetime will not fire; use `chrome.alarms`.
- No DOM in the worker (`document`, `DOMParser`, audio, clipboard). Use an offscreen
  document: `chrome.offscreen.createDocument({ url: 'offscreen.html', reasons: ['DOM_PARSER'], justification: '...' })`.
- `"type": "module"` allows ES imports; dynamic `import()` is not allowed in extension
  service workers.

## Content scripts

| Need | Approach |
|---|---|
| Read or change the page DOM | Content script (isolated world, default) |
| Access page JS variables or patch page functions | Inject with `world: 'MAIN'`; it loses `chrome.*` APIs, talk via `window.postMessage` and validate origin |
| Only when the user asks | `chrome.scripting.executeScript` with `activeTab` |
| On every matching page | `content_scripts` in manifest, or `chrome.scripting.registerContentScripts` for user-chosen sites |
| UI injected into pages | Mount inside a shadow root to isolate styles both ways |

- Content scripts can use `chrome.runtime`, `chrome.storage` and `chrome.i18n`, not most
  other APIs: message the service worker for those.
- Cross-origin `fetch` from a content script is subject to the page's CORS; do network
  calls in the service worker (with host permission).
- Treat everything from the page (DOM text, `postMessage` data) as untrusted input:
  never `innerHTML` it into extension pages, never `eval`.
- Pages loaded before install or update do not have the new content script; inject on
  demand or tell the user to reload.

## Storage

| Area | Size | Use |
|---|---|---|
| `chrome.storage.local` | 10 MB (more with `unlimitedStorage`) | Main data |
| `chrome.storage.sync` | ~100 KB total, 8 KB per item | Small settings synced across devices |
| `chrome.storage.session` | 10 MB, memory only | Worker state that should not persist |

Listen to `chrome.storage.onChanged` in popups and content scripts to stay in sync.
Never store API secrets in the extension: the package is readable by anyone who installs it.

## Security and policy

- No remotely hosted code: every script ships in the package. Fetching JSON config is
  fine; fetching and executing JS is not.
- The extension-pages CSP cannot allow `unsafe-eval` or remote script hosts;
  `wasm-unsafe-eval` is allowed for WebAssembly.
- `web_accessible_resources` exposes files to web pages and makes the extension
  fingerprintable; list only what pages must load, with narrow `matches`.
- `externally_connectable` controls which sites may message the extension; validate
  `sender.origin` and `sender.id` in every `onMessage` and `onMessageExternal` handler.

## Migrating from Manifest V2

- `browser_action`/`page_action` to `action`; background page to service worker (state
  moves to `chrome.storage`, timers to `alarms`, DOM work to offscreen documents).
- Host patterns move from `permissions` to `host_permissions`.
- Blocking `webRequest` to `declarativeNetRequest` rules.
- `chrome.tabs.executeScript` to `chrome.scripting.executeScript`.
- String CSP to `{ "extension_pages": "..." }`; remove remote script sources.
- Callback APIs return promises in MV3; convert as you touch them.

## Firefox and other browsers

Firefox MV3 uses `background.scripts` (event pages), not `service_worker`, and needs
`browser_specific_settings.gecko.id`. WXT or a build-time manifest transform can emit
both. Edge and other Chromium browsers accept the Chrome package.

## Testing and debugging

- Load unpacked at `chrome://extensions` (Developer mode), use "Inspect views: service
  worker" for background logs, and "Errors" for runtime failures. Click the reload icon
  after manifest changes.
- Test service worker restarts: stop the worker from `chrome://serviceworker-internals`
  or wait 30 seconds, then trigger each feature again.
- Automated tests with Playwright's bundled Chromium (branded Chrome 137+ ignores
  `--load-extension`):

```ts
import { chromium } from '@playwright/test';
const ctx = await chromium.launchPersistentContext('', {
  channel: 'chromium',
  args: [`--disable-extensions-except=${extPath}`, `--load-extension=${extPath}`],
});
const [worker] = ctx.serviceWorkers().length ? ctx.serviceWorkers() : [await ctx.waitForEvent('serviceworker')];
const extensionId = new URL(worker.url()).host;
const page = await ctx.newPage();
await page.goto(`chrome-extension://${extensionId}/popup.html`);
```

## Publishing

Packaging is local (`zip -r ext.zip dist/`); uploading to the Chrome Web Store,
changing the listing, or submitting for review is outward-facing. Prepare the zip,
the permission justifications and the privacy disclosures, show them to the user, and
upload or submit only after explicit confirmation.

## Verification

- [ ] `python3 scripts/check_manifest.py dist` exits 0; warnings reviewed and justified
- [ ] Every feature works after a forced service-worker restart
- [ ] Works on a page opened before install (or degrades with a clear message)
- [ ] Popup, options and side panel have no console errors; content UI does not inherit page styles
- [ ] Permission prompt at install matches the listing's stated purpose
