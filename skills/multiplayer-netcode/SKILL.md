---
name: multiplayer-netcode
description: Designs and debugs real-time multiplayer networking for games - choosing authoritative server, client prediction with server reconciliation, snapshot interpolation, lag compensation, deterministic lockstep or rollback (GGPO-style), tick rates, input and snapshot packet design, delta compression, and anti-cheat validation - on Unity Netcode for GameObjects, Mirror, Fish-Net, Photon Fusion, Godot high-level multiplayer, Unreal replication, Colyseus or custom UDP. Use when movement rubber-bands or jitters online, hits miss that looked like hits, adding multiplayer to a single-player game, choosing a netcode model, or simulating latency and packet loss.
license: MIT
---

# Multiplayer netcode

Done well means: the server is the authority for anything that decides outcomes, the local
player's own actions feel instant through prediction, remote entities move smoothly through
interpolation, the model was chosen to fit the genre, and every change is tested under
simulated latency, jitter and loss, not on localhost.

## Pick the model by genre

| Genre / constraint | Model | Why |
|---|---|---|
| Shooters, action, physics-light co-op | Authoritative server + client prediction + reconciliation + interpolation + lag compensation | Responsive local feel, server decides hits |
| Fighting games, 2-4 player precise timing | Deterministic rollback (GGPO-style) | Inputs only, local-feeling at up to ~100+ ms with rollback frames |
| RTS, thousands of units | Deterministic lockstep (inputs only) | Bandwidth independent of unit count; needs full determinism |
| Turn-based, card, async | Request/response over reliable channel (HTTP/WebSocket) | Real-time techniques are wasted here |
| Casual co-op, trusted friends | Client authority with server relay | Simplest; cheating is possible, so not for competitive play |

Determinism (lockstep, rollback) requires identical results on every machine: fixed-point or
carefully controlled floating point, seeded RNG in the simulation, no iteration over unordered
containers, and the same build. Cross-platform float determinism is hard; budget for it or
avoid these models.

## Before writing code

1. Read `AGENTS.md`, identify the engine and networking library already present (Unity
   `com.unity.netcode.gameobjects`, Mirror, Fish-Net, Fusion; Godot `MultiplayerAPI`; Unreal
   replication; Colyseus; Nakama; custom).
2. Write down: tick rate, max players, what the server simulates, what clients may decide.
3. Find the simulation loop. Netcode depends on a fixed tick (see game-loop-architecture).
   Variable-timestep simulation cannot be predicted and reconciled cleanly.

## Core techniques (authoritative server)

| Problem | Technique |
|---|---|
| Own movement feels laggy | Client-side prediction: apply input locally right away, tagged with tick number |
| Prediction disagrees with server | Reconciliation: on server state for tick N, reset to it and replay unacknowledged inputs N+1..now |
| Other players stutter or teleport | Snapshot interpolation: render remote entities ~2 snapshots behind (e.g. 100 ms at 20 Hz), lerp between buffered snapshots |
| Shots that hit on screen miss on server | Lag compensation: server rewinds hit targets to the shooter's view time (bounded, e.g. max 200 ms) |
| Bandwidth too high | Send at lower rate than tick, quantise floats, delta-compress against last acked snapshot, interest management |
| Packet loss drops inputs | Send each input packet with the last few inputs redundantly |

For the full prediction and reconciliation loop with buffers and code, read
[references/prediction-loop.md](references/prediction-loop.md) when implementing or debugging it.

## Rates and budgets

| Setting | Typical | Notes |
|---|---|---|
| Server simulation tick | 30-60 Hz (competitive shooters up to 128) | Higher costs CPU per match |
| Snapshot send rate | 20-30 Hz | Can be lower than tick |
| Client input send | Every tick | Small packets, redundant history |
| Interpolation delay | 2-3 snapshot intervals | Absorbs jitter and one lost packet |
| Max rewind for lag compensation | 150-250 ms | Beyond that, high-ping players get no favour |

Keep packets under ~1200 bytes to avoid IP fragmentation. Use unreliable channels for state
and input streams; reliable ordered only for events that must arrive (chat, match results,
item purchase), and never for per-tick data (head-of-line blocking).

