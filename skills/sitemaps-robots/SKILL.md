---
name: sitemaps-robots
description: Writes, fixes and validates XML sitemaps, sitemap indexes and robots.txt — 50,000-URL and 50 MB limits, accurate lastmod, wildcard and longest-match rules, per-crawler groups including AI crawlers — and manages crawl budget on large sites. Use when creating or generating sitemap.xml, editing robots.txt, Search Console reports sitemap errors or "Indexed, though blocked by robots.txt", faceted URLs are eating crawl, or you need to check whether a URL is blocked.
license: MIT
---

# Sitemaps and robots.txt

Done well: robots.txt blocks only URL spaces that should never be crawled and never
blocks anything that must be rendered or de-indexed; every sitemap lists only canonical,
indexable 200 URLs with truthful `lastmod`, and both files are tested before deploy.

## Mental model

| File | Controls | Does not control |
|---|---|---|
| robots.txt | Crawling (whether a bot may fetch a URL) | Indexing. A blocked URL can still be indexed from links, without content |
| `noindex` (meta or `X-Robots-Tag`) | Indexing | Crawling. The bot must be allowed to fetch the page to see it |
| XML sitemap | Discovery and recrawl hints | Inclusion. Listing a URL does not force indexing |

## Workflow

```
- [ ] 1. Inventory: find existing robots.txt, sitemap generators, CDN/edge rules
- [ ] 2. Decide what should be crawled, indexed and listed per URL pattern
- [ ] 3. Write or generate robots.txt
- [ ] 4. Generate sitemaps from the source of truth
- [ ] 5. Validate both with scripts/seo_files.py
- [ ] 6. Deploy, submit, monitor
```

### 1. Inventory

- Read `AGENTS.md`, then find generators: `grep -rniE "sitemap|robots" --exclude-dir=node_modules -l .`
  Common sources: Next.js `app/sitemap.ts`/`app/robots.ts` (see `nextjs-seo`),
  `next-sitemap`, `@astrojs/sitemap`, WordPress core or SEO plugins, static files in
  `public/`, CDN workers that rewrite `/robots.txt`.
- Fetch production versions (network needed): `curl -s https://www.example.com/robots.txt`
  and every `Sitemap:` URL it lists. Check robots.txt returns 200 with `text/plain`.

### 2. Decide per URL pattern

| Pattern | Crawl | Index | In sitemap |
|---|---|---|---|
| Canonical content pages | allow | yes | yes |
| Internal search results `/search?q=` | disallow | no | no |
| Filter/sort permutations with no search demand | disallow pattern (or canonicalize if few) | no | no |
| Filter combos with real demand (e.g. `/shoes/red`) | allow | yes | yes, as clean URLs |
| Cart, checkout, account, admin | disallow | no | no |
| Pages being removed from the index | **allow** + `noindex` until gone | no | no |
| JS, CSS, images, API endpoints needed for rendering | allow | n/a | no |
| Staging/preview hosts | auth or `noindex` header; not robots.txt alone | no | no |

### 3. robots.txt

```text
# https://www.example.com/robots.txt
User-agent: *
Disallow: /cart
Disallow: /account/
Disallow: /search
Disallow: /*?*sort=
Disallow: /*?*sessionid=
Allow: /search/help$

Sitemap: https://www.example.com/sitemap_index.xml
```

Matching rules Google applies (RFC 9309):

- A crawler obeys only the single most specific `User-agent` group that matches it, and
  ignores `*` rules entirely if a named group exists. If you add `User-agent: Googlebot`,
  repeat every shared rule inside it.
- Paths are case-sensitive prefixes; `*` matches any sequence, `$` anchors the end.
- The longest matching rule wins; on a tie, `Allow` wins.
- `Crawl-delay` is ignored by Google (Bing honors it). `Noindex:` in robots.txt is not
  supported. Google reads only the first 500 KiB.
- `Sitemap:` lines are global, must be absolute URLs, and may point to other hosts you
  have verified.
- Unreachable robots.txt (5xx) can halt crawling for the site; 4xx means "no rules".

AI crawler controls are separate user agents. Training and search-retrieval bots are
distinct; decide per bot with the user, because blocking a search bot removes the site
from that product's answers:

```text
User-agent: GPTBot          # OpenAI model training
Disallow: /

User-agent: OAI-SearchBot   # ChatGPT search results; keep allowed to appear there
Allow: /

User-agent: Google-Extended # Gemini training/grounding; does not affect Google Search
Disallow: /
```

Verify user-agent tokens in each vendor's current documentation before shipping; they
change. For citation strategy, hand off to `ai-search-optimization`.

### 4. Sitemaps

Rules:

- Max 50,000 URLs and 50 MB uncompressed per file; gzip is fine. Above that, use a
  sitemap index (max 50,000 child sitemaps; indexes cannot nest).
