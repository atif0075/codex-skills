---
name: cdn-caching
description: Configures shared CDN caching on Cloudflare, CloudFront, Fastly, Vercel and Netlify - cache keys and query string or cookie normalization, s-maxage and CDN-Cache-Control TTLs, stale-while-revalidate and stale-if-error, Vary, cache tags and surrogate keys, purge strategy, and debugging HIT, MISS and BYPASS with a bundled probe script. Use when the cache hit ratio is low, users see stale pages after a deploy, the origin melts under traffic, personalized pages leak between users, or you are designing purge-on-publish for a CMS.
license: MIT
---

# CDN caching

A CDN setup is right when static assets are cached for a year under hashed names, HTML
and API responses have short shared TTLs with stale-while-revalidate, the cache key
contains exactly what changes the response and nothing else, personalized responses are
never stored in a shared cache, and content changes reach users through targeted purges
rather than "purge everything".

Browser-side semantics (ETags, conditional requests, `no-cache` versus `no-store`) are
covered by http-caching; this skill is about the shared edge cache.

## Inspect first

1. Read `AGENTS.md`, then find where headers are set: framework config (`next.config`,
   route handlers), `vercel.json`, `netlify.toml` / `_headers`, Cloudflare Cache Rules,
   CloudFront cache policies, Fastly VCL or Compute code, origin server (nginx, Caddy).
2. Probe real responses before changing anything:

```bash
python3 scripts/cache_probe.py https://www.example.com/ --count 3
python3 scripts/cache_probe.py https://www.example.com/assets/app.3f9c1.js --expect-hit
```

The probe needs network. It prints caching headers per request, recognises vendor status
headers (`cf-cache-status`, `x-cache`, `x-vercel-cache`, `cache-status`) and flags
Set-Cookie, `private`, wide `Vary` and missing directives. On a python.org macOS build
that cannot verify TLS, run it with `SSL_CERT_FILE=/etc/ssl/cert.pem`.

3. Collect the hit ratio from the CDN analytics if available, split by content type.

## TTL policy by content type

| Content | Header from origin | Notes |
|---|---|---|
| Hashed assets (`app.3f9c1.js`, fonts, images with content hash) | `public, max-age=31536000, immutable` | Never purge; new deploys use new names |
| Unhashed static files (`/logo.png`, `/robots.txt`) | `public, max-age=3600, s-maxage=86400` | Purge by URL when changed |
| Public HTML | `public, max-age=0, s-maxage=300, stale-while-revalidate=86400, stale-if-error=86400` | Browser revalidates, edge serves fast |
| Public API GET (catalog, prices) | `public, s-maxage=60, stale-while-revalidate=300` | Add cache tags for purge-on-change |
| Logged-in HTML, account APIs | `private, no-store` | Never in a shared cache |
| Errors (5xx) | Short or none | Do not let a transient 500 stick for an hour |

To give the CDN a different TTL than browsers without touching `Cache-Control`, use a
targeted header the CDN strips before forwarding: `CDN-Cache-Control` (RFC 9213, honoured
by Cloudflare, Vercel, Netlify and others), or `Surrogate-Control` on Fastly. Provider
specific variants (`Cloudflare-CDN-Cache-Control`, `Vercel-CDN-Cache-Control`,
`Netlify-CDN-Cache-Control`) target one layer when several CDNs are stacked.

```ts
// Route handler: browsers revalidate, the edge keeps it 5 minutes and serves stale for a day.
return new Response(html, {
  headers: {
    "Content-Type": "text/html; charset=utf-8",
    "Cache-Control": "public, max-age=0, must-revalidate",
    "CDN-Cache-Control": "public, s-maxage=300, stale-while-revalidate=86400, stale-if-error=86400",
    "Cache-Tag": "page,post-123,author-9",
  },
});
```

## Cache keys

The key decides which requests share an object. Too wide means leaks; too narrow means
misses.

| Input | Default rule |
|---|---|
| Query string | Include only parameters the origin reads; drop `utm_*`, `fbclid`, `gclid`; sort the rest |
| Cookies | Exclude from the key; bypass cache when a session cookie is present |
| `Accept-Encoding` | Handled by the CDN's compression normalization; do not add manually |
| `Accept-Language` / country | Prefer distinct URLs (`/de/`) over varying on the header |
| Device type | Prefer responsive HTML; if you must, key on a normalized device class, not `User-Agent` |
| `Authorization` | Requests with it should bypass the shared cache unless the response is explicitly `public` |

