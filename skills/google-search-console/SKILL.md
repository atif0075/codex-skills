---
name: google-search-console
description: Analyzes Google Search Console data — Performance report exports, Search Analytics API and BigQuery bulk export, Page indexing and Crawl stats reports, URL Inspection — to explain traffic drops, find striking-distance queries and CTR gaps, spot cannibalization, and triage indexing statuses. Use when someone shares a GSC export or asks why clicks fell, which queries to target next, what "Crawled - currently not indexed" means for their site, or how to pull GSC data with the API.
license: MIT
---

# Google Search Console analysis

A good analysis answers a specific question (why did clicks drop, where is the next
traffic coming from, why is this not indexed) with numbers compared like for like, and
separates what Search Console can prove from what it can only suggest.

## Know the data before reading it

- **Clicks, impressions, CTR, position** are Google Search only. AI Overviews and AI Mode
  appearances are counted inside the "Web" search type with no separate filter.
- **Average position** is impression-weighted and moves when the mix of queries changes.
  A drop in average position with rising impressions often means you started ranking
  for more (lower) queries, not that you lost ground.
- **Anonymized queries** are omitted from query-level rows, so query rows never sum to
  the chart total; page-level totals are more complete.
- **Property type** matters: a Domain property covers all protocols and subdomains; a
  URL-prefix property only that prefix.
- Data lags about 2–3 days; the UI keeps 16 months. The UI export caps at 1,000 rows;
  use the API (up to 25,000 rows per request, paged with `startRow`) or the BigQuery
  bulk export for more.
- Search Console may offer a branded-query filter in Performance; when it does not,
  split brand terms with a regex.

## Workflow

```
- [ ] 1. Pin the question, property, date ranges and search type
- [ ] 2. Get the data (export, API or BigQuery)
- [ ] 3. Run gsc_analyze.py for the standard cuts
- [ ] 4. Answer the specific question with drill-downs
- [ ] 5. Cross-check indexing and technical causes
- [ ] 6. Report findings with confidence levels and actions
```

### 1. Frame the comparison

- Compare equal-length periods with the same weekdays (28 days vs previous 28 days, or
  year over year for seasonal businesses).
- Annotate known events: deploys, migrations, Google core or spam updates (from the
  Google Search Status Dashboard), seasonality, tracking or property changes.

### 2. Get the data

- UI: Performance → set dates/compare → Export (CSV/Sheets). The zip contains
  `Queries.csv`, `Pages.csv`, `Countries.csv`, `Devices.csv`, `Dates.csv` and more.
- API (needs network and OAuth or a service account added as a user on the property):

```python
# pip install google-api-python-client google-auth  (needs network; may need approval)
from google.oauth2 import service_account
from googleapiclient.discovery import build

creds = service_account.Credentials.from_service_account_file(
    "sa.json", scopes=["https://www.googleapis.com/auth/webmasters.readonly"])
gsc = build("searchconsole", "v1", credentials=creds)

def rows(site, start, end, dims, start_row=0):
    body = {"startDate": start, "endDate": end, "dimensions": dims,
            "type": "web", "rowLimit": 25000, "startRow": start_row}
    return gsc.searchanalytics().query(siteUrl=site, body=body).execute().get("rows", [])

data = rows("sc-domain:example.com", "2026-09-01", "2026-09-28", ["query", "page"])
```

  Use `sc-domain:example.com` for Domain properties and the full URL with trailing slash
  for URL-prefix properties. Never commit the credentials file.
- BigQuery bulk export: tables `searchdata_site_impression` and
  `searchdata_url_impression`; position is stored as zero-based `sum_position`
  (average position = `sum_position / impressions + 1`).

### 3. Standard cuts with the script

```bash
python3 scripts/gsc_analyze.py Queries.csv --brand 'acme|acmeapp' --min-impr 100
python3 scripts/gsc_analyze.py Queries.csv --compare Queries_prev.csv --brand 'acme'
python3 scripts/gsc_analyze.py Pages.csv --compare Pages_prev.csv
python3 scripts/gsc_analyze.py query_page.csv     # API export with query+page columns
```

