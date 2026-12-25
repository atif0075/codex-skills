---
name: generative-art
description: Builds seeded, reproducible generative and algorithmic art with p5.js or the plain Canvas 2D API - flow fields, noise, recursive subdivision, circle packing, particle systems and L-systems - with a curated palette, composition rules, URL-driven seeds and parameters, high-resolution PNG export and plotter-ready SVG output. Use when asked for generative art, creative coding, a p5.js sketch, algorithmic patterns, procedural backgrounds, or a series of unique outputs from one algorithm.
license: MIT
---

# Generative art

A generative piece is finished when the same seed always produces the same image, most
seeds produce something worth keeping, and the output exports at print resolution. The
algorithm is a means; composition, palette and restraint decide whether it looks like
art or a demo.

## Workflow

- [ ] Agree the output: screen loop, still image (size, DPI), plotter SVG, or web background.
- [ ] Choose the system (table below) and a palette of 3-6 colors.
- [ ] Build a seeded skeleton: seed from URL, one PRNG, parameters in one object.
- [ ] Get one good image, then sweep 20-50 seeds and tune ranges.
- [ ] Add export (PNG at target size, SVG for plotters); record seed and params in file names.

## Pick the system

| Look | System | Key parameters |
|---|---|---|
| Flowing hair, wind, marble | Flow field from 2D noise; particles follow angle | noise scale, step length, line count, angle multiplier |
| Mondrian-like or architectural | Recursive subdivision of rectangles | min size, split probability, ratio range |
| Organic dots, cells | Circle packing with collision checks | radius range, attempts, padding |
| Growth, branches, plants | L-system or recursive branching | rules, angle, depth, length decay |
| Topography | Marching squares contours over noise | levels, noise octaves |
| Grids with variation | Tiled motifs with per-cell rules (Truchet tiles) | tile set, rotation probability |
| Dynamic, living | Particle system with forces | count, drag, attraction, lifetime |

## Seeded skeleton (Canvas 2D, no dependencies)

Never call `Math.random()` directly; route all randomness through one seeded generator so
outputs are reproducible.

```html
<!doctype html><meta charset="utf-8"><title>Flow</title>
<style>html,body{margin:0;background:#111;display:grid;place-items:center;min-height:100vh}canvas{max-width:96vw;max-height:96vh}</style>
<canvas id="c"></canvas>
<script>
const qs = new URLSearchParams(location.search);
const seed = Number(qs.get("seed") ?? Math.floor(Math.random() * 1e9));
const P = { size: Number(qs.get("size") ?? 2000), lines: 1800, step: 2, steps: 260, freq: 3.2 };

function sfc32(a, b, c, d) { return () => { a|=0;b|=0;c|=0;d|=0; const t=(a+b|0)+d|0; d=d+1|0;
  a=b^b>>>9; b=c+(c<<3)|0; c=(c<<21|c>>>11); c=c+t|0; return (t>>>0)/4294967296; }; }
const rand = sfc32(0x9e3779b9, 0x243f6a88, 0xb7e15162, seed >>> 0);
for (let i = 0; i < 15; i++) rand();                       // warm up
const R = (a, b) => a + (b - a) * rand();
const pick = (arr) => arr[Math.floor(rand() * arr.length)];

// value noise, seeded, smooth enough for flow fields
const G = 256, grid = Float32Array.from({ length: G * G }, () => rand());
const fade = (t) => t * t * (3 - 2 * t);
function noise(x, y) {
  const xi = Math.floor(x), yi = Math.floor(y), xf = fade(x - xi), yf = fade(y - yi);
  const g = (i, j) => grid[((yi + j) & (G - 1)) * G + ((xi + i) & (G - 1))];
  const a = g(0,0) + (g(1,0) - g(0,0)) * xf, b = g(0,1) + (g(1,1) - g(0,1)) * xf;
  return a + (b - a) * yf;
}

const palette = pick([["#f2e8cf","#386641","#6a994e","#a7c957","#bc4749"],
                      ["#fefae0","#283618","#606c38","#dda15e","#bc6c25"]]);
const cv = document.getElementById("c"), ctx = cv.getContext("2d");
cv.width = cv.height = P.size;
ctx.fillStyle = palette[0]; ctx.fillRect(0, 0, P.size, P.size);
ctx.lineCap = "round";
const m = P.size * 0.08;                                     // margin: composition breathes
for (let i = 0; i < P.lines; i++) {
  let x = R(m, P.size - m), y = R(m, P.size - m);
  ctx.strokeStyle = pick(palette.slice(1)); ctx.globalAlpha = R(0.35, 0.9);
  ctx.lineWidth = P.size * R(0.0006, 0.0025);
  ctx.beginPath(); ctx.moveTo(x, y);
  for (let s = 0; s < P.steps; s++) {
    const a = noise(x / P.size * P.freq, y / P.size * P.freq) * Math.PI * 4;
    x += Math.cos(a) * P.step * P.size / 1000; y += Math.sin(a) * P.step * P.size / 1000;
    if (x < m || x > P.size - m || y < m || y > P.size - m) break;
    ctx.lineTo(x, y);
  }
  ctx.stroke();
}
document.title = `flow seed=${seed}`;
addEventListener("keydown", (e) => { if (e.key === "s") cv.toBlob((b) => {
  const a = document.createElement("a"); a.href = URL.createObjectURL(b);
  a.download = `flow_seed-${seed}_${P.size}px.png`; a.click(); }); });
</script>
```

