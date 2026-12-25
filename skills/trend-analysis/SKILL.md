---
name: trend-analysis
description: Spots and validates trends in technology, product and market data - npm and PyPI downloads, Google Trends, Wikipedia pageviews, GitHub activity, job postings, survey waves and internal metrics - by normalising for base effects and seasonality, testing with Mann-Kendall and Sen's slope, triangulating independent signals and separating hype from adoption. Use when asked whether something is trending, growing or declining, to back a "rise of X" claim with data, or to check if a metric's recent movement is real.
license: MIT
---

# Trend analysis

A trend is real when it persists beyond seasonality and noise, shows in more than one
independent signal, and survives the obvious alternative explanations (a bot, a
definition change, a single viral event). Report the size and the uncertainty, not just
the direction.

## Workflow

```
- [ ] 1. State the claim and the population it is about
- [ ] 2. Pick 2-4 independent signals (adoption, interest, supply, outcomes)
- [ ] 3. Pull data with a long enough baseline; store raw files
- [ ] 4. Clean: definition changes, bots, gaps, outliers
- [ ] 5. Normalise: per capita / share, seasonality, base effects
- [ ] 6. Test the trend; size it
- [ ] 7. Triangulate and check alternative explanations
- [ ] 8. Write the finding with confidence and caveats
```

### 1-2. Claim and signals

"Rust is growing" is not testable. "Rust's share of new backend projects at
companies like ours grew over the last 24 months" is. Then choose signals that measure
different things, so they fail differently:

| Signal type | Examples | Measures | Weakness |
|---|---|---|---|
| Usage | npm/PyPI/crates.io downloads, Docker pulls, API calls | Installs, often CI-driven | Bots, mirrors, CI caches inflate; one big user dominates |
| Interest | Google Trends, Wikipedia pageviews, search volume | Attention | Hype and news spikes; relative indexes |
| Builder activity | New repos, commits, contributors, Stack Overflow questions | Developer engagement | Stars are cheap; SO activity declining overall |
| Supply / demand | Job postings, courses, vendors entering | Market commitment | Lags reality; posting duplication |
| Stated | Annual developer surveys (Stack Overflow, JetBrains, State of JS) | Self-reported use | Sample shifts each year; wording changes |
| Outcomes | Revenue, paid seats, production incidents | Real commitment | Often private |

Hype shows in interest signals first; adoption shows in usage, supply and outcome
signals. A trend only in interest data is attention, not adoption.

### 3. Pulling data (needs network)

```bash
# npm daily downloads for a date range (max ~18 months per request)
curl -s "https://api.npmjs.org/downloads/range/2025-01-01:2026-06-30/vite" | jq -r '.downloads[] | [.day, .downloads] | @csv'
# PyPI recent totals (for history, use the public PyPI BigQuery dataset)
curl -s https://pypistats.org/api/packages/polars/overall | jq '.data[:5]'
# Wikipedia monthly pageviews, human traffic only
curl -s "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/Rust_(programming_language)/monthly/20220101/20260101" | jq -r '.items[] | [.timestamp, .views] | @csv'
# Hacker News mentions over time (Algolia API)
curl -s "https://hn.algolia.com/api/v1/search_by_date?query=htmx&tags=story&hitsPerPage=100"
```

Save raw responses with the retrieval date under a `data/raw/` folder so the analysis
can be rerun. Some APIs ask for a contact User-Agent; respect rate limits.

Google Trends values are relative (0-100, scaled to the peak within the chosen query,
time range and region) and sampled. Compare terms only within the same request, and
never stitch separately downloaded ranges without overlap-based rescaling.

### 4. Cleaning

- Definition changes: survey questions reworded, package renamed or split, analytics
  tracking changed. Mark the break; do not compare across it naively.
- Bot and CI traffic: a step jump in downloads on one day usually means a CI pipeline or
  mirror, not new users. Check whether a popular dependent started depending on it.
- Gaps and partial periods: drop the current incomplete week or month.
- Outliers: keep them in raw data, explain them, and test with and without.

### 5. Normalise

- Share, not counts: total npm downloads grow every year; compare against the category
  (e.g. vite vs the sum of bundlers) or the registry total.
- Seasonality: developer activity dips in late December and in summer; weekends are low.
  Compare year over year or use weekly/monthly aggregates and a seasonal test.
- Base effects: 300% growth from 1,000 is not comparable to 20% growth from 10M. Report
  absolute and relative change together.
- Log scale for multi-order-of-magnitude series; linear scale for share data.

### 6. Test and size

The bundled script runs Mann-Kendall (non-parametric, insensitive to outliers) with Sen's
slope, and a seasonal variant:

```bash
python3 scripts/trend_check.py data/vite-monthly.csv --period 12
python3 scripts/trend_check.py data/weekly-signups.csv --window 4
```

Input is a CSV with a header and `period,value` rows in time order. It prints the test
statistic, p-value, slope per step relative to the median level, and the last-window vs
previous-window change, then a verdict. Interpret:

- Significant and practically large: a trend, size it with Sen's slope.
- Significant but tiny relative slope: real drift, probably not important.
- Not significant: say "no clear trend"; recent movement may be noise or a cycle.

For changepoints (when did it start?), plot the series with a rolling median and look for
the break; corroborate with a dated event (release, pricing change, viral post). For
forecasting the trend forward, hand off to `$time-series-forecasting`.

### 7. Triangulate and challenge

Before reporting, check each alternative explanation:

- Did one large company or dependent cause it?
- Is it a news or launch spike that decays within weeks?
- Did measurement change (tracking, survey sample, API definition)?
- Is the whole category growing, so the share is flat?
- Survivorship: are you only looking at tools that are still around?

## Gotchas

- GitHub stars track attention and can be bought or bot-inflated; never use them alone.
- Download counts double with every new CI cache miss pattern; prefer unique-ish
  signals or share metrics.
- Survey "most loved" or "most admired" is not usage.
- Short windows (under ~2 seasonal cycles) cannot separate trend from seasonality.
- A chart starting at the trough exaggerates growth; show a baseline of at least 2 years
  when available.
- Correlation between two trending series is almost guaranteed; do not infer causation.

## Verification

- Raw data files and retrieval dates are saved; the script reruns to the same numbers.
- The trend holds in at least two independent signals, or the finding says it does not.
- Seasonality and base effects are addressed explicitly.
- Each alternative explanation is checked or listed as unresolved.

## Output template

```markdown
# Is <X> growing? (<date>)
**Finding:** <X>'s share of <category> downloads rose from 18% to 27% over 24 months
(Sen's slope +0.4 pts/month, seasonal MK p < 0.01). **Confidence:** moderate.

| Signal | Window | Change | Test | Supports? |
|---|---|---|---|---|
| npm share of bundler downloads | 24 mo | +9 pts | MK p<0.01 | yes |
| Wikipedia pageviews | 24 mo | +4% | not significant | no (interest flat) |
| Job postings mentioning X | 12 mo | +35% | - | yes |

**Alternative explanations checked:** <list>
**Caveats:** <CI inflation, single-source data, definition changes>
**Data:** data/raw/*.json retrieved <date>
```
