---
name: hreflang-international-seo
description: Plans and implements international SEO - choosing ccTLDs, subfolders or subdomains, defining the locale set, and writing hreflang annotations in HTML head, HTTP Link headers or XML sitemaps with x-default, self-references, return links and matching canonicals - then validates every cluster with a bundled checker. Use when launching a site in new countries or languages, adding hreflang, fixing wrong-country rankings or missing return links, or reviewing an i18n routing change.
license: MIT
---

# International SEO and hreflang

Done well means: every localized page is crawlable at its own stable URL, self-canonical,
and listed in one hreflang cluster whose members all declare the identical set of
alternates, including themselves and an x-default. Searchers in each market land on
their version, and no locale is lost to duplicate clustering or a geo-redirect.

## Before changing anything

1. Read `AGENTS.md` for the framework, build and deploy commands.
2. Find where locales are defined: i18n config (`next.config.*`, `astro.config.*`,
   `nuxt.config.*`, Rails/Django locale settings), routing middleware, CMS market settings.
3. Find where `<head>` is rendered and whether hreflang already exists. Platforms often
   emit it on their own (Shopify Markets, WPML, Polylang, Yoast, headless CMS plugins).
   Two generators produce two conflicting sets; keep exactly one source of truth.
4. Check sitemaps (`public/sitemap*.xml`, generated `sitemap.ts`, CDN or plugin output)
   for `xhtml:link` entries.
5. Check edge and middleware redirects: geo-IP, `Accept-Language` or cookie-based
   redirects decide what Googlebot can reach.
6. Ask for the business intent if unclear: which countries are sold to, which languages
   are actually translated, whether prices, currency, shipping or legal terms differ by country.

## Workflow

```
- [ ] Inventory locales and the markets they serve (language only vs language+region)
- [ ] Confirm or choose URL structure (ccTLD / subfolder / subdomain)
- [ ] Define the code for each version and the x-default target
- [ ] Map equivalent pages across locales (one row per page, one column per locale)
- [ ] Pick one annotation method and implement it from that map
- [ ] Make each localized page self-canonical; remove cross-locale canonicals
- [ ] Remove or soften geo/language auto-redirects
- [ ] Run scripts/hreflang_check.py on built output or staging; fix until clean
- [ ] After launch: URL Inspection per locale, Page indexing, country performance
```

## Choose the URL structure

| Option | Use when | Costs |
|---|---|---|
| Subfolders `example.com/de/` | Default. One domain, shared authority, simplest ops | Weaker country signal than a ccTLD; needs hreflang and local content to target |
| ccTLDs `example.de` | Separate legal entities, strong local brand, country-specific catalogue | Each domain builds authority alone; more domains, certs, Search Console properties |
| Subdomains `de.example.com` | Infrastructure forces separate hosting per market | Authority sharing is less certain than subfolders; no targeting advantage |
| URL parameters `?lang=de` | Avoid for new builds | Easy to drop in links and canonicals; harder to crawl and report on |
| Same URL, content by cookie, IP or header | Never for indexable content | Google crawls mostly from US IPs without cookies; other versions are invisible |

Rules:

- Search Console no longer offers a country-targeting setting (retired in 2022), so a
  gTLD subfolder cannot be geotargeted by configuration; hreflang plus genuinely local
  content (currency, prices, addresses, phone numbers, shipping terms) carry the signal.
- Generic ccTLDs such as `.io`, `.co`, `.me` and `.tv` are treated as generic, not as
  country domains.
- Never change structure without a migration plan: changing URLs is a site migration.

## Define the locale set and codes

Format: `language[-Script][-REGION]`. Language is ISO 639-1, region is ISO 3166-1
alpha-2, script is ISO 15924. Values are case-insensitive; write `en-GB` by convention.

| Value | Status |
|---|---|
| `de`, `en-GB`, `fr-CA`, `pt-BR`, `zh-Hant`, `zh-Hans-SG` | Valid |
| `x-default` | Valid; the fallback for unmatched users |
| `en-UK` | Invalid: the country is `GB` |
| `en-EU`, `es-419`, `en-UN` | Invalid: reserved or UN M.49 codes are ignored; list the countries |
| `gb`, `us`, `ca` alone | Invalid or wrong: a value must start with a language (`ca` is Catalan) |
| `be` meaning Belgium | Wrong: `be` is Belarusian; use `nl-BE`, `fr-BE`, `de-BE` |
| `en_US` | Invalid: hyphen, not underscore |
| `iw`, `in`, `ji` | Deprecated; use `he`, `id`, `yi` |

Decisions:

- **Language only** (`de`) when one translation serves every country that speaks it.
- **Language + region** only when content differs by country: prices, currency,
  availability, spelling, legal terms. A region code on identical content adds nothing.
