---
name: desktop-file-watchers
description: Builds folder-triggered automation that processes files dropped into a directory - watchdog (Python), chokidar (Node), inotifywait, fswatch, launchd WatchPaths, systemd path units and PowerShell FileSystemWatcher - with write-completion detection, debouncing, an inbox/processing/done layout and restart-safe catch-up. Use when the user wants something to happen whenever a file lands in a folder (Downloads, a scanner inbox, a synced share), a watcher fires on half-written files or twice per file, or a watcher misses files after reboot.
license: MIT
---

# Desktop file watchers

Done well means: each file is processed exactly once, only after it has finished being
written, files that arrived while the watcher was down are picked up at start, and a bad
file lands in `failed/` with a reason instead of crashing the loop. Native file events are
hints, not facts; the folder's contents are the truth.

## Pick the mechanism

| Platform / need | Default | Notes |
|---|---|---|
| Cross-platform script | Python `watchdog` or Node `chokidar` | Easy to test; needs a process kept alive |
| Linux shell pipeline | `inotifywait -m -e close_write -e moved_to` | `close_write` means the writer closed the file |
| Linux, no long-running process | systemd `.path` unit | systemd starts a service on change |
| macOS, no long-running process | launchd agent with `WatchPaths` or `QueueDirectories` | Built-in, survives reboot |
| macOS shell pipeline | `fswatch` (Homebrew) | FSEvents; coalesces events |
| Windows | PowerShell `FileSystemWatcher` or a Task Scheduler + poll | See `$windows-automation` for scheduling |
| Network share, NAS, cloud-synced folder | Polling with a settle check | Events from SMB/NFS/sync clients are unreliable |

When in doubt, poll. A scan every 2 to 5 seconds with a settle check is simple, works on
every filesystem, and is what the bundled script does.

## Folder layout that makes "exactly once" easy

```
Inbox/        <- users and apps drop files here
  .processing/  <- worker moves a file here before touching it (same volume: atomic rename)
  done/         <- successful originals (or delete only if the user asked)
  failed/       <- file + file.error.txt with the reason
```

Moving the file out of the inbox before processing is the lock: a second event, a second
worker or a restart cannot pick it up again. Keep the subfolders on the same volume so the
move is an atomic rename; across volumes it becomes a copy plus delete.

## Workflow

```
- [ ] 1. Confirm the folder, file types, what "process" means, and where results go
- [ ] 2. Check the filesystem: local disk, network share or sync client (decides events vs polling)
- [ ] 3. Write process(path) as a plain function; test it on sample files
- [ ] 4. Add the watcher: startup scan + events (or polling) + settle check
- [ ] 5. Add the inbox/.processing/done/failed moves and a log file
- [ ] 6. Run it in the foreground, drop test files (small, large, partial copy, duplicate name)
- [ ] 7. Install it as a service (launchd/systemd/Task Scheduler) after the user agrees
```

Installing a launch agent, systemd unit or scheduled task changes the user's machine and
may touch paths outside the Codex workspace (sandbox approval needed). Show the unit file
and the install command, and wait for a yes.

## Write-completion detection

Events fire when a file is created, long before a 2 GB copy finishes. Use one of:

1. **Writer signals completion:** `close_write` (inotify) or `moved_to` when the writer
   writes `name.tmp` then renames. Best when you control the writer.
2. **Settle check:** size and mtime unchanged for N seconds (3 s locally, 10 to 30 s on
   network shares). Works everywhere.
3. **Sidecar marker:** the producer writes `file.pdf.done` after `file.pdf`. Best for
   machine-to-machine drops.

Ignore temporary names: `*.part`, `*.crdownload`, `*.tmp`, `~$*` (Office lock files),
`.~lock.*` (LibreOffice), `*.swp`, `.DS_Store`, `*.icloud` placeholders.

### Bundled polling watcher

`scripts/settle_watch.py` is a standard-library poller with the settle check and the
ignore list built in. It prints one JSON line per ready file and can run a command per file:

```bash
python3 scripts/settle_watch.py ~/Scans/Inbox --pattern '*.pdf' --settle 5 \
  --exec 'python3 /opt/tools/file_scan.py'
python3 scripts/settle_watch.py ./inbox --once --settle 2   # catch-up run, then exit
```

`--exec` runs without a shell and appends the path as the last argument, so file names
with spaces or quotes are safe. Exit code is 1 if any command failed (with `--once`), 2 for
a bad folder.

## Event-driven examples

Python, watchdog (catch-up scan at start, debounce through a settle queue):