`Vary: Cookie`, `Vary: User-Agent` or `Vary: *` effectively disables caching. Remove them
or replace them with normalized key components in the CDN configuration.

Provider notes:

- Cloudflare does not cache HTML by default; it needs a Cache Rule marking it eligible,
  with edge TTL taken from origin headers. Bypass when the session cookie is present.
- CloudFront keys come from the cache policy (headers, cookies, query strings); the origin
  request policy controls what is forwarded without affecting the key. Forwarding all
  headers kills the hit ratio.
- Fastly keys on URL and Host by default; extend with `Vary` or VCL `req.hash`.
- Vercel and Netlify honour `s-maxage` / `CDN-Cache-Control` from functions and invalidate
  the CDN on each deploy.

## Purging

| Strategy | When | How |
|---|---|---|
| Versioned URLs | Assets | Content hash in file name; no purge |
| Purge by URL | Few known pages | Cloudflare `files`, CloudFront invalidation paths, Fastly URL purge |
| Purge by tag or surrogate key | CMS publish, product update touching many pages | `Cache-Tag` (Cloudflare), `Surrogate-Key` (Fastly), `Edge-Cache-Tag` (Akamai) |
| Soft purge (mark stale) | High traffic, origin fragile | Fastly `Fastly-Soft-Purge: 1`; serves stale while refetching |
| Purge everything | Emergencies only | Causes an origin thundering herd; confirm with the user first |

```bash
# Cloudflare: purge by tag (token with Cache Purge permission; needs network)
curl -X POST "https://api.cloudflare.com/client/v4/zones/$ZONE_ID/purge_cache" \
  -H "Authorization: Bearer $CF_API_TOKEN" -H "Content-Type: application/json" \
  --data '{"tags":["post-123"]}'

# CloudFront: invalidate paths (wildcards allowed at the end)
aws cloudfront create-invalidation --distribution-id "$DIST_ID" --paths "/blog/post-123" "/blog/"
```

Wire purges into the publish pipeline: on save in the CMS, emit the tags affected
(post, author, listing pages) and purge them after the database commit, not before.

## Stale handling

- `stale-while-revalidate` lets the edge serve a stale copy while it refetches in the
  background; users never wait on the origin for popular pages.
- `stale-if-error` keeps serving the last good copy when the origin returns 5xx or times
  out. Combine with origin shielding (tiered cache, Origin Shield) so one edge, not
  hundreds, refetches.
- Support differs per CDN and per plan; confirm with the probe that a stale response is
  served (status `STALE`, `UPDATING`, or a growing `Age` beyond `s-maxage`).

## Verification

- [ ] Probe shows a MISS then HIT for each content class with the intended TTL.
- [ ] A request with a session cookie or `Authorization` returns BYPASS or a private
      response, never a shared HIT.
- [ ] Changing a tagged item and purging its tag updates the page within seconds.
- [ ] `utm_*` variations of a URL hit the same cache object.
- [ ] Hit ratio tracked after the change; target above 90% for static assets.

## Gotchas

- `Set-Cookie` on a cacheable response either disables caching or, worse on some setups,
  caches one user's cookie for everyone. Strip cookies from public responses.
- Caching redirects (301) at the edge for a year makes a wrong redirect very hard to undo.
  Use short TTLs on redirects until they are proven.
- A 404 cached for hours after publishing a page looks like a deploy bug. Give 404 a short
  TTL.
- Two CDNs stacked (Cloudflare in front of Vercel or CloudFront) each cache separately;
  purge both layers or use per-layer headers.
- Purging does not clear browser caches; long browser `max-age` on unhashed URLs cannot
  be recalled.

## Output

```markdown
## CDN cache review: <site>
| Path class | Current headers | Status (probe) | Proposed headers | Key changes |
- Cache key changes: <query params dropped, cookies bypass rule>
- Purge plan: <tags emitted on publish, API call, who triggers it>
- Risks: <personalized pages, cookies, stacked CDNs>
- Verified: <probe output summary before and after>
```