- **Add a generic fallback** when a language has regional variants: `en-GB` + `en-US` +
  `en` (pointing at the variant best for everyone else). Without it, an Australian
  English searcher gets whichever version Google picks.
- **x-default** points at a language selector or the version you want for everyone
  unmatched, usually the global English page. One x-default per cluster.
- Several codes may share one URL (`en` and `x-default` on the same page is normal).
  One code must never point at two URLs within a cluster.

## Map equivalents before writing tags

hreflang links equivalent pages, not sections. Build the map as data, then generate tags:

```csv
key,en,de,fr-CA,x-default
pricing,https://example.com/pricing,https://example.com/de/preise,https://example.com/fr-ca/tarifs,https://example.com/pricing
blog/launch,https://example.com/blog/launch,https://example.com/de/blog/start,,https://example.com/blog/launch
```

- A blank cell means no equivalent: omit that locale for that page. Never point at the
  other locale's homepage as a stand-in.
- Only include URLs that return 200, are indexable and self-canonical. No redirects,
  4xx, `noindex` or parameter variants.
- Use the exact final URL form: protocol, host, trailing slash and case must match the
  canonical. `https://example.com/de` and `https://example.com/de/` are different URLs.

## Implement with one method

All three are equivalent for Google. Pick one per page type; mixing gives no benefit and
makes conflicts likely.

| Method | Use when |
|---|---|
| HTML `<link>` in `<head>` | Default for HTML pages; under roughly 20 locales |
| XML sitemap `xhtml:link` | Many locales (head bloat), or templates you cannot edit |
| HTTP `Link` header | Non-HTML files such as PDFs |

HTML, emitted identically on every member of the cluster:

```html
<link rel="canonical" href="https://example.com/de/preise">
<link rel="alternate" hreflang="en" href="https://example.com/pricing">
<link rel="alternate" hreflang="de" href="https://example.com/de/preise">
<link rel="alternate" hreflang="fr-CA" href="https://example.com/fr-ca/tarifs">
<link rel="alternate" hreflang="x-default" href="https://example.com/pricing">
```

Sitemap: one `<url>` per page, each listing the full set including itself:

```xml
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
        xmlns:xhtml="http://www.w3.org/1999/xhtml">
  <url>
    <loc>https://example.com/pricing</loc>
    <xhtml:link rel="alternate" hreflang="en" href="https://example.com/pricing"/>
    <xhtml:link rel="alternate" hreflang="de" href="https://example.com/de/preise"/>
    <xhtml:link rel="alternate" hreflang="x-default" href="https://example.com/pricing"/>
  </url>
  <url>
    <loc>https://example.com/de/preise</loc>
    <xhtml:link rel="alternate" hreflang="en" href="https://example.com/pricing"/>
    <xhtml:link rel="alternate" hreflang="de" href="https://example.com/de/preise"/>
    <xhtml:link rel="alternate" hreflang="x-default" href="https://example.com/pricing"/>
  </url>
</urlset>
```

Sitemap limits still apply (50,000 URLs and 50 MB uncompressed per file); hreflang
inflates file size fast, so split by locale or section and list the files in a sitemap
index. Cross-domain clusters (ccTLDs) are fine; to list another host's URLs in one
sitemap, verify both hosts in Search Console.

HTTP header for a PDF:

```
Link: <https://example.com/guide.pdf>; rel="alternate"; hreflang="en",
      <https://example.com/de/leitfaden.pdf>; rel="alternate"; hreflang="de"
```

Framework notes:

- Next.js App Router: set `metadataBase`, then `alternates: { canonical, languages: {
  'en': '/pricing', 'de': '/de/preise', 'x-default': '/pricing' } }` in
  `generateMetadata`; `sitemap.ts` entries accept `alternates.languages` too. For the
  rest of Next.js metadata, use the nextjs-seo skill.
- Generate tags from the route map, never from "the current path with the prefix
  swapped": translated slugs (`/preise` vs `/pricing`) break that shortcut.
- Render hreflang server-side. Tags injected by client JavaScript depend on rendering
  and are missed by most validators.

## Canonical interplay

- Every localized page canonicalizes to itself. A German page canonical to the English
  page tells Google to drop the German URL, and its hreflang is then ignored.
- hreflang targets must be the canonical URLs. A target that canonicalizes elsewhere,
  redirects or is noindexed breaks the pair.
- Translated pages are not duplicates. Same-language regional pages with near-identical
  content (`en-GB` vs `en-US` with only a currency symbol changed) may be clustered by
  Google, which picks one canonical. Make them differ where it matters to the user:
  prices, currency, spelling, shipping, contact details, legal copy.
- Paginated and filtered pages: hreflang only between true equivalents (page 2 to page 2),
  each with its own self-canonical.