```python
import threading, time
from pathlib import Path
from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer   # PollingObserver for network shares

INBOX = Path.home() / "Scans/Inbox"
pending: dict[Path, float] = {}
lock = threading.Lock()                   # observer callbacks run on another thread

class Handler(FileSystemEventHandler):
    def on_created(self, e):  self._touch(e.src_path, e.is_directory)
    def on_modified(self, e): self._touch(e.src_path, e.is_directory)
    def on_moved(self, e):    self._touch(e.dest_path, e.is_directory)
    def _touch(self, p, is_dir):
        if not is_dir and p.endswith(".pdf"):
            with lock:
                pending[Path(p)] = time.monotonic()

for p in INBOX.glob("*.pdf"):             # files that arrived while we were down
    pending[p] = 0.0
obs = Observer(); obs.schedule(Handler(), str(INBOX), recursive=False); obs.start()
try:
    while True:
        now = time.monotonic()
        with lock:
            ready = [p for p, t in pending.items() if now - t >= 3]
            for p in ready:
                pending.pop(p)
        for p in ready:
            if p.exists():
                handle(p)                   # move to .processing, process, move to done/failed
        time.sleep(0.5)
finally:
    obs.stop(); obs.join()
```

`handle` should re-check size stability before moving if writers are slow, and catch
every exception so one bad file does not stop the observer.

Node, chokidar (v4+ dropped glob patterns; filter in code):

```javascript
import chokidar from 'chokidar';
chokidar.watch('/srv/inbox', {
  ignoreInitial: false,                                   // emit existing files at start
  awaitWriteFinish: { stabilityThreshold: 3000, pollInterval: 200 },
  ignored: (p, stats) => stats?.isFile() && !p.endsWith('.csv'),
  depth: 0,
}).on('add', path => queue.push(path));
```

Linux shell:

```bash
inotifywait -m -e close_write -e moved_to --format '%w%f' /srv/inbox |
while IFS= read -r f; do
  case "$f" in *.csv) ./ingest.sh "$f" || mv -- "$f" /srv/inbox/failed/ ;; esac
done
```

macOS launchd agent (`~/Library/LaunchAgents/com.example.scan-inbox.plist`):

```xml
<plist version="1.0"><dict>
  <key>Label</key><string>com.example.scan-inbox</string>
  <key>ProgramArguments</key><array>
    <string>/usr/bin/python3</string><string>/Users/me/bin/process_inbox.py</string>
  </array>
  <key>QueueDirectories</key><array><string>/Users/me/Scans/Inbox</string></array>
  <key>StandardErrorPath</key><string>/Users/me/Library/Logs/scan-inbox.log</string>
</dict></plist>
```

`QueueDirectories` keeps relaunching the job while the folder is non-empty, so the script
must move every file out (to done or failed) or it loops. Load with
`launchctl bootstrap gui/$(id -u) <plist>`.

systemd user units: `inbox.path` with `[Path] DirectoryNotEmpty=%h/inbox` and
`Unit=inbox.service`; the service runs a one-shot catch-up script. Enable with
`systemctl --user enable --now inbox.path`.

## Gotchas

- One save in an editor or Office produces several events (temp file, rename, modify).
  Always debounce; never process directly inside the event callback.
- macOS privacy (TCC) blocks background processes from Desktop, Documents and Downloads
  until the user grants access to the interpreter or app in System Settings. A launchd job
  that "does nothing" is often this; check its stderr log.
- Linux inotify watch limits (`fs.inotify.max_user_watches`) cap recursive watches on big
  trees; raising it is a root-level sysctl change that needs the user's approval.
- Windows `FileSystemWatcher` drops events when its buffer overflows during bursts; handle
  its `Error` event by rescanning the folder.
- Cloud sync clients (Dropbox, OneDrive, iCloud) create placeholders and partial files and
  may re-touch files after upload. Use a longer settle time and ignore placeholder names.
- Never delete originals by default; move them to `done/`. Deleting needs explicit consent.
- Name collisions in `done/`: append a timestamp or hash instead of overwriting.

## Verification

- Drop: a small file, a large file copied slowly, a `.part` that is later renamed, two files
  with the same name in sequence, and a corrupt file. Each ends in exactly one of done or
  failed, and the log shows one processing line each.
- Stop the watcher, drop files, start it: the catch-up scan processes them.
- Reboot or log out and in (for launchd/systemd installs) and repeat one drop.

## Handover

```markdown
**Watches:** ~/Scans/Inbox (*.pdf), launchd QueueDirectories agent com.example.scan-inbox
**Ready rule:** size and mtime stable for 5 s; temp and placeholder names ignored
**Flow:** Inbox -> .processing -> done/ (or failed/ + .error.txt)
**Logs:** ~/Library/Logs/scan-inbox.log
**Uninstall:** launchctl bootout gui/$(id -u)/com.example.scan-inbox; remove the plist
```