Output (Markdown) covers: branded share, striking-distance rows (position 8–20 by
impressions), rows with CTR under half of the site's own median CTR at that position
(ranked by estimated missed clicks), biggest losers and gainers between periods, and
queries whose impressions split across two or more pages. The CTR baseline comes from the
site's own data, not a generic industry curve. Non-English UI exports need headers
renamed to English first.

### 4. Answer the question

**Traffic drop.** Decompose before theorizing:

| Pattern | Likely cause | Next check |
|---|---|---|
| Impressions flat, CTR down, position flat | SERP feature change (AI Overview, ads, new rich results), title rewrite | Inspect the SERP; compare page title vs shown title |
| Impressions down, position down, broad | Core update or sitewide quality/technical issue | Update dates; Page indexing trend; crawl |
| Losses concentrated in one directory or template | Template regression: noindex, canonical, rendering, internal links | URL Inspection on samples; deploy history |
| Losses on a few head queries | Competitor or intent shift | Compare SERPs before/after |
| Drop on one date across everything, including branded | Tracking/property issue or outage | Server logs, uptime, property settings |
| Seasonal | Demand change | Year-over-year comparison, Google Trends |

**Next opportunities.** Striking-distance queries mapped to their ranking page; improve
that page (see `on-page-seo`) before creating new ones. CTR outliers: check whether
the shown title was rewritten or the SERP is feature-heavy before rewriting.

**Cannibalization.** Two URLs alternating for one query with split impressions; decide
which should own it and consolidate or differentiate.

### 5. Indexing and crawling

Page indexing report statuses and what to do:

| Status | Meaning | Action |
|---|---|---|
| Crawled - currently not indexed | Google fetched it and chose not to index | Improve uniqueness/quality and internal links; often expected for thin or duplicate URLs |
| Discovered - currently not indexed | Known but not crawled yet | Internal links, crawl budget, server speed; normal briefly for new pages |
| Duplicate, Google chose different canonical than user | Your canonical is overridden | Align redirects, links, sitemaps, hreflang with the intended canonical |
| Alternate page with proper canonical tag | Working as intended | None |
| Excluded by 'noindex' tag | Directive seen | Confirm it is intended |
| Blocked by robots.txt / Indexed, though blocked | Crawl blocked | Decide index intent; see `sitemaps-robots` |
| Soft 404 | Page looks empty or "not found" with 200 | Return 404/410 or add real content |
| Page with redirect / Not found (404) | Usually fine | Fix only if listed in sitemaps or internally linked |

- URL Inspection → Test live URL shows the rendered HTML, the detected canonical and
  indexability; use it on 3–5 samples per affected template.
- Settings → Crawl stats shows requests per day, response codes, host status and file
  types; spikes in 5xx or response time precede crawl slowdowns.
- After fixing, use Validate fix in the report; validation takes days to weeks.

Deep technical diagnosis belongs to `technical-seo-audit`.

## Gotchas

- Do not add up average positions across rows or compare position for a page whose
  query mix changed; compare per query.
- Filters on query apply to the rows, but chart totals with a query filter exclude
  anonymized queries; numbers shift when you add a filter.
- Country and device splits: a drop on mobile only often points at mobile rendering or
  interstitials.
- "Impressions" counts a result as shown even if it was below the fold or in a
  collapsed feature; big impression jumps from new SERP features can crash CTR without any
  real loss of clicks.
- Indexing report numbers are sampled by status and update slowly; do not panic over
  daily wobbles.

## Output template

```markdown
# Search Console review: example.com, 2026-09-01..28 vs 2026-08-04..31
**Question:** why did non-branded clicks fall 23%?
**Finding (high confidence):** 71% of the loss is /docs/* after the 2026-09-05 deploy;
positions fell from ~4 to ~11 on 140 docs queries; URL Inspection shows the canonical on
docs pages points to /docs/ (layout-level canonical).
**Finding (medium):** CTR on "pgbouncer setup" fell from 9% to 4% at the same position;
an AI Overview now appears.
**Opportunities:** 38 striking-distance queries (table), top 10 mapped to pages.
**Actions:** 1) fix docs canonical (owner, ETA) 2) Validate fix 3) refresh 5 pages.
**Recheck:** 2026-10-12 with the same comparison windows.
```
