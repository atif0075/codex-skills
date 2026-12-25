---
name: http-caching
description: Designs and fixes HTTP caching headers - Cache-Control directives (max-age, s-maxage, no-cache, no-store, private, immutable, stale-while-revalidate), ETag and Last-Modified revalidation with 304s, Vary, and CDN-Cache-Control - so hashed assets cache for a year, HTML revalidates, and personal responses never land in a shared cache. Includes a header checker script. Use when repeat visits re-download everything, users see stale files after a deploy, a CDN serves one user's page to another, or someone asks what Cache-Control to set for a route or asset type.
license: MIT
---

# HTTP caching

Done well means: every response class has an explicit, intentional policy; fingerprinted
assets are fetched once per version; documents and APIs are never served stale beyond
what the product accepts; and nothing personalised can be stored by a shared cache.
Proven with real response headers, not by reading config.

## Policy table (default recommendations)

| Response | Cache-Control | Validator | Why |
|---|---|---|---|
| Fingerprinted assets (`app.3f9a2c1d.js`, hashed CSS, fonts, images) | `public, max-age=31536000, immutable` | Optional | URL changes when content changes; `immutable` stops reload revalidation |
| Un-hashed static files (`/logo.png`, `/robots.txt`) | `public, max-age=3600` (or `no-cache`) | ETag or Last-Modified | Can change without URL change |
| HTML documents | `no-cache` (always revalidate), or `max-age=0, s-maxage=60, stale-while-revalidate=300` with a CDN | ETag | Must pick up new deploys; references hashed assets |
| Public API GET (catalogue, config) | `public, max-age=30, stale-while-revalidate=60` | ETag | Short freshness, cheap revalidation |
| Per-user API / pages (account, cart) | `private, no-cache` (or `max-age=0`) | ETag | Browser may reuse after revalidation; shared caches must not store |
| Secrets, tokens, banking, one-time data | `no-store` | None | Never written to any cache |
| Errors (5xx) | Usually `no-store`; a CDN may use `stale-if-error` on the good response instead | - | Do not cache an outage |

Key meanings people get wrong:

- `no-cache` = store it, but revalidate before every use. It does not mean "do not cache".
- `no-store` = never store. Costs a full download every time and disables bfcache in
  most browsers for documents; use only where data is sensitive.
- `private` = only the browser may store it. `public` allows shared caches even for
  authenticated requests, which is dangerous.
- `s-maxage` overrides `max-age` for shared caches (CDN, proxies) only.
- `immutable` only matters for `max-age` responses on user reload; it is safe only when
  the URL is content-hashed.
- `stale-while-revalidate=N` serves stale for up to N seconds while refreshing in the
  background (supported by browsers and most CDNs).

## Workflow

```
- [ ] 1. Inventory response classes: assets (hashed or not), HTML, APIs, downloads, errors
- [ ] 2. Capture current headers (script below, or curl -sI) for one URL per class
- [ ] 3. Find where headers are set: framework, server config, CDN rules, object storage metadata
- [ ] 4. Write the intended policy per class (table above, adjusted to the product)
- [ ] 5. Implement at the layer closest to the content; remove conflicting overrides
- [ ] 6. Verify headers, 304 revalidation and CDN behaviour; then deploy with approval
```

## Check headers

```bash
python3 scripts/check_cache_headers.py https://example.com/ \
  https://example.com/assets/app-3f9a2c1d.js https://example.com/api/products --revalidate
python3 scripts/check_cache_headers.py --file urls.txt --header "Authorization: Bearer $TOKEN"
```

The script classifies each URL (hashed asset, static asset, HTML, other), prints
`Cache-Control`, `CDN-Cache-Control`, `ETag`, `Last-Modified`, `Vary`, `Age`, flags
policy problems (short-lived hashed assets, HTML cached for long, `public` with
`Set-Cookie`, no validator), and with `--revalidate` sends `If-None-Match` /
`If-Modified-Since` and expects `304`. Exits 1 on any problem. Needs network to reach
the URLs; local dev servers work offline.

