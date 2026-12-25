#!/usr/bin/env node
// Inventory every caching decision in a Next.js App Router project.
// Usage: node scripts/cache_inventory.mjs <project-root> [--strict]
// Prints per-file findings and warnings. Exit 0 = ran fine, 1 = warnings with --strict,
// 2 = bad arguments or no app directory found. Standard library only (Node 20+).
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { join, relative } from 'node:path';

const args = process.argv.slice(2);
const strict = args.includes('--strict');
const root = args.find((a) => !a.startsWith('--'));
if (!root || !existsSync(root) || !statSync(root).isDirectory()) {
  console.error('usage: node cache_inventory.mjs <project-root> [--strict]');
  process.exit(2);
}

const appDirs = ['app', 'src/app'].map((d) => join(root, d)).filter((d) => existsSync(d));
if (!appDirs.length) {
  console.error(`no app/ or src/app/ directory under ${root}`);
  process.exit(2);
}

// next.config: is Cache Components on?
let cacheComponents = false;
for (const name of ['next.config.ts', 'next.config.mjs', 'next.config.js', 'next.config.cjs', 'next.config.mts']) {
  const p = join(root, name);
  if (existsSync(p)) {
    const src = readFileSync(p, 'utf8');
    if (/\bcacheComponents\s*:\s*true/.test(src)) cacheComponents = true;
    if (/\b(dynamicIO|useCache)\s*:\s*true/.test(src)) {
      console.log(`config: ${name} uses experimental.dynamicIO/useCache; Next 16 replaces them with cacheComponents`);
    }
  }
}

const SKIP = new Set(['node_modules', '.next', '.git', 'dist', 'out']);
const files = [];
const walk = (dir) => {
  for (const e of readdirSync(dir, { withFileTypes: true })) {
    if (SKIP.has(e.name)) continue;
    const p = join(dir, e.name);
    if (e.isDirectory()) walk(p);
    else if (/\.(tsx?|jsx?|mjs)$/.test(e.name)) files.push(p);
  }
};
for (const d of appDirs) walk(d);
// Data-access helpers often live outside app/.
for (const extra of ['lib', 'src/lib', 'src/server', 'server', 'src/data', 'data']) {
  const p = join(root, extra);
  if (existsSync(p) && statSync(p).isDirectory()) walk(p);
}

const checks = [
  ['segment:dynamic', /export\s+const\s+dynamic\s*=\s*['"]([\w-]+)['"]/g],
  ['segment:revalidate', /export\s+const\s+revalidate\s*=\s*([\w.]+)/g],
  ['segment:fetchCache', /export\s+const\s+fetchCache\s*=\s*['"]([\w-]+)['"]/g],
  ['segment:runtime', /export\s+const\s+runtime\s*=\s*['"]([\w-]+)['"]/g],
  ['segment:dynamicParams', /export\s+const\s+dynamicParams\s*=\s*(\w+)/g],
  ['directive', /['"](use cache(?::\s*\w+)?)['"]/g],
  ['cacheLife', /\bcacheLife\(\s*([^)]*)\)/g],
  ['cacheTag', /\bcacheTag\(\s*([^)]*)\)/g],
  ['fetch:cache', /cache\s*:\s*['"](force-cache|no-store)['"]/g],
  ['fetch:next', /next\s*:\s*\{([^}]*)\}/g],
  ['unstable_cache', /\bunstable_cache\(/g],
  ['noStore', /\b(unstable_noStore|noStore)\(\)/g],
  ['revalidateTag', /\brevalidateTag\(([^)]*)\)/g],
  ['revalidatePath', /\brevalidatePath\(([^)]*)\)/g],
  ['updateTag', /\bupdateTag\(([^)]*)\)/g],
  ['request-api', /\b(cookies|headers|draftMode|connection)\(\)/g],
];

const warnings = [];
let total = 0;
console.log(`Cache Components: ${cacheComponents ? 'ENABLED' : 'not enabled'}`);
console.log(`Scanned ${files.length} files\n`);

for (const f of files.sort()) {
  const src = readFileSync(f, 'utf8');
  const rel = relative(root, f);
  const found = [];
  for (const [label, re] of checks) {
    for (const m of src.matchAll(re)) {
      const line = src.slice(0, m.index).split('\n').length;
      found.push({ label, value: (m[1] ?? '').trim().replace(/\s+/g, ' ').slice(0, 60), line });
    }
  }
  if (!found.length) continue;
  total += found.length;
  console.log(rel);
  for (const x of found) console.log(`  L${x.line}  ${x.label}${x.value ? `  ${x.value}` : ''}`);

  const has = (l) => found.some((x) => x.label === l);
  for (const x of found) {
    if (x.label === 'revalidateTag' && !x.value.includes(',')) {
      warnings.push(`${rel}:${x.line} revalidateTag with one argument is deprecated; pass 'max' or use updateTag in a server action`);
    }
    if (cacheComponents && x.label.startsWith('segment:') && x.label !== 'segment:runtime') {
      warnings.push(`${rel}:${x.line} ${x.label.slice(8)} segment config is not compatible with cacheComponents`);
    }
    if (cacheComponents && x.label === 'segment:runtime') {
      warnings.push(`${rel}:${x.line} runtime export must be removed when cacheComponents is enabled`);
    }
  }
  if (has('directive') && has('request-api') && !found.some((x) => x.value.includes('private'))) {
    warnings.push(`${rel} has "use cache" and cookies()/headers() in one file; confirm the request API is read outside the cached scope`);
  }
  if (has('directive') && !cacheComponents) {
    warnings.push(`${rel} uses "use cache" but cacheComponents is not enabled in next.config`);
  }
  if (has('updateTag') && !/['"]use server['"]/.test(src)) {
    warnings.push(`${rel} calls updateTag outside a "use server" module; it only works in server actions`);
  }
  console.log('');
}

console.log(`${total} caching markers found.`);
if (warnings.length) {
  console.log(`\n${warnings.length} warning(s):`);
  for (const w of warnings) console.log(`  - ${w}`);
  process.exit(strict ? 1 : 0);
}
console.log('No warnings.');
