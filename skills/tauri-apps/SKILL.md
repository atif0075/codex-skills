---
name: tauri-apps
description: Builds Tauri 2 desktop and mobile apps - Rust commands with typed errors and managed state, invoke and channels from the frontend, capabilities and permission scopes for core and plugin APIs, CSP, tauri.conf.json, plugins such as fs, dialog, shell and updater, signed updater artifacts, and bundling to dmg, msi, nsis, deb, rpm and AppImage plus Android and iOS. Use when creating or extending a Tauri app, migrating from Tauri 1, fixing permission-denied errors on invoke, or setting up bundling, updates and CI builds.
license: MIT
---

# Tauri apps

Done well means: the webview can call only the commands and plugin APIs its capability
files grant, with file and URL scopes as narrow as the feature needs; long work never runs
on the main thread; errors cross the IPC boundary as typed values; and every platform
bundle is built on its own OS and updates from a signed feed.

## Before changing anything

1. Read `AGENTS.md`, then `src-tauri/tauri.conf.json`, `src-tauri/Cargo.toml`,
   `src-tauri/capabilities/*.json` and the frontend `package.json`.
2. Confirm Tauri 2: `tauri = "2"` in Cargo.toml and `@tauri-apps/api` 2.x. A
   `tauri.conf.json` with an `allowlist` key is Tauri 1; run `npm run tauri migrate` and
   review the generated capabilities rather than hand-porting.
3. List registered commands (`generate_handler![...]` in `src-tauri/src/lib.rs`) and plugins
   (`.plugin(...)` calls).
4. The first `cargo build` downloads crates and can take minutes; it needs network.
   Linux builds also need system packages (`libwebkit2gtk-4.1-dev` and friends); ask
   before installing anything system-wide.

## Project shape

```text
src/                     frontend (Vite, React, Svelte, ...)
src-tauri/
  tauri.conf.json        identifier, windows, CSP, bundle, plugin config
  capabilities/          which windows may use which permissions
  src/lib.rs             builder, commands, state (shared by desktop and mobile)
  src/main.rs            desktop entry calling lib::run()
```

## Commands

```rust
use serde::Serialize;
use tauri::State;
use tokio::sync::Mutex;

#[derive(Debug, thiserror::Error)]
enum AppError {
    #[error("not found: {0}")] NotFound(String),
    #[error(transparent)] Io(#[from] std::io::Error),
}
impl Serialize for AppError {
    fn serialize<S: serde::Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
        s.serialize_str(&self.to_string())
    }
}

struct Db(Mutex<rusqlite::Connection>);

#[tauri::command]
async fn load_note(id: String, db: State<'_, Db>) -> Result<Note, AppError> {
    let conn = db.0.lock().await;
    query_note(&conn, &id)?.ok_or(AppError::NotFound(id))
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .manage(Db(Mutex::new(open_db())))
        .invoke_handler(tauri::generate_handler![load_note])
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
```

```ts
import { invoke } from '@tauri-apps/api/core';
const note = await invoke<Note>('load_note', { id });   // args are camelCase on the JS side
```

Rules:

- Commands without `async` run on the main thread and freeze the UI while they work. Make
  I/O and CPU-heavy commands `async` (or `#[tauri::command(async)]`) and push CPU work to
  `tokio::task::spawn_blocking`.
- Async commands take owned arguments (`String`, not `&str`).
- Error types must implement `Serialize`; `anyhow::Error` does not. Use `thiserror` plus a
  manual `Serialize` as above.
- Rust parameter `note_id` is passed from JS as `noteId` unless the command uses
  `#[tauri::command(rename_all = "snake_case")]`.
- Use `std::sync::Mutex` for short critical sections, `tokio::sync::Mutex` when holding the
  lock across `.await`.
- For progress or streams, take a `tauri::ipc::Channel<T>` argument and `send` events
  rather than emitting global events.

## Capabilities and permissions

Every plugin API the frontend uses must be granted to the window that calls it.

