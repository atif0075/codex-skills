---
name: image-optimization
description: Cuts image weight on websites without visible quality loss - picks AVIF, WebP or JPEG per image type, compresses with sharp or an image CDN (Cloudinary, imgix, Cloudflare Images, Next.js Image), sizes images to their rendered dimensions, lazy-loads below-the-fold media, prioritises the LCP image and converts GIFs to video. Includes a header-parsing audit script that flags heavy and oversized files. Use when pages ship multi-megabyte images, Lighthouse flags image delivery, LCP is an image, or a build or upload pipeline needs automatic image compression.
license: MIT
---

# Image optimization

Done well means: each image is served at roughly the size it renders, in the most
efficient format the browser accepts, at the lowest quality that is visually
indistinguishable, and the LCP image starts downloading as early as possible while
everything below the fold waits.

## Workflow

```
- [ ] 1. Inventory: where images come from (repo, CMS, user uploads) and how they are served
- [ ] 2. Audit sizes and dimensions (script below + DevTools Network filtered to Img)
- [ ] 3. Choose the pipeline: build-time, image CDN, or framework optimizer
- [ ] 4. Set format + quality defaults; spot-check visually
- [ ] 5. Fix loading behaviour: LCP priority, lazy below the fold, dimensions set
- [ ] 6. Verify bytes saved and LCP unchanged or better
```

## Audit

```bash
python3 scripts/audit_images.py public/ --max-kb 200 --max-dim 2560
python3 scripts/audit_images.py public/ --fail   # exit 1 if anything is flagged (CI use)
```

It reads PNG, JPEG, GIF and WebP headers with the standard library and prints size,
dimensions, bits per pixel and flags: `heavy`, `oversized`, `low-compression` (JPEG/WebP
above 2 bpp), `legacy-format?` (large PNG/GIF, often a photo saved as PNG). AVIF and SVG
are listed without dimensions.

In the browser, compare each image's intrinsic size with its rendered size (DevTools
Elements hover, or Lighthouse `image-delivery-insight`). An image downloaded at 2x its
rendered width on the target DPR is waste.

## Format decision

| Content | Default | Fallback / notes |
|---|---|---|
| Photos, complex imagery | AVIF | WebP, then JPEG (mozjpeg). AVIF is ~20–50% smaller than JPEG at equal quality, slower to encode |
| Screenshots, UI, text-heavy | WebP lossless or PNG via oxipng | AVIF can blur fine text at low quality; check |
| Logos, icons, diagrams | SVG optimised with SVGO | Inline small SVGs; never raster at 4x |
| Transparency + photo content | WebP or AVIF with alpha | PNG photo with alpha is usually the heaviest file on the page |
| Animation | MP4/WebM `<video autoplay muted loop playsinline>` | Animated GIF is 5–20x larger than video |

AVIF and WebP are supported in all current major browsers. Serve fallbacks with
`<picture>` or content negotiation (CDN reads `Accept`, responds with `Vary: Accept`).
Markup for `srcset`, `sizes` and art direction is covered by `$responsive-images`.

## Compression settings (sharp)

```js
import sharp from 'sharp';

const base = sharp(input).rotate()                       // apply EXIF orientation
  .resize({ width: 1600, withoutEnlargement: true });    // cap at max rendered width x DPR

await base.clone().avif({ quality: 50, effort: 4 }).toFile(`${out}.avif`);
await base.clone().webp({ quality: 75 }).toFile(`${out}.webp`);
await base.clone().jpeg({ quality: 78, mozjpeg: true, progressive: true }).toFile(`${out}.jpg`);
```

- sharp strips metadata by default, which removes GPS and camera data; keep it that way
  for user uploads (privacy) and only keep the ICC profile when colour accuracy matters.
- Starting points: AVIF quality 45–60, WebP 70–80, JPEG 72–82. Tune on 5–10 representative
  images by eye at 1x and 2x zoom; use a perceptual metric (SSIMULACRA2, butteraugli,
  DSSIM) if the team wants numbers.