## Engine mapping

| Concept | Unity NGO | Godot 4 | Unreal |
|---|---|---|---|
| Server authority check | `IsServer` | `multiplayer.is_server()` / `is_multiplayer_authority()` | `HasAuthority()` |
| Client to server call | `[Rpc(SendTo.Server)]` | `@rpc("any_peer")` + `rpc_id(1, ...)` | `UFUNCTION(Server, Reliable/Unreliable)` |
| Replicated value | `NetworkVariable<T>` | `MultiplayerSynchronizer` | `UPROPERTY(Replicated)` / `ReplicatedUsing` |
| Spawning | `NetworkObject.Spawn()` | `MultiplayerSpawner` | Server spawns replicated actor |
| Built-in prediction | Partial (owner-authoritative transforms); custom for full prediction | None; implement yourself | `CharacterMovementComponent` predicts and corrects |

Libraries such as Photon Fusion and Fish-Net ship tick-based prediction; read their docs for
the version installed rather than re-implementing on top.

## Security rules

- Never trust the client for outcomes: damage, currency, inventory, cooldowns, positions
  beyond a speed check. Clients send intent (`fire at tick N with aim vector`), the server decides.
- Validate every RPC argument: type, range, rate (max N calls per second), and that the
  sender owns the entity it references (`multiplayer.get_remote_sender_id()` in Godot).
- Rate-limit and size-limit inbound packets before parsing.
- Do not ship server secrets or admin RPCs in client builds.

## Testing under bad networks

Localhost hides every netcode bug. Always test with:

| Profile | Latency | Jitter | Loss |
|---|---|---|---|
| Good | 30 ms | 5 ms | 0% |
| Typical | 80 ms | 20 ms | 1% |
| Bad | 180 ms | 50 ms | 5% |

Tools: Unity Transport's network simulator and the NGO Multiplayer Tools package, Unreal
`Net PktLag=150`, `Net PktLoss=5` console commands (or `PktLagVariance`), `clumsy` on Windows,
`tc netem` on Linux (`sudo tc qdisc add dev lo root netem delay 80ms 20ms loss 1%`, needs root;
ask before running and remove it afterwards with `sudo tc qdisc del dev lo root`), Network Link
Conditioner on macOS.

## Debugging symptoms

| Symptom | Likely cause |
|---|---|
| Local player rubber-bands constantly | Prediction uses different code or inputs than server; non-deterministic movement (variable dt, physics engine state not rewound) |
| Snap-backs only on collisions with other players | Predicting against remote entities that are interpolated in the past; accept the correction and smooth it visually |
| Remote players jitter | No interpolation buffer, buffer too small for jitter, or using arrival time instead of server tick |
| Hits register late or "around corners" | Lag compensation window too large; clamp rewind |
| Desync in lockstep/rollback | Non-determinism: float differences, unseeded RNG, dictionary iteration order, frame-time-based logic |

Smooth visible corrections: keep the corrected simulation state, but blend the rendered
position toward it over ~100 ms instead of teleporting the mesh.

## Verification

- Two clients plus a server (or host) under the "Typical" and "Bad" profiles for 10 minutes.
- Log per-tick prediction error magnitude on the client; it should be near zero in normal
  movement and corrections should converge within a few ticks.
- For deterministic models, compute a checksum of simulation state every N ticks on all
  peers and assert equality; log the first differing tick.
- Measure bandwidth per client (bytes/s up and down) against the budget.

## Hand-off summary

```markdown
**Model:** authoritative server, 60 Hz tick, 30 Hz snapshots, prediction + reconciliation for local player
**Remote entities:** interpolated 100 ms behind; lag compensation rewind capped at 200 ms
**Security:** server validates fire rate, ammo, movement speed; RPCs check sender ownership
**Tested:** 2 clients at 80 ms/20 ms/1% and 180 ms/50 ms/5% for 10 min; mean prediction error 0.02 m
**Bandwidth:** 14 KB/s down, 3 KB/s up per client at 8 players
```
