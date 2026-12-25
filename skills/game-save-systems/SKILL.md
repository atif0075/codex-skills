---
name: game-save-systems
description: Designs save and load for games - choosing what state to persist, stable IDs instead of object references, versioned save formats with step-by-step migrations, atomic writes with backups, autosave and checkpoint timing, settings kept apart from progress, platform save locations (Unity persistentDataPath, Godot user://, Unreal USaveGame), Steam Auto-Cloud and cloud conflict handling, and tamper resistance. Use when adding saving to a game, players report corrupted or lost saves, a patch broke old save files, adding cloud saves, or reviewing a save system that uses BinaryFormatter or serializes whole scenes.
license: MIT
---

# Game save systems

Done well means: a save file is a small, versioned description of game state built from stable
IDs, every older version still loads through a chain of tested migrations, a crash or power cut
during saving can never destroy the previous good save, and loading a save reconstructs the
same game the player left.

## Before writing code

1. Read `AGENTS.md`; find any existing save code, serializer libraries in use (Newtonsoft
   `com.unity.nuget.newtonsoft-json`, MessagePack, Godot `JSON`/`ConfigFile`/`ResourceSaver`,
   Unreal `USaveGame`) and the target platforms.
2. Decide the save model with the user: anywhere-save, checkpoints, autosave only, slots, ironman
   (single slot, overwritten). This drives everything else.
3. List what must survive a reload (see below). Anything not listed is rebuilt from game data.

## What to save

| Save | Do not save |
|---|---|
| Player progress: level/area ID, checkpoint ID, position if anywhere-save | Whole scene graphs or engine objects |
| Inventory as item definition IDs plus counts and per-instance data (durability, rolls) | Item definitions (they live in game data) |
| World deltas: opened chests, killed bosses, collected pickups by stable ID | Every enemy's transform in a level that resets on load |
| Quest states and flags, dialogue choices | Derived values (max health from level, which can be recomputed) |
| RNG seeds and generator version for procedural worlds | Generated content that the seed reproduces |
| Playtime, timestamps, save format version, game build | Settings (separate file) |

Stable IDs: give every persistent placed object a GUID or authored string ID that does not
change when the scene is edited (Unity: serialized GUID field generated in `OnValidate`;
Godot: exported `String` ID or a unique-name path; Unreal: `FGuid` property). Instance IDs and
array indices change between runs and builds.

## Format and layout

```json
{
  "version": 4,
  "build": "1.3.0+4521",
  "savedAtUtc": "2026-03-02T19:44:10Z",
  "playtimeSeconds": 18342,
  "player": { "area": "forest_02", "checkpoint": "cp_bridge", "health": 72 },
  "inventory": [{ "item": "sword_iron", "count": 1, "durability": 0.64 }],
  "world": { "opened": ["chest_f02_a1", "door_f02_gate"], "defeated": ["boss_treant"] },
  "flags": { "met_blacksmith": true },
  "proc": { "seed": 918273, "genVersion": 3 }
}
```

| Format | Use when |
|---|---|
| JSON (optionally gzip) | Default: debuggable, diffable, easy migrations |
| Binary (MessagePack, FlatBuffers, custom) | Large saves (sims, sandbox worlds) where size or speed is measured to matter |
| Engine-native (`USaveGame`, Godot `Resource` `.tres`) | Small games already deep in that engine; still add an explicit version field |

Never use `BinaryFormatter` (.NET): it is insecure on untrusted input, obsolete, and removed
from modern .NET. Avoid Godot `ResourceLoader.load` on save files from untrusted sources: `.tres`
can reference scripts and execute code. Use JSON or `ConfigFile`/`FileAccess.get_var` without
objects (`allow_objects = false`, the default) for data players can share.

## Versioning and migrations

- Every save has an integer `version`. Every format change bumps it and adds one migration
  function `vN -> vN+1`. Loading applies them in order until current.
- Migrations operate on the raw data (dictionary/JSON tree), before mapping to game types.
- Never delete a migration while any supported version needs it. If you drop support for very
  old saves, say so in patch notes and show a clear message, not a crash.

```csharp
static readonly Func<JObject, JObject>[] Migrations =
{
    /* 1 -> 2 */ s => { s["player"]["maxHealth"] = 100; return s; },
    /* 2 -> 3 */ s => { s["player"]["health"] = s["player"]["hp"]; ((JObject)s["player"]).Remove("hp"); return s; },
    /* 3 -> 4 */ s => { s["proc"] = new JObject { ["seed"] = s["seed"], ["genVersion"] = 2 }; s.Remove("seed"); return s; },
};
const int CurrentVersion = 4;

public static JObject Upgrade(JObject save)
{
    int v = save.Value<int?>("version") ?? 1;
    if (v > CurrentVersion) throw new SaveTooNewException(v);   // save from a newer build
    for (; v < CurrentVersion; v++)
        save = Migrations[v - 1](save);
    save["version"] = CurrentVersion;
    return save;
}
```

Keep one fixture save per version under `tests/save_fixtures/` and test that each loads and
upgrades. Audit coverage with the bundled script:

```bash
python3 scripts/save_fixtures.py tests/save_fixtures --current 4          # exit 1 if a version lacks a fixture
python3 scripts/save_fixtures.py --diff tests/save_fixtures/v3.json tests/save_fixtures/v4.json
```

## Atomic writes and backups

A crash mid-write must leave the old save intact:

1. Serialize to memory first; fail without touching disk if serialization throws.
2. Write to `slot1.sav.tmp`, flush, close.
3. Rotate: keep the current file as `slot1.sav.bak`, then rename the temp over `slot1.sav`.
4. On load: if the main file fails to parse or fails a checksum, try `.bak`, and tell the player.

```csharp
public static void WriteAtomic(string path, byte[] bytes)
{
    string tmp = path + ".tmp", bak = path + ".bak";
    using (var fs = new FileStream(tmp, FileMode.Create, FileAccess.Write, FileShare.None))
    {
        fs.Write(bytes, 0, bytes.Length);
        fs.Flush(true);                                   // flush OS buffers to disk
    }
    if (File.Exists(path)) File.Replace(tmp, path, bak);  // atomic swap + backup on desktop filesystems
    else File.Move(tmp, path);
}
```

```gdscript
func write_atomic(path: String, text: String) -> Error:
    var tmp := path + ".tmp"
    var f := FileAccess.open(tmp, FileAccess.WRITE)
    if f == null:
        return FileAccess.get_open_error()
    f.store_string(text)
    f.close()
    if FileAccess.file_exists(path):
        DirAccess.copy_absolute(path, path + ".bak")
    return DirAccess.rename_absolute(tmp, path)
```

Add a checksum (CRC32 or SHA-256 of the payload) in a header to detect truncation. On WebGL/web,
storage is IndexedDB through the engine; flush explicitly where the engine requires it and test a
reload of the tab. Consoles have their own save APIs, size limits and certification rules; the
user must check platform documentation.

## Where saves live

| Engine | Location |
|---|---|
| Unity | `Application.persistentDataPath` (never `Application.dataPath`, which is read-only in builds) |
| Godot | `user://` (maps to the OS app data folder) |
| Unreal | `UGameplayStatics::SaveGameToSlot` / `AsyncSaveGameToSlot` with a `USaveGame` subclass |
| Custom desktop | OS app-data folder (`%APPDATA%`, `~/Library/Application Support`, `$XDG_DATA_HOME`) |

## Autosave and timing

- Autosave at safe moments: checkpoint reached, area transition, after a boss, on quit and on
  app pause/background (mobile: `OnApplicationPause(true)`, Godot
  `NOTIFICATION_APPLICATION_PAUSED`), not during combat or mid-cutscene.
- Serialize state on the main thread (snapshot), write to disk on a background thread; never let
  two writes to the same slot overlap.
- Show a saving indicator and tell players not to quit while it is shown (consoles require this).

## Cloud saves

- Steam Auto-Cloud: configure the save folder pattern in Steamworks; Steam syncs files and asks
  the player on conflicts. Keep file names stable and saves small.
- Custom cloud or platform APIs: store `savedAtUtc`, playtime and a device ID with each save;
  on conflict, show both (time, playtime, area) and let the player choose. Never auto-merge
  progress silently.
- Settings and keybindings sync separately or not at all (different devices, different screens).

## Tamper resistance

Single-player: do not fight players editing their own saves; a checksum to detect corruption is
enough. Competitive or economy games: the server holds the authoritative state; a client save is
a cache. Client-side encryption only slows editing and its key ships in the binary.

## Verification

- [ ] Round-trip test: build a game state, save, load, compare state field by field
- [ ] Every fixture version loads and upgrades to current (CI test plus `save_fixtures.py`)
- [ ] Kill the process during a save (debug hook that throws mid-write): previous save still loads
- [ ] Truncated or corrupt main file falls back to `.bak` with a player-facing message
- [ ] Save from a newer build shows "made with a newer version", no crash
- [ ] Mobile: background the app mid-level, force-stop, relaunch: progress from the pause is there

## Hand-off summary

```markdown
**Format:** JSON v4 (gzip), slots 1-3 + autosave, settings in settings.json
**IDs:** PersistentId GUID component on chests/doors/bosses; inventory by item definition ID
**Migrations:** v1->v4 chain, fixtures for v1..v4, all loading in CI
**Safety:** temp + File.Replace with .bak, CRC32 header, background write, single writer per slot
**Cloud:** Steam Auto-Cloud on user://saves/*.sav (configure pattern in Steamworks: user action)
```