Quick manual check:

```bash
curl -sI https://example.com/ | grep -iE 'cache-control|etag|last-modified|vary|age|cf-cache-status|x-cache'
curl -sI -H 'If-None-Match: "abc123"' https://example.com/   # expect 304 when unchanged
```

## Setting headers

```nginx
location /assets/ {            # Vite/webpack hashed output
  add_header Cache-Control "public, max-age=31536000, immutable" always;
}
location / {
  add_header Cache-Control "no-cache" always;
  try_files $uri /index.html;
}
```

```js
// Express
app.use('/assets', express.static('dist/assets', { immutable: true, maxAge: '1y' }));
app.get('/api/products', (req, res) => {
  res.set('Cache-Control', 'public, max-age=30, stale-while-revalidate=60');
  res.json(products); // Express adds a weak ETag and answers 304 automatically
});
```

Object storage (S3, R2, GCS): set `Cache-Control` metadata at upload time
(`aws s3 cp --cache-control "public, max-age=31536000, immutable"`); it does not change
when you edit server config.

Framework defaults to know: Next.js sets long-lived immutable headers on `/_next/static`
and controls page caching itself (`$nextjs-caching`); Vite and webpack emit hashed file
names but leave headers to the server or host.

## ETags and revalidation

- Strong ETag (`"abc"`) means byte-identical; weak (`W/"abc"`) means semantically
  equivalent. Compression layers often convert strong to weak; that is fine for
  `If-None-Match`.
- Multi-server deployments must generate the same ETag for the same content (hash of
  content, not inode or mtime per machine), or every revalidation misses.
- Dynamic responses: compute the ETag from a version or `updated_at`, and return 304
  before doing the expensive render when it matches.

## Vary and shared caches

- `Vary: Accept-Encoding` is normal. `Vary: Accept` is needed when you negotiate formats
  (AVIF/WebP). `Vary: Cookie` or `Vary: User-Agent` fragment the cache so badly that most
  CDNs effectively stop caching; prefer separate URLs or `private`.
- `CDN-Cache-Control` (and vendor variants like `Surrogate-Control`) set CDN-only policy
  without affecting browsers. Cache key design, purging and tag invalidation are covered
  in `$cdn-caching`.
- A response with `Set-Cookie` must not be cached publicly. Most CDNs skip caching it by
  default; some can be configured to ignore it, which leaks sessions.

## Hard rules

- Long `max-age` only on content-hashed URLs. A year-long cache on `/app.js` without a hash
  strands users on old code with no fix except renaming the file.
- Keep old hashed assets available for a while after deploy; cached HTML still references
  them (otherwise chunk-load errors).
- Never mark responses that depend on the user's session `public`.
- Changing production CDN or server cache rules affects all users; show the diff and get
  the user's confirmation before deploying, and plan a purge if a bad policy shipped.

## Verification

- Script exits 0 for one URL per class, with `--revalidate` passing on HTML and APIs.
- Browser: DevTools Network on a reload shows hashed assets "(memory cache)" or
  "(disk cache)" and HTML as 304 or 200 with fresh content after a deploy.
- CDN: second request shows a hit (`Age` > 0, `cf-cache-status: HIT`, `x-cache: Hit`) for
  public classes and never for private ones (test with two different logged-in sessions).

## Report template

```markdown
## HTTP caching policy: <site>
| Class | Example URL | Before | After | Verified |
|---|---|---|---|---|
| Hashed assets | /assets/app-3f9a.js | max-age=3600 | public, max-age=31536000, immutable | script ok |
| HTML | / | max-age=86400 | no-cache + ETag | 304 on revalidate |
| Account API | /api/me | public, max-age=60 | private, no-cache | CDN MISS for both sessions |
Set in: nginx.conf L40-52, server/routes/api.ts
Deploy + CDN purge: pending user approval
```
