---
name: procedural-generation
description: Builds seeded procedural content for games - deterministic PRNG streams, value/Perlin/simplex noise with fBm and domain warping for terrain, BSP and room-and-corridor dungeons, cellular automata caves, wave function collapse, Poisson disk scatter, chunked infinite worlds, and validation that every seed is playable. Use when generating levels, dungeons, terrain, biomes, loot or object placement from a seed, when the same seed gives different worlds, when generated levels are sometimes unwinnable or disconnected, or when infinite terrain shows seams between chunks.
license: MIT
---

# Procedural generation

Done well means: the same seed and version produce the same content on every platform,
every generated level satisfies explicit playability constraints (checked by code, across
hundreds of seeds), the generator is split into stages that can be inspected, and designers
control the output through a few meaningful parameters rather than magic numbers.

## Workflow

```
- [ ] 1. Write the constraints first: connectivity, start-to-exit path, min/max room count,
         resource counts, difficulty curve
- [ ] 2. Pick the algorithm per layer (tables below)
- [ ] 3. Derive one RNG stream per stage from the world seed
- [ ] 4. Generate in stages: layout -> carve -> decorate -> populate
- [ ] 5. Validate every output; repair or reject-and-retry with a derived seed
- [ ] 6. Sweep 500+ seeds headless and log failures and stats
- [ ] 7. Add a debug view per stage (ASCII, image dump, gizmos)
```

Read `AGENTS.md` and find whether the engine has a built-in noise (Godot `FastNoiseLite`, Unity
`Mathf.PerlinNoise` / `Unity.Mathematics.noise`) or a library already in use.

## Seeds and RNG

- Never use the global RNG (`Math.random`, `random.random`, `UnityEngine.Random` static
  state, `randi()` without a dedicated `RandomNumberGenerator`). Other systems consume it
  and change your output.
- One generator per stage, derived from the world seed and a stage name, so changing how
  many numbers the decoration stage draws does not reshuffle the layout:

```ts
// splitmix64-style hash -> 32-bit seed per stage, then a small fast PRNG
function hash32(seed: number, label: string): number {
  let h = seed ^ 0x9e3779b9;
  for (let i = 0; i < label.length; i++) h = Math.imul(h ^ label.charCodeAt(i), 0x85ebca6b);
  h ^= h >>> 13; h = Math.imul(h, 0xc2b2ae35); h ^= h >>> 16;
  return h >>> 0;
}
function mulberry32(a: number) {
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const layoutRng = mulberry32(hash32(worldSeed, "layout"));
const lootRng = mulberry32(hash32(worldSeed, "loot"));
```

- For chunked worlds, seed by coordinates: `hash32(worldSeed, "chunk:" + cx + "," + cy)`. Any chunk
  can be generated alone, in any order, on any thread.
- Cross-platform determinism: avoid platform `Math.sin`/`pow` in decisions that must match
  across machines (results can differ in the last bits); integer hashing and integer grids are
  safe. Version your generator (`GEN_VERSION = 3`) and store it with saves, since any change
  alters every seed.
- Shareable seeds: hash a string ("SUNNYCAVE") to a number; show players the string.

## Algorithm choice

| Content | Default | Alternatives |
|---|---|---|
| Rooms joined by corridors | BSP split + rooms + corridors | Random room placement with rejection, then MST plus a few extra edges for loops |
| Organic caves | Cellular automata (45% fill, 4-5 smoothing steps), keep largest region | Drunkard's walk; noise threshold |
| Hand-authored feel from small pieces | Prefab rooms stitched on a graph (Spelunky-style path first) | Wave function collapse for tile adjacency |
| Terrain heightmaps | Simplex / OpenSimplex2 noise with fBm | Domain warping for ridges and erosion-like shapes; hydraulic erosion pass offline |
| Biomes | Two noise fields (temperature, moisture) into a lookup table | Voronoi regions for hard borders |
| Object scatter (trees, rocks) | Poisson disk sampling (Bridson) | Jittered grid (cheaper, more regular) |
| Mission / lock-and-key structure | Graph grammar or cyclic generation, then embed into space | - |