```json
{
  "$schema": "../gen/schemas/desktop-schema.json",
  "identifier": "main-window",
  "windows": ["main"],
  "permissions": [
    "core:default",
    "dialog:allow-open",
    {
      "identifier": "fs:allow-read-text-file",
      "allow": [{ "path": "$APPDATA/notes/**" }]
    },
    "updater:default",
    "process:allow-restart"
  ]
}
```

- Start from nothing and add permissions per feature. Avoid `fs:default` plus broad scopes
  like `$HOME/**`, and never grant `shell:allow-execute` with arbitrary programs.
- A "not allowed" error from `invoke` or a plugin call means a missing permission or a
  path outside the scope; fix the capability, do not widen it to `**`.
- Your own app commands are callable from every window by default. To restrict them,
  declare them in `build.rs` with `tauri_build::AppManifest::new().commands(&[...])`
  and grant the generated `allow-<command>` permissions per window.
- Windows that load remote URLs need a separate capability with `remote.urls` and the
  smallest permission set; better, give them none.
- Add plugins with `npm run tauri add <plugin>` so the Rust crate, JS package and default
  permission are wired together.

## Security settings

- Set `app.security.csp` in `tauri.conf.json` (for example
  `"default-src 'self'; img-src 'self' asset: data:; connect-src 'self' ipc: http://ipc.localhost"`);
  Tauri injects nonces for its own scripts at build time.
- Keep `withGlobalTauri` false; import from `@tauri-apps/api` instead.
- Validate every command argument in Rust; the frontend is not trusted, especially if it
  renders user or remote content.
- Use the `asset:` protocol with `assetProtocol.scope` for local files instead of reading
  bytes over IPC.

## Bundling and updates

```bash
npm run tauri dev
npm run tauri build                       # bundles for the host OS only
npm run tauri build -- --bundles dmg       # one format
npm run tauri android init && npm run tauri android build
npm run tauri ios init && npm run tauri ios build    # macOS with Xcode
```

- Bundles land in `src-tauri/target/release/bundle/`. Cross-compiling desktop bundles is
  unreliable; build each OS on its own CI runner (the `tauri-apps/tauri-action` GitHub
  Action covers the matrix).
- Updater: generate a key pair once with `npm run tauri signer generate -- -w ~/.tauri/app.key`,
  put the public key in `plugins.updater.pubkey`, set `bundle.createUpdaterArtifacts: true`,
  and provide `TAURI_SIGNING_PRIVATE_KEY` (and its password) only in CI secrets. Losing
  the private key means existing installs can never update; back it up.
- The update check uses `check()` from `@tauri-apps/plugin-updater`, then
  `downloadAndInstall()` and `relaunch()` from the process plugin.
- Publishing the `latest.json` manifest reaches every user; confirm version and channel
  before uploading. OS code signing and notarization are in desktop-app-distribution.
- Windows: choose `bundle.windows.webviewInstallMode` (download bootstrapper by default;
  offline installer for air-gapped customers).

## Gotchas

- The webview differs per OS: WebView2 (Chromium) on Windows, WKWebView on macOS and iOS,
  WebKitGTK on Linux. Test CSS and newer JS APIs on all three; Safari-level support is
  the floor.
- `identifier` in tauri.conf.json is the bundle ID and app data folder name; changing it
  after release orphans user data and breaks updates.
- Mobile shares `lib.rs` but not every plugin supports Android and iOS; check the plugin's
  platform table before relying on it.
- Large binary payloads over `invoke` are serialized; return file paths or use channels
  with raw bytes (`tauri::ipc::Response`) for big data.

## Verification

1. `cargo clippy --manifest-path src-tauri/Cargo.toml -- -D warnings` and
   `cargo test --manifest-path src-tauri/Cargo.toml` pass.
2. Every frontend call path is exercised in `tauri dev` with no "not allowed" errors, and
   a call outside the scope (a path outside `$APPDATA/notes`) is rejected.
3. Release bundles build on each target OS in CI.
4. Version N updates to N+1 from the test endpoint and relaunches.

## Output

```markdown
**Commands:** <name -> args, async, error type>
**Capabilities:** <window -> permissions and scopes>
**Bundles:** <targets per OS, CI runners>
**Updater:** <endpoint, key storage, tested N -> N+1>
```
