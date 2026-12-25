---
name: seo-migrations
description: Plans and executes website migrations without losing organic traffic - domain moves, HTTPS or www changes, URL restructures, CMS or framework replatforms (e.g. WordPress to Next.js) and site merges - with a full URL inventory, a one-to-one 301 redirect map checked for chains and loops, preserved metadata, canonicals, hreflang and structured data, staging crawls, a launch-day checklist, Search Console Change of Address and post-launch monitoring. Use when asked to migrate a site, change URLs, move domains, build a redirect map, or recover rankings after a botched migration.
license: MIT
---

# SEO migrations

A migration is done well when every URL that earned traffic, links or rankings has a
single-hop 301 to its closest equivalent, the new site exposes the same or better
content, metadata and internal links, launch is checked by crawling rather than by
clicking around, and traffic is compared against a saved baseline.

## Classify the migration

| Type | Risk | Key extra steps |
|---|---|---|
| HTTP to HTTPS, or www/non-www | Low | Sitewide rule, HSTS after stable, update canonicals and sitemaps |
| Domain change | High | Change of Address tool in Search Console, keep old domain registered and redirecting for years |
| URL structure change on same domain | Medium-high | Full redirect map, internal link rewrite |
| Replatform (CMS or framework) with same URLs | Medium | Parity crawl: titles, content, canonicals, rendering, status codes |
| Replatform plus URL changes | High | Everything above; avoid combining with a redesign if you can |
| Merging sites or sections | High | Content consolidation decisions per URL, not blanket redirects |

Prefer to change one thing at a time. URL change, redesign, content pruning and domain
move in one release makes any traffic loss impossible to diagnose.

## Phase 1: inventory and baseline (before any code)

Build the list of URLs that matter from several sources and merge them:

```
- [ ] Full crawl of the current site (Screaming Frog, Sitebulb, or a crawler script)
- [ ] XML sitemaps (all of them, including image/news)
- [ ] Search Console: Pages and Performance exports (16 months of queries and pages)
- [ ] Analytics: landing pages with organic sessions over 12+ months
- [ ] Backlinks: Ahrefs/Semrush/Majestic export of linked URLs
- [ ] Server logs: URLs Googlebot actually requests
- [ ] Non-HTML assets with traffic or links: PDFs, images, feeds
```

Save the baseline: organic clicks and impressions per page, rankings for the top 100-500
queries, index coverage counts, Core Web Vitals, crawl stats. Store as dated CSVs in the
migration folder; post-launch comparison depends on them.

## Phase 2: redirect map

Map every inventory URL to its closest equivalent on the new site.

| Old URL situation | Action |
|---|---|
| Same content, new URL | 301 (or 308) to the new URL |
| Content merged into another page | 301 to the merged page |
| Content removed, close substitute exists | 301 to the substitute (a category, not the homepage) |
| Content removed, no substitute, no links or traffic | 404 or 410 |
| Content removed but has valuable backlinks | Keep or recreate a relevant page, or 301 to the most relevant one |
| Parameter variants, tracking URLs | Handle by rule, not per row |

Rules:

- One hop. Old URL redirects straight to the final URL; flatten chains from previous
  migrations too.
- Permanent status: 301 or 308. Not 302, not meta refresh, not JavaScript redirects.
- Never mass-redirect to the homepage; Google treats that as a soft 404.
- Absolute target URLs, final protocol and host, consistent trailing-slash policy.

Check the map before it is implemented (standard library, offline):

```bash
python3 scripts/redirect_map_check.py redirects.csv --inventory old_urls.txt --flatten redirects.flat.csv
```

It reports duplicates, self-redirects, chains, loops, relative targets, many-to-one
collapses and inventory URLs with no mapping, and writes a chain-free map. Fix until it
exits 0.

## Phase 3: implement redirects

Implement at the fastest layer that can hold the whole map: CDN/edge or web server first,
application last.

```nginx
# nginx: exact-path map loaded once, O(1) lookups
map $uri $redirect_to {
    include /etc/nginx/redirects.map;   # lines like: /old-path https://www.example.com/new-path;
}
server {
    if ($redirect_to) { return 301 $redirect_to; }
}
```