WFC produces local consistency, not global structure: it will not guarantee a path from start
to exit. Constrain it (pre-place the path tiles) or validate and retry.

## Noise in practice

```ts
// fBm over any 2D noise(x, y) in [-1, 1]
function fbm(x: number, y: number, octaves = 5, lacunarity = 2, gain = 0.5): number {
  let sum = 0, amp = 1, freq = 1, norm = 0;
  for (let i = 0; i < octaves; i++) {
    sum += amp * noise(x * freq, y * freq);
    norm += amp;
    amp *= gain;
    freq *= lacunarity;
  }
  return sum / norm;                                  // back to roughly [-1, 1]
}
const height = fbm(wx * 0.004, wy * 0.004);           // scale sets feature size in world units
```

- Feature size is controlled by frequency: `0.004` means features roughly 250 units across.
- Sample noise in world coordinates, never chunk-local coordinates, or chunk edges will not match.
- Offset each independent field (`noise(x + 1000, y)` or a separately seeded noise instance) so
  temperature and moisture are not the same pattern.
- Perlin noise is zero at integer lattice points; never sample at integer-only coordinates.
- Redistribution shapes the result: `Math.pow(h01, 1.8)` flattens lowlands and sharpens peaks.

## Validation and repair

Every generator needs a validator that runs in tests and in development builds:

- Flood fill from the start: all required rooms, exits and keys reachable.
- Path length start to exit within a range (not trivially short).
- Counts within bounds: enemies, loot value, room count.
- No spawn inside walls; no item on top of another.

On failure, prefer a targeted repair (carve a corridor between disconnected regions, delete the
smaller region) over infinite rerolling. If you reroll, derive the next seed deterministically
(`hash32(seed, "retry1")`) and cap attempts, then fall back to a known-good handcrafted layout.

## Prototype quickly with the bundled script

`scripts/dungeon_gen.py` generates BSP dungeons or cellular-automata caves from a seed, prints
them as ASCII and checks reproducibility, connectivity and floor ratio. Use it to tune
parameters or demonstrate the validation loop before porting to the engine:

```bash
python3 scripts/dungeon_gen.py --algo bsp --seed 42 --width 64 --height 36
python3 scripts/dungeon_gen.py --algo caves --seed 1 --sweep 500     # exit 1 lists failing seeds
```

## Performance

- Generate on a worker thread or across frames (time-sliced) for anything over a few ms;
  never block the main thread during play.
- Chunked worlds: generate the ring around the player, cache by chunk coordinate, unload far
  chunks, and regenerate deterministically instead of saving untouched chunks.
- Save only player modifications as a diff on top of the seed.

## Gotchas

- Iterating a hash set or dictionary while placing content makes output depend on hash order;
  sort keys first.
- Floating-point accumulation (`x += step`) across thousands of iterations drifts between
  platforms; compute from integer indices (`x = i * step`).
- Tuning by eye on one seed. Always look at 20 seeds side by side before judging a parameter.
- Generator changes silently invalidate saved worlds; bump the generator version and migrate or
  keep the old generator for old saves.

## Verification

- Same seed twice produces an identical content hash; a test asserts a golden hash per
  generator version for 3 fixed seeds.
- A seed sweep (500+) reports 0 validation failures, plus distributions (room count, path
  length) inside design ranges.
- Adjacent chunks share identical border samples.
- Generation time per level or chunk measured against the budget (e.g. under 4 ms per chunk on
  a worker).

## Hand-off summary

```markdown
**Generator v3:** BSP layout (min leaf 8) -> corridors -> decorate (Poisson props) -> populate
**Seeds:** world seed + per-stage streams (layout, decor, loot); chunk seed from coordinates
**Validation:** connectivity, start->exit 40-120 tiles, 6-14 rooms; repair joins orphan regions
**Sweep:** 1000 seeds, 0 failures; median 9 rooms; 2.1 ms per level
**Golden hashes:** seeds 1, 42, 9001 locked in tests/generator.test.ts
```