- Widths: generate a small set (e.g. 480, 800, 1200, 1600, 2000) rather than every size.

CLI alternatives when Node is not available: `cwebp -q 75 in.png -o out.webp`,
`avifenc` from libavif, `oxipng -o 4 in.png`, `svgo in.svg -o out.svg`. Installing any of
these needs network or a package manager; ask before installing in a Codex sandbox.

GIF to video:

```bash
ffmpeg -i in.gif -movflags +faststart -pix_fmt yuv420p \
  -vf "scale=trunc(iw/2)*2:trunc(ih/2)*2" -c:v libx264 -crf 28 out.mp4
```

## Pipeline choice

| Situation | Choose |
|---|---|
| Static site, images in repo, fixed set | Build-time (sharp script, Vite/Astro image plugins); commit sources, generate outputs |
| CMS or user uploads, many sizes needed | Image CDN with URL transforms: Cloudinary `f_auto,q_auto`, imgix `auto=format,compress`, Cloudflare Images / `/cdn-cgi/image/width=800,format=auto/` |
| Next.js | `next/image` with `images.formats: ['image/avif', 'image/webp']`; configure `remotePatterns`; watch optimizer CPU and cache on self-hosting |
| Upload endpoint | Resize and re-encode on upload (sharp in a background job), store the derivatives, reject absurd dimensions |

Image CDNs cost money per transform or bandwidth; mention the cost model before
switching providers, and never change DNS or production CDN config without the user's
go-ahead.

## Loading behaviour

```html
<!-- LCP image: in HTML, eager, high priority, explicit size -->
<img src="hero-1600.avif" width="1600" height="900" alt="..." fetchpriority="high">

<!-- Below the fold: lazy, async decode, explicit size -->
<img src="card-800.webp" width="800" height="600" alt="..." loading="lazy" decoding="async">
```

- Always set `width` and `height` (or CSS `aspect-ratio`) so lazy images do not shift
  layout.
- Never `loading="lazy"` on the LCP image or on images in the first viewport.
- Next.js: `preload` (Next 16+, `priority` before) only on the LCP image.
- CSS background images are discovered late and cannot be lazy-loaded natively; for the
  hero, use an `<img>` with `object-fit: cover` instead.
- Placeholders: a dominant colour or a tiny blurred image (LQIP) improves perceived speed;
  inline placeholders over ~1 KB each bloat HTML.

## Caching

Hashed image URLs get `Cache-Control: public, max-age=31536000, immutable`. Un-hashed CMS
URLs need revalidation or a version query parameter. Details in `$http-caching`.

## Verification

- Re-run the audit script: flagged count and total MB drop.
- Network panel on a throttled mobile profile: image bytes per page before and after.
- LCP unchanged or better (a smaller but lazily loaded hero is a regression).
- Visual check of 5 images at 1x and 2x on a high-DPR screen; compare against originals.

## Gotchas

- Re-encoding an already-compressed JPEG at high quality makes it bigger, not smaller.
  Always encode from the highest-quality source available.
- `Vary: Accept` on CDN-negotiated formats is required, or a cache can serve AVIF to a
  client that asked for JPEG.
- Very large AVIF encodes are slow; set `effort` 4 or lower in build pipelines with many
  images, or move encoding off the request path.
- Retina: `2x` assets for full-width heroes on mobile are rarely worth it beyond ~1600 px
  wide; cap DPR at 2.
- Animated WebP/AVIF exist, but `<video>` is still smaller and gives playback control.

## Report template

```markdown
## Images: <site / page>
Before: 42 images, 6.8 MB (home, mobile). After: 1.1 MB.
| Change | Files | Saved |
|---|---|---|
| Photos -> AVIF q50 with WebP/JPEG fallback | 31 | 4.9 MB |
| Hero moved to <img fetchpriority=high>, LCP 3.4 s -> 2.3 s | 1 | - |
Pipeline: <build-time sharp script / CDN transform URLs>
Follow-ups: <CMS uploads still unprocessed>
```
