#!/usr/bin/env node
// Checks a web app manifest for installability and common mistakes.
// Usage: node check_manifest.mjs <path/to/manifest.webmanifest> [--public <dir>]
//   --public  directory that the site root "/" maps to (e.g. public, dist); when given,
//             icon and screenshot files are checked on disk, including PNG pixel sizes.
// Exit 0 when there are no errors (warnings allowed), 1 otherwise. Node 20+, no dependencies.
import { readFileSync, existsSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';

const args = process.argv.slice(2);
const file = args.find((a) => !a.startsWith('--'));
const pubIdx = args.indexOf('--public');
const publicDir = pubIdx >= 0 ? resolve(args[pubIdx + 1] ?? '.') : null;
if (!file) {
  console.error('usage: node check_manifest.mjs <manifest.webmanifest> [--public <dir>]');
  process.exit(1);
}

const errors = [];
const warns = [];
let m;
try {
  m = JSON.parse(readFileSync(file, 'utf8'));
} catch (err) {
  console.error(`error: cannot read or parse ${file}: ${err.message}`);
  process.exit(1);
}

const base = new URL('https://app.invalid/');
const abs = (u) => new URL(u ?? '.', base);

if (!m.name && !m.short_name) errors.push('name or short_name is required');
if (!m.short_name) warns.push('short_name missing: home screen labels will truncate name');
else if (m.short_name.length > 12) warns.push(`short_name "${m.short_name}" is ${m.short_name.length} chars; keep it to about 12`);
if (!m.start_url) errors.push('start_url is required');
if (!m.id) warns.push('id missing: browsers derive identity from start_url, so changing start_url later creates a "new" app');
const display = m.display ?? 'browser';
if (!['standalone', 'fullscreen', 'minimal-ui'].includes(display)) {
  errors.push(`display is "${display}"; installable PWAs need standalone, fullscreen or minimal-ui`);
}
if (m.scope && m.start_url && !abs(m.start_url).pathname.startsWith(abs(m.scope).pathname)) {
  errors.push(`start_url ${m.start_url} is outside scope ${m.scope}`);
}
if (!m.theme_color) warns.push('theme_color missing (title bar / status bar color)');
if (!m.background_color) warns.push('background_color missing (splash screen color)');

const icons = Array.isArray(m.icons) ? m.icons : [];
if (!icons.length) errors.push('icons array is empty');
const sizesOf = (i) => String(i.sizes ?? '').split(/\s+/).filter(Boolean);
const has = (px, purpose = 'any') => icons.some((i) =>
  (sizesOf(i).includes(`${px}x${px}`) || sizesOf(i).includes('any')) &&
  String(i.purpose ?? 'any').split(/\s+/).includes(purpose));
if (!has(192)) errors.push('no 192x192 icon with purpose "any"');
if (!has(512)) errors.push('no 512x512 icon with purpose "any"');
if (!icons.some((i) => String(i.purpose ?? '').split(/\s+/).includes('maskable'))) {
  warns.push('no maskable icon: Android will shrink the icon onto a white circle');
}
for (const i of icons) {
  const p = String(i.purpose ?? '');
  if (p.includes('any') && p.includes('maskable')) {
    warns.push(`icon ${i.src} uses purpose "any maskable": provide separate files; maskable art looks cropped where "any" is used`);
  }
  if (!i.type) warns.push(`icon ${i.src} has no type (e.g. image/png)`);
}
const shots = Array.isArray(m.screenshots) ? m.screenshots : [];
if (!shots.length) warns.push('no screenshots: Chrome shows the richer install dialog only with them');
else {
  if (!shots.some((s) => s.form_factor === 'wide')) warns.push('no screenshot with form_factor "wide" (desktop install UI)');
  if (!shots.some((s) => s.form_factor !== 'wide')) warns.push('no narrow (mobile) screenshot');
}

function pngSize(path) {
  const buf = readFileSync(path);
  if (buf.length < 24 || buf.toString('ascii', 1, 4) !== 'PNG') return null;
  return [buf.readUInt32BE(16), buf.readUInt32BE(20)];
}

if (publicDir) {
  const manifestDir = dirname(resolve(file));
  for (const item of [...icons, ...shots]) {
    if (!item.src || /^https?:/.test(item.src)) continue;
    const path = item.src.startsWith('/') ? join(publicDir, item.src) : join(manifestDir, item.src);
    if (!existsSync(path)) { errors.push(`file not found for ${item.src} (looked at ${path})`); continue; }
    const dims = pngSize(path);
    const declared = sizesOf(item)[0];
    if (dims && declared && declared !== 'any' && declared !== `${dims[0]}x${dims[1]}`) {
      errors.push(`${item.src} declares ${declared} but the PNG is ${dims[0]}x${dims[1]}`);
    }
  }
}

for (const w of warns) console.log(`warn:  ${w}`);
for (const e of errors) console.log(`error: ${e}`);
console.log(errors.length ? `\n${errors.length} error(s), ${warns.length} warning(s)` : `\nOK: no errors, ${warns.length} warning(s)`);
process.exit(errors.length ? 1 : 0);