## Redirects and language detection

- Do not auto-redirect by IP or `Accept-Language` on content URLs. Show a dismissible
  banner suggesting the better locale and remember the choice in a cookie.
- If the root `/` must route users, make it a selector or a 302 redirect and set
  `x-default` to `/`. Every locale URL must stay reachable without the redirect firing.
- Google detects language from visible content, not from `hreflang` or `<html lang>`.
  Translate the whole page: title, meta description, navigation, footer, alt text,
  structured data. Half-translated templates send mixed signals.
- Still set `<html lang="de">` correctly; it matters for accessibility, and Bing leans
  on `lang` and the `content-language` meta more than on hreflang.
- Link between locales with plain `<a href>` links (a language switcher) so crawlers
  discover every version.

## Verification

Run the bundled checker (standard library only; paths relative to this skill folder):

```bash
# Built or exported sitemaps (works offline)
python3 scripts/hreflang_check.py dist/sitemap-0.xml dist/sitemap-1.xml

# Rendered HTML files; the page URL comes from rel=canonical or file@URL
python3 scripts/hreflang_check.py out/de/index.html "out/index.html@https://example.com/"

# Crawler export or the route map as CSV with columns page,hreflang,href
python3 scripts/hreflang_check.py --csv hreflang-export.csv

# Live staging or production; needs network, so ask for approval in a sandbox
python3 scripts/hreflang_check.py https://staging.example.com/de/ --follow --max-fetch 500
```

It reports invalid codes, relative URLs, missing self-references, missing or mismatched
return links (with near misses such as a trailing slash), one code pointing to two URLs,
hreflang on non-canonical pages, alternates that redirect or fail (live mode), links
placed after an element that implicitly closes `<head>`, clusters whose members disagree,
and clusters without x-default. Exit code 1 means errors; add `--strict` to fail on
warnings, `--json` for machine output. Fix and rerun until it exits 0.

Spot checks:

```bash
curl -s https://example.com/de/preise | grep -io '<link[^>]*hreflang[^>]*>'
curl -sI https://example.com/guide.pdf | grep -i '^link:'
```

After launch, in Search Console:

- URL Inspection on one page per locale: Google-selected canonical equals the
  user-declared one, and the page is indexed.
- Page indexing report: watch "Duplicate, Google chose different canonical than user"
  for regional variants.
- Performance report filtered by page prefix and country: each market should show its
  own locale's URLs. A German-language URL ranking in Austria for a `de-AT` market you
  built means the pair is broken or the pages are too similar.

## Search Console symptoms

The International Targeting report that listed "no return tags" and "unknown language
code" was retired in 2022. Find those errors with the checker or a crawler with hreflang
reporting, and read these symptoms instead:

| Symptom | Likely cause | Check |
|---|---|---|
| Wrong country version ranks | Missing return link, wrong region code, near-duplicate content | Checker on that cluster; compare page content |
| Locale URL "Duplicate, Google chose different canonical" | Cross-locale canonical, or same-language variants too similar | Canonical tags; differentiate content |
| Locale URLs "Discovered, currently not indexed" | No crawl path: geo-redirect, no switcher links, missing from sitemap | Fetch as US visitor without cookies |
| Annotations seem ignored | Tags after `<head>` closed early, relative URLs, JS-only injection | View raw HTML; checker HTML mode |
| Rankings dropped after i18n launch | URLs changed without redirects | Treat as a migration; use seo-migrations |

## Gotchas

- An `<img>`, `<iframe>`, `<div>` or stray text inside `<head>` (often from a tag
  manager or consent snippet) ends the head in the parser; every hreflang link after it
  is ignored. Put hreflang directly after the canonical, early in `<head>`.
- Return links must use the exact URL form of the target's own self-reference.
- Updating one locale's template but not the others creates partial clusters. Generate
  every member from the same map.
- Adding a locale means adding it to every existing member, not just the new pages.
- Hreflang to a staging host, to `http://`, or to URLs with tracking parameters.
- CDN or middleware adding a locale prefix redirect (`/pricing` to `/en/pricing`) after
  the tags were written against unprefixed URLs.
- Don't combine hreflang with `media` attributes in the same `<link>`.

## Output contract

When reporting an audit or implementation, use:

```markdown
## International SEO: <site>
Structure: <subfolders | ccTLDs | subdomains>   Method: <HTML | sitemap | Link header>
Locales: <code -> market, x-default target>

### Findings (checker: N errors, N warnings)
| Severity | Page / cluster | Issue | Fix |

### Changes made
- <file>: <what changed>

### Verification
- hreflang_check.py result, URL Inspection results per locale, open items
```

Changes to production redirects, CDN rules or live sitemaps go out only after the user
confirms the deploy.
