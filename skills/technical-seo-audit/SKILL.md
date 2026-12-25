---
name: technical-seo-audit
description: Audits a site's crawlability and indexation end to end — status codes, redirect chains, canonicals, noindex and X-Robots-Tag, robots.txt, XML sitemaps, rendering, duplicate URLs and Core Web Vitals — and returns a prioritized fix list tied to evidence. Use when pages are not indexed, traffic dropped after a release, Search Console shows "Crawled - currently not indexed" or canonical conflicts, or before and after a redesign, framework change or launch.
license: MIT
---

# Technical SEO audit

A good audit ends with a short list of fixes ranked by how many indexable, valuable URLs
each one affects, every finding backed by a URL, a status code, a header or a report
row. A long list of tool warnings with no ranking is not an audit.

## Ground rules

- Audit what Googlebot receives, not what the browser shows after login or cookies.
  Fetch raw HTML with `curl`, compare with rendered HTML (URL Inspection in Search
  Console, or a headless browser), and note the difference.
- Never crawl a site the user does not own or have permission to test. Keep crawl rate
  polite (default 0.5 s between requests) and respect robots.txt unless auditing your
  own staging environment.
- Crawling needs network access. In a sandbox with network off, ask for approval or work
  from exports the user provides (crawler CSV, Search Console exports, server logs).
- Every finding gets a severity from the table below. Cosmetic issues on ten URLs never
  outrank an indexation blocker on ten thousand.

## Severity model

| Severity | Meaning | Examples |
|---|---|---|
| Critical | Valuable pages cannot be crawled or indexed | Sitewide `noindex`, `Disallow: /`, canonicals all pointing at the homepage, 5xx on templates, JS-only content that fails to render |
| High | Signals conflict or crawl is wasted at scale | Canonical to a redirect/404, sitemap full of non-200 URLs, faceted URLs crawlable without limit, redirect chains on internal links |
| Medium | Weak but working | Missing self-canonicals, duplicate titles on a template, orphan pages, deep click depth |
| Low | Hygiene | Missing meta descriptions, single redirect hops in old content |

## Workflow

```
- [ ] 1. Scope: domains, protocols, subdomains, key templates, recent changes
- [ ] 2. Collect evidence: crawl, Search Console, robots.txt, sitemaps, logs
- [ ] 3. Check indexation controls per template
- [ ] 4. Check URL canonicalization and duplicates
- [ ] 5. Check redirects and status codes
- [ ] 6. Check rendering and content parity
- [ ] 7. Check page experience (CWV, mobile, HTTPS)
- [ ] 8. Rank findings and write the report
```

### 1. Scope

- Read `AGENTS.md` and the repo's routing/config to learn the framework, rendering mode
  (SSR, SSG, CSR) and where headers, redirects and meta tags are set.
- List templates (home, category, product/article, search, tag, pagination, user
  profile). Pick 3–5 sample URLs per template; most technical issues are per-template.
- Ask what changed recently: deploys, CMS migrations, domain or protocol moves. A traffic
  drop dated to a deploy is usually a template-level regression.

### 2. Collect evidence

Run the bundled crawler against the site (network required):

```bash
python3 scripts/crawl_audit.py https://www.example.com/ --max-pages 1000 --out crawl.csv
```

It follows internal links on the start host, records each URL's status, redirect hops,
canonical, meta robots and X-Robots-Tag, title, H1 count, click depth and inlinks, and
prints grouped issues. Exit code 1 means error-level findings (broken targets, canonicals
to non-200 URLs, multiple canonicals). For large sites, use it on a sample per template and
ask for a full crawler export (Screaming Frog, Sitebulb) instead.

Spot-check individual URLs:

```bash
curl -sI https://www.example.com/page | grep -iE '^(HTTP|location|x-robots-tag|link|content-type)'
curl -sL -o /dev/null -w '%{http_code} %{num_redirects} %{url_effective}\n' http://example.com/page
curl -s https://www.example.com/page | grep -ioE '<(link[^>]+canonical|meta[^>]+robots)[^>]*>'
curl -s -A 'Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)' -I https://www.example.com/
```

Also gather: `robots.txt`, every sitemap (start from robots.txt `Sitemap:` lines),
Search Console Page indexing report, Crawl stats (Settings), and server logs filtered to
verified Googlebot if available. Hand Search Console analysis to `google-search-console`
and sitemap/robots detail to `sitemaps-robots` when they need depth.

### 3. Indexation controls

For each template, record the effective directive from all sources:

| Source | Check |
|---|---|
| `<meta name="robots">` / `googlebot` | `noindex`, `nofollow`, `none`, `max-snippet` |
| `X-Robots-Tag` header | Often set by CDN or framework for PDFs, previews, staging |
| robots.txt | A disallowed URL cannot be crawled, so its `noindex` is never seen |
| Rendered vs raw HTML | JS that adds or removes `noindex` after load is unreliable |

Rules:

- `noindex` plus `Disallow` on the same URL is a contradiction: Google may index the URL
  without content from external links. To remove a URL, allow crawling and serve
  `noindex` (or 404/410) until it drops out, then optionally disallow.
- Staging `noindex` leaking to production is the most common critical finding after a
  release. Grep the codebase for it:

```bash
grep -rniE "noindex|x-robots-tag" --exclude-dir=node_modules --exclude-dir=.next \
  --include='*.ts' --include='*.tsx' --include='*.js' --include='*.mjs' --include='*.json' \
  --include='*.yml' --include='*.yaml' --include='*.toml' --include='*.conf' --include='*.php' .
grep -rnE '^\s*Disallow:\s*/\s*$' --include='robots*' .   # a bare "Disallow: /" blocks everything
```

### 4. Canonicalization and duplicates

- Each indexable page should carry one absolute self-referencing `rel=canonical` that
  returns 200 and is not itself redirected or noindexed. Multiple canonical tags cause
  Google to ignore all of them.
- Pick one host and protocol (`https://www.` or `https://`) and 301 every variant to it.
  Test all four combinations of http/https and www/non-www.
- Trailing slash, uppercase paths, `index.html`, tracking parameters (`utm_*`, `gclid`)
  and sort/filter parameters create duplicates. Canonicalize parameters that do not change
  the main content; let parameters that do (pagination, real filters with demand) self-canonicalize.
- Paginated series: each page self-canonicalizes. Never canonicalize page 2+ to page 1;
  Google no longer uses `rel=prev/next` as an indexing signal.
- Canonical is a hint. If Search Console says "Duplicate, Google chose different
  canonical than user", the internal links, sitemaps, redirects and hreflang disagree
  with the tag. Align all signals rather than repeating the tag louder.

### 5. Redirects and status codes

| Situation | Correct response |
|---|---|
| Permanent move | 301 or 308, one hop, to the final 200 URL |
| Temporary (A/B, maintenance) | 302/307; 503 with `Retry-After` for planned downtime |
| Removed, no replacement | 404 or 410 (410 drops slightly faster) |
| Removed, close replacement exists | 301 to the closest equivalent, not the homepage |
| "Not found" page returning 200 | Soft 404: fix to return 404 |

- Google follows up to 10 hops but chains waste crawl and dilute reliability. Flatten
  to one hop and update internal links to point at final URLs.
- Meta refresh and JS redirects work but are weaker and slower. Prefer server redirects.
- Site moves and bulk URL changes belong to `seo-migrations`.

### 6. Rendering and content parity

- Compare `curl` output with the rendered DOM. Primary content, links (`<a href>`, not
  `onclick`), titles, canonicals and structured data should be in the server HTML for
  important templates. Client-only rendering is indexable but delayed and fragile.
- Blocked resources: if robots.txt disallows JS/CSS/API paths the page needs to render,
  Googlebot renders a broken page. Check in URL Inspection's rendered screenshot.
- Infinite scroll and "load more" must have paginated URLs with real links.
- Mobile and desktop must serve the same content and directives (mobile-first indexing).

### 7. Page experience

- Core Web Vitals at the 75th percentile of real users (CrUX or Search Console report):
  LCP ≤ 2.5 s, INP ≤ 200 ms, CLS ≤ 0.1. INP replaced FID in March 2024; ignore FID-era
  advice. Diagnosis and fixes belong to `core-web-vitals`.
- HTTPS everywhere, no mixed content, HSTS once all subdomains are HTTPS.
- No intrusive interstitials covering content on mobile load.

### 8. Rank and report

Rank by (pages affected × page value) and effort. Fix order is almost always:
indexation blockers → canonical/redirect conflicts → crawl waste → rendering → hygiene.

## Gotchas

- `curl` without `-A` may get a different response than Googlebot if the CDN or bot
  protection varies by user agent. Test both; verify real Googlebot by reverse DNS, not
  by the UA string.
- A 200 response on `/robots.txt` that is actually an HTML error page means Google
  treats it as an empty file (crawl everything). A 5xx on robots.txt can pause crawling.
- Hreflang, canonical and sitemap must all reference the same canonical URLs; one
  disagreeing signal is enough for Google to pick its own canonical.
- Search Console data lags 2–3 days and the Page indexing report updates slower. Do not
  declare a fix failed after one day.
- "Discovered - currently not indexed" on a large share of URLs is usually quality or
  crawl-budget driven, not a tag problem. Check internal linking and thin templates.

## Verification

- Re-run `scripts/crawl_audit.py` after fixes; error-level count must be 0 and the
  redirect/canonical counts should drop to the expected baseline.
- For each fixed template, run URL Inspection → Test live URL and confirm "URL is
  available to Google", the user-declared canonical, and correct rendered HTML.
- Resubmit affected sitemaps and use Validate fix in the Page indexing report; track the
  validation over the following 2–4 weeks.

## Output template

```markdown
# Technical SEO audit: example.com (YYYY-MM-DD)
Scope: https://www.example.com, 1,000 URLs crawled, templates: home, category, product, blog.

## Critical
1. **Product pages send `X-Robots-Tag: noindex`** (≈12,400 URLs)
   Evidence: `curl -sI /p/blue-widget` → `x-robots-tag: noindex`; set in `next.config.js:42`.
   Fix: limit the header to preview deployments. Effort: S.

## High
2. **Canonicals point to redirected URLs** (318 URLs) ...

## Medium / Low
...

## Verified healthy
robots.txt, HTTPS redirects, sitemap index (all 200, all canonical).

## Next checks
Validate fix in Search Console after deploy; re-crawl in 7 days.
```