- Absolute canonical URLs only, same protocol and host as the canonical tag. No
  redirects, 404s, `noindex` pages, parameters you canonicalize away, or blocked URLs.
- `lastmod` in W3C Datetime (`2026-10-28` or `2026-10-28T09:30:00+00:00`), changed only
  when the main content changes. Setting every `lastmod` to the build time teaches Google
  to ignore it. Google ignores `<priority>` and `<changefreq>`; omit them.
- Escape `&` as `&amp;` in `<loc>`. Use UTF-8.
- Split by type (`sitemap-products-1.xml`, `sitemap-articles.xml`) so Search Console
  shows indexing coverage per section.
- Generate from the database or content source, not by crawling your own site.
- Image, video and news extensions exist; add them only when those assets matter for
  search. Hreflang alternates can live in sitemaps (see `hreflang-international-seo`).

Minimal generator pattern:

```python
from xml.sax.saxutils import escape

def write_sitemap(rows, path):
    """rows: iterable of (absolute_url, updated_at datetime with tzinfo)."""
    with open(path, "w", encoding="utf-8") as fh:
        fh.write('<?xml version="1.0" encoding="UTF-8"?>\n')
        fh.write('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        for url, updated in rows:
            fh.write(f"  <url><loc>{escape(url)}</loc>"
                     f"<lastmod>{updated.isoformat(timespec='seconds')}</lastmod></url>\n")
        fh.write("</urlset>\n")
```

### 5. Validate

```bash
# Sitemap structure, limits, lastmod format, host, and robots.txt conflicts (offline on files)
python3 scripts/seo_files.py sitemap public/sitemap.xml --host www.example.com --robots public/robots.txt

# Test specific URLs against robots.txt with Google's precedence rules
python3 scripts/seo_files.py robots public/robots.txt /search/help '/shop?sort=price' /assets/app.js
python3 scripts/seo_files.py robots https://www.example.com/robots.txt /blog/ --agent OAI-SearchBot
```

Exit code 1 means a sitemap error or a tested URL is blocked. Python's built-in
`urllib.robotparser` uses first-match prefix logic and ignores wildcards, so do not use
it to answer "is this blocked?" questions.

Also check sitemap URLs actually return 200 and self-canonicalize. Sample 50 with network
access:

```bash
grep -oE '<loc>[^<]+' sitemap.xml | sed 's/<loc>//' | shuf -n 50 | \
  xargs -I{} curl -s -o /dev/null -w '%{http_code} {}\n' {} | grep -v '^200'
```

(`shuf` is GNU; on macOS use `gshuf` or `sort -R`.)

### 6. Deploy and monitor

- Reference sitemaps in robots.txt and submit the index in Search Console (Sitemaps
  report) and Bing Webmaster Tools. The old Google sitemap ping endpoint is retired; do
  not build it into deploy hooks. IndexNow notifies Bing, Yandex and others, not Google.
- In Search Console, compare "Discovered URLs" per sitemap with indexed counts in the
  Page indexing report filtered by that sitemap.

## Crawl budget (large sites only)

Crawl budget matters for roughly 1M+ URLs or sites whose URLs change daily at scale.
Signs: Crawl stats show many requests to parameter URLs, important new pages take weeks
to be crawled, "Discovered - currently not indexed" grows. Fixes in order:

1. Stop generating crawlable infinite spaces (calendars, faceted combos, session IDs).
2. Disallow the pattern in robots.txt once it has no indexed value.
3. Return real 404/410 for removed content instead of soft 404s.
4. Keep server response fast; Googlebot slows down when the host slows or errors.
5. Keep sitemaps limited to URLs you want indexed and `lastmod` accurate.

## Gotchas

- A CDN or framework may serve its own robots.txt that overrides the file in the repo.
  Always validate the production URL, not only the source file.
- `Disallow:` with an empty value allows everything; `Disallow: /` blocks everything. A
  staging robots.txt promoted to production is a classic outage.
- Robots rules are matched against the URL-encoded path; non-ASCII paths must be
  percent-encoded in the file.
- Robots.txt changes are cached by Google for up to about 24 hours.
- Search Console "Indexed, though blocked by robots.txt": decide whether the URL should be
  indexed. If not, unblock it and serve `noindex`; if yes, unblock it.

## Output

When delivering changes, report:

```markdown
**robots.txt:** added Disallow for /*?*sort= (12k crawled-not-indexed URLs); no rendering
paths blocked (tested /_next/static/*, /api/products with seo_files.py).
**Sitemaps:** index + 4 children, 182,340 URLs, all canonical; lastmod from updated_at.
**Validation:** seo_files.py sitemap exit 0 on all files; 50-URL sample all 200.
**Next:** submit sitemap_index.xml in Search Console; recheck coverage in 14 days.
```