```js
// next.config.js - fine for tens to hundreds of rules
module.exports = {
  async redirects() {
    return [
      { source: "/blog/:slug", destination: "/articles/:slug", permanent: true }, // 308
      { source: "/pricing-old", destination: "/pricing", permanent: true },
    ];
  },
};
```

```text
# Netlify _redirects
/blog/*        /articles/:splat   301
/pricing-old   /pricing           301
```

For thousands of one-off rules, use the platform's bulk mechanism (Cloudflare Bulk
Redirects, a web-server map, or middleware backed by a lookup table) instead of a huge
framework config. Read `AGENTS.md` and the hosting config to find the right layer.

## Phase 4: parity on staging

The new site must carry over, for every mapped URL:

- `<title>`, meta description, H1 and main content (or deliberate improvements).
- Self-referencing canonical on the new URL; no canonicals pointing at old URLs.
- hreflang clusters rewritten to new URLs (`hreflang-international-seo`).
- Structured data, Open Graph tags, image alt text.
- Internal links pointing directly at new URLs (not relying on redirects).
- Server-rendered content for pages that were server-rendered before; client-only
  rendering of previously static content is a common hidden loss.
- XML sitemap listing only new, indexable, 200-status URLs.

Crawl staging (behind auth or `noindex`, never blocked only by obscurity) and compare
against the old crawl by URL pair: status, title, H1, canonical, word count, indexability.

Remember to remove staging `noindex`, auth and `Disallow: /` at launch; leaving them on
production is the classic migration disaster.

## Phase 5: launch day

Deploying to production is the user's call: walk through this list, then wait for an
explicit go-ahead.

```
- [ ] Redirects live; spot-check 50 random map rows plus the top 100 traffic URLs
- [ ] robots.txt allows crawling; no stray noindex in HTML or X-Robots-Tag headers
- [ ] New XML sitemap submitted in Search Console
- [ ] Domain moves: both properties verified; Change of Address submitted from the old property
- [ ] Analytics and tag manager firing on the new site; conversions recording
- [ ] Old robots.txt does NOT block old URLs (Google must crawl them to see redirects)
```

Verify redirects from the map (needs network):

```bash
while IFS=, read -r old new; do
  got=$(curl -s -o /dev/null -w "%{http_code} %{redirect_url}" "$old")
  [ "$got" = "301 $new" ] || [ "$got" = "308 $new" ] || echo "MISMATCH $old -> $got (want $new)"
done < <(tail -n +2 redirects.flat.csv)
```

## Phase 6: monitor (8-12 weeks)

| When | Check |
|---|---|
| Daily, week 1 | 404s and 5xx in server logs and Search Console; redirect mismatches; organic sessions vs baseline |
| Weekly | GSC Pages report: indexed new URLs rising, old URLs moving to "Page with redirect" |
| Weekly | Rankings for top queries vs baseline; crawl stats |
| Weeks 4-12 | Page-level clicks compared old URL (baseline) vs new URL |

Some fluctuation for several weeks is normal. A sustained drop on specific page groups
points to a mapping, content or rendering problem on those pages; fix there first.

Keep redirects in place for at least a year, and for domain moves keep the old domain
registered and redirecting indefinitely; links pointing at it never stop arriving.

## Gotchas

- Redirecting while the old robots.txt disallows the old paths: Google never sees the 301s.
- Trailing slash and case mismatches turning one redirect into a chain.
- Query-string URLs with traffic (`?id=123`) ignored by a path-only map.
- Pagination, faceted and tag pages dropped without decisions, losing long-tail traffic.
- Images and PDFs moved to a new CDN path without redirects.
- Hreflang and canonicals still referencing old URLs months later.

## Output template

```markdown
## Migration plan: <old> -> <new> (<type>), launch <date>
**Baseline saved:** <files, date range>
**Inventory:** N URLs (crawl n1, GSC n2, backlinks n3, logs n4) -> M unique
**Redirect map:** M rows, checker clean, implemented at <layer>
**Parity crawl:** differences found and fixed
**Launch checklist:** status per item (awaiting go-ahead)
**Monitoring:** owner, cadence, alert thresholds
```