Parameters scale with `P.size`, so a 2000px preview and an 8000px print look the same.

## p5.js version

p5.js 2.x is current; many tutorials and the older editor default use 1.x. Check which
the project pins. In 2.x, `preload()` is gone: load assets with `await` inside an
`async setup()`.

```js
let seed;
function setup() {
  createCanvas(2000, 2000);
  pixelDensity(1);                       // export exactly the canvas size
  seed = int(new URLSearchParams(location.search).get("seed") ?? random(1e9));
  randomSeed(seed); noiseSeed(seed);     // seed BOTH: random() and noise()
  noLoop();
}
function draw() {
  background("#f2e8cf");
  // ... all randomness via random(), noise(), never Math.random()
}
function keyPressed() { if (key === "s") saveCanvas(`piece_seed-${seed}`, "png"); }
```

Loading p5 from a CDN needs network; for offline sandboxes vendor `p5.min.js` into the
project or use the plain Canvas skeleton.

## Composition and palette rules

- Margins of 5-10% make most pieces look intentional; full-bleed only on purpose.
- One dominant color (background), one or two supporting, one accent used in under 10%
  of marks.
- Vary one or two things strongly (size, density) and keep the rest consistent.
  Everything random at once reads as noise.
- Create focal density: weight probabilities toward a region (rule of thirds), or leave a
  deliberate void.
- Pull palettes from references or a curated list, not random HSL; random hues clash.
- Line weight relative to canvas size, not absolute pixels.

## Seed sweeps

Generate a contact sheet to tune parameter ranges instead of judging one seed:

```js
// sweep.html?from=1&count=24 renders thumbnails in a grid, each linking to ?seed=n
```

Adjust ranges until at least 70-80% of seeds are good; then curate. Record favourite
seeds with their parameters in `seeds.json`.

## Plotter-ready SVG

For pen plotters, output paths, not pixels: build an SVG string with one `<path>` per
line, no fills, stroke width equal to the pen width, grouped by color (`<g id="pen-1">`)
so each pen is one layer. Merge collinear segments and sort paths to reduce pen travel.
Size the SVG in mm (`width="297mm" height="210mm" viewBox="0 0 297 210"`) so the plotter
software gets real dimensions.

## Performance

- Thousands of strokes: batch into one path per color where possible; avoid changing
  `globalAlpha`/`strokeStyle` per segment.
- Heavy computation (packing, long simulations): run in a Web Worker with
  `OffscreenCanvas`, or precompute and draw once.
- Animated loops: target 60 fps at preview size; drop particle counts on small screens;
  respect `prefers-reduced-motion` by rendering a still frame.

## Gotchas

- `noise()` in p5 is not reseeded by `randomSeed()`; you need `noiseSeed()` too.
- `pixelDensity` defaults to the display density; a 2000px canvas exports at 4000px on a
  Retina screen unless you set `pixelDensity(1)`.
- Browser canvas size limits (often around 16k px per side and a total area cap) cause
  blank exports at very large sizes. Render in tiles if you need more.
- Async loading order, `Date.now()`, window size and a second unseeded `Math.random()`
  call break reproducibility. Derive everything from the seed and the parameter object.

## Verification

1. Load `?seed=123` twice (and in another browser): byte-identical PNG or visually
   identical output.
2. Contact sheet of 24 seeds: count the keepers; tune if under about 70%.
3. Export at target size; open the file and check margins, line weights and DPI
   (pixels = inches x DPI, e.g. 12 in at 300 DPI = 3600 px).

## Deliverable

```text
art/<piece>/
  index.html          # ?seed=&size= parameters, "s" saves PNG
  sweep.html          # seed contact sheet
  seeds.json          # curated seeds with params and notes
  out/<piece>_seed-<n>_<px>px.png | .svg
```

Related: hand-drawn (non-random) SVG art in `$svg-illustration`; 3D scenes in
`$threejs-scenes`.
