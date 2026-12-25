#!/usr/bin/env node
// Build a migration worklist for a Next.js pages/ directory.
// Usage: node scripts/pages_inventory.mjs <project-root> [--json]
// Prints one row per route: URL, source file, data-fetching APIs, router/head usage,
// suggested app/ target and an effort score. Exit 0 = ok, 1 = a URL is defined in both
// pages/ and app/ (Next.js build error), 2 = bad arguments or no pages directory.
// Standard library only (Node 20+).
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { join, relative, sep } from 'node:path';

const args = process.argv.slice(2);
const asJson = args.includes('--json');
const root = args.find((a) => !a.startsWith('--'));
if (!root || !existsSync(root) || !statSync(root).isDirectory()) {
  console.error('usage: node pages_inventory.mjs <project-root> [--json]');
  process.exit(2);
}
const pick = (...c) => c.map((d) => join(root, d)).find((d) => existsSync(d));
const pagesDir = pick('pages', 'src/pages');
const appDir = pick('app', 'src/app');
if (!pagesDir) {
  console.error(`no pages/ or src/pages/ under ${root}`);
  process.exit(2);
}

const EXT = /\.(tsx|ts|jsx|js|mdx)$/;
const walk = (dir) =>
  readdirSync(dir, { withFileTypes: true }).flatMap((e) => {
    const p = join(dir, e.name);
    return e.isDirectory() ? walk(p) : EXT.test(e.name) ? [p] : [];
  });

// URL for a pages/ file, or a special role.
const SPECIAL = {
  _app: 'layout.tsx + providers.tsx (client)',
  _document: 'layout.tsx (<html>/<body>)',
  _error: 'error.tsx + global-error.tsx',
  404: 'not-found.tsx',
  500: 'global-error.tsx',
};
const toUrl = (rel) => {
  const noExt = rel.replace(EXT, '').split(sep).join('/');
  const segs = noExt.split('/');
  if (segs[segs.length - 1] === 'index') segs.pop();
  return '/' + segs.join('/');
};
// Normalise dynamic segment names so /blog/[slug] and /blog/[id] collide.
const shape = (url) => url.replace(/\[\[?\.{0,3}[^\]]+\]\]?/g, '[]');

const appPrefix = appDir ? relative(root, appDir).split(sep).join('/') : relative(root, pagesDir).split(sep).join('/').replace(/pages$/, 'app');
const appUrls = new Map();
if (appDir) {
  for (const f of walk(appDir)) {
    const name = f.split(sep).pop().replace(EXT, '');
    if (name !== 'page' && name !== 'route') continue;
    const segs = relative(appDir, f).split(sep).slice(0, -1)
      .filter((s) => !/^\(.*\)$/.test(s) && !s.startsWith('@'));
    appUrls.set(shape('/' + segs.join('/')), relative(root, f));
  }
}

const rows = [];
for (const f of walk(pagesDir).sort()) {
  const rel = relative(pagesDir, f);
  const src = readFileSync(f, 'utf8');
  const base = rel.replace(EXT, '');
  const has = (re) => re.test(src);
  const apis = [];
  if (has(/export\s+(async\s+)?(function|const)\s+getServerSideProps/)) apis.push('getServerSideProps');
  if (has(/export\s+(async\s+)?(function|const)\s+getStaticProps/)) apis.push('getStaticProps');
  if (has(/export\s+(async\s+)?(function|const)\s+getStaticPaths/)) {
    const fb = src.match(/fallback\s*:\s*(true|false|['"]blocking['"])/);
    apis.push(`getStaticPaths(fallback=${fb ? fb[1].replace(/['"]/g, '') : '?'})`);
  }
  if (has(/\.getInitialProps\s*=|getInitialProps\s*\(/)) apis.push('getInitialProps');
  if (has(/revalidate\s*:/)) apis.push('ISR revalidate');
  const usage = [];
  if (has(/from\s+['"]next\/router['"]/)) usage.push('next/router');
  if (has(/router\.query|useRouter\(\)\.query/)) usage.push('router.query');
  if (has(/from\s+['"]next\/head['"]/)) usage.push('next/head');
  if (has(/from\s+['"]next\/amp['"]|amp\s*:\s*true/)) usage.push('AMP (unsupported in app/)');
  if (has(/from\s+['"]next\/legacy\/image['"]/)) usage.push('next/legacy/image');
  if (has(/useEffect\([^)]*fetch\(/s)) usage.push('client fetch in effect');

  let url, target, kind;
  if (SPECIAL[base]) {
    kind = 'special'; url = '-'; target = `${appPrefix}/${SPECIAL[base]}`;
  } else if (base === 'api' || base.startsWith(`api${sep}`)) {
    kind = 'api'; url = toUrl(rel);
    target = `${appPrefix}${url}/route.ts (optional; pages/api can stay)`;
  } else {
    kind = 'page'; url = toUrl(rel);
    target = `${appPrefix}${url === '/' ? '' : url}/page.tsx`;
  }
  let effort = 1 + apis.length + usage.length;
  if (apis.includes('getInitialProps')) effort += 2;
  if (kind === 'special') effort = base === '_app' || base === '_document' ? 3 : 1;
  const conflict = kind !== 'special' && appUrls.has(shape(url)) ? appUrls.get(shape(url)) : null;
  rows.push({ file: relative(root, f), kind, url, apis, usage, target, effort, conflict });
}

const conflicts = rows.filter((r) => r.conflict);
if (asJson) {
  console.log(JSON.stringify({ pagesDir: relative(root, pagesDir) || '.', appDir: appDir ? relative(root, appDir) : null, rows }, null, 2));
} else {
  console.log(`pages dir: ${relative(root, pagesDir)}   app dir: ${appDir ? relative(root, appDir) : '(none yet)'}`);
  console.log(`${rows.length} files: ${rows.filter((r) => r.kind === 'page').length} pages, ${rows.filter((r) => r.kind === 'api').length} API routes, ${rows.filter((r) => r.kind === 'special').length} special files\n`);
  console.log('| Effort | URL | Source | Data APIs | Router/head | Target |');
  console.log('|---|---|---|---|---|---|');
  for (const r of [...rows].sort((a, b) => a.effort - b.effort || a.url.localeCompare(b.url))) {
    console.log(`| ${r.effort} | ${r.url} | ${r.file} | ${r.apis.join(', ') || '-'} | ${r.usage.join(', ') || '-'} | ${r.target} |`);
  }
  console.log('\nEffort: 1 = static page, higher = more data APIs and router/head rewrites. Migrate low scores first.');
}
if (conflicts.length) {
  console.error(`\n${conflicts.length} URL(s) defined in both pages/ and app/ (build error):`);
  for (const c of conflicts) console.error(`  ${c.url}: ${c.file} vs ${c.conflict}`);
  process.exit(1);
}
