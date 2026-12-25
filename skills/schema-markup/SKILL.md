---
name: schema-markup
description: Adds and fixes schema.org JSON-LD structured data — Product and Offer, Article, BreadcrumbList, Organization, LocalBusiness, Event, JobPosting, VideoObject, Review — generated from the same data that renders the page, linted locally and confirmed in the Rich Results Test. Use when asked to add structured data, rich snippets or JSON-LD, when Search Console shows structured data errors or warnings, or when a template change may have broken existing markup.
license: MIT
---

# Schema markup (JSON-LD)

Done well: every property in the markup is visible on the page, comes from the same
variable that renders it, uses a type Google currently supports for a rich result (or a
clear entity reason), and validates with zero errors in the Rich Results Test.

## Hard rules

- Markup must describe content the user can see on that page. Prices, ratings, dates,
  FAQs or authors that are not visible violate Google's structured data policies and can
  earn a manual action that removes rich results sitewide.
- Never invent reviews or aggregate ratings, and never mark up reviews of your own
  business on its own pages (self-serving LocalBusiness/Organization reviews are not
  eligible for review stars).
- Structured data earns eligibility, not a guarantee, and is not a ranking factor by
  itself. Set that expectation with the user.
- Prefer JSON-LD in a `<script type="application/ld+json">` in the server-rendered HTML.
  JS-injected markup works for Google but is fragile and invisible to some other consumers.

## Choose the type

Rich result types change. Check Google's Search Gallery before promising a visual result.
As of 2026:

| Page | Type | Rich result? |
|---|---|---|
| Product detail | `Product` + `Offer` (+ `AggregateRating`/`Review` if real and visible) | Yes: product snippets, merchant listings |
| Blog post / news | `Article`, `BlogPosting`, `NewsArticle` | Enhanced article info; helps author/date understanding |
| Any page with breadcrumb UI | `BreadcrumbList` | Yes |
| Homepage / about | `Organization` (logo, sameAs, contact) | Knowledge panel signals, logo |
| Physical business location | `LocalBusiness` subtype (`Dentist`, `Restaurant`...) | Supports local understanding; see `local-seo` |
| Event detail | `Event` | Yes |
| Job detail | `JobPosting` | Yes (Google for Jobs) |
| Video watch page | `VideoObject` | Yes (video features, key moments) |
| Software / app | `SoftwareApplication` | Yes, with rating or review |
| Recipe | `Recipe` | Yes |
| Forum thread / profile | `DiscussionForumPosting`, `ProfilePage` | Yes |
| FAQ section | `FAQPage` | No longer shown (retired 2026); optional for meaning |
| How-to steps | `HowTo` | No (removed 2023) |

If a type has no rich result and adds nothing about the main entity, skip it. Do not
stack every vaguely relevant type on every page.

## Workflow

```
- [ ] 1. Read AGENTS.md; find templates, existing markup and SEO components
- [ ] 2. Map each template to a type and list the visible fields that back each property
- [ ] 3. Build markup from the page's own data with one helper per type
- [ ] 4. Connect entities with @id in a single @graph
- [ ] 5. Lint locally with scripts/check_jsonld.py
- [ ] 6. Confirm in the Rich Results Test and Search Console
```

### 1. Inspect

```bash
grep -rn "application/ld+json" --exclude-dir=node_modules --exclude-dir=.next . | head -50
grep -rnE "schema-dts|next-seo|jsonLd|structuredData" --exclude-dir=node_modules . | head
```

Find duplicates: SEO plugins (Yoast, Rank Math), theme code and app code often each emit
an `Organization` or `Product`. Two conflicting `Product` nodes for one page confuse parsers.

### 2. Map properties to visible fields

Write the mapping before code. Example for a product template:

| Property | Source | Visible where |
|---|---|---|
| `name` | `product.title` | H1 |
| `image` | `product.images[].url` (absolute) | gallery |
| `offers.price` | `variant.price` (number) | price block |
| `offers.priceCurrency` | store currency (ISO 4217) | price block |
| `offers.availability` | stock status → `https://schema.org/InStock` / `OutOfStock` | stock badge |
| `aggregateRating` | review service totals | stars under title |

If a field is not shown, either show it or drop the property.

### 3. Generate from data

TypeScript with `schema-dts` (types only, no runtime) keeps property names honest:

```tsx
import type { Product, WithContext } from "schema-dts";

export function productJsonLd(p: ProductView, siteUrl: string): WithContext<Product> {
  return {
    "@context": "https://schema.org",
    "@type": "Product",
    "@id": `${siteUrl}/p/${p.slug}#product`,
    name: p.title,
    description: p.summary,
    image: p.images.map((i) => new URL(i.src, siteUrl).toString()),
    sku: p.sku,
    brand: { "@type": "Brand", name: p.brand },
    offers: {
      "@type": "Offer",
      url: `${siteUrl}/p/${p.slug}`,
      price: p.price.toFixed(2),          // "19.99": digits and dot only, no symbol
      priceCurrency: p.currency,          // "USD"
      availability: p.inStock ? "https://schema.org/InStock" : "https://schema.org/OutOfStock",
    },
    ...(p.reviewCount > 0 && {
      aggregateRating: { "@type": "AggregateRating", ratingValue: p.rating, reviewCount: p.reviewCount },
    }),
  };
}

// Render: escape "<" so a product title cannot close the script tag.
export function JsonLd({ data }: { data: object }) {
  return (
    <script
      type="application/ld+json"
      dangerouslySetInnerHTML={{ __html: JSON.stringify(data).replace(/</g, "\\u003c") }}
    />
  );
}
```

Install `schema-dts` as a dev dependency only if the project uses TypeScript (needs
network/approval in a sandbox); otherwise plain objects are fine.

### 4. Connect entities with @id

One `@graph` per page, stable `@id`s (URL + fragment), and references instead of copies:

```json
{
  "@context": "https://schema.org",
  "@graph": [
    { "@type": "Organization", "@id": "https://www.example.com/#org", "name": "Example Co",
      "url": "https://www.example.com/", "logo": "https://www.example.com/logo.png",
      "sameAs": ["https://www.linkedin.com/company/example", "https://github.com/example"] },
    { "@type": "WebSite", "@id": "https://www.example.com/#website", "url": "https://www.example.com/",
      "name": "Example", "publisher": { "@id": "https://www.example.com/#org" } },
    { "@type": "BlogPosting", "@id": "https://www.example.com/blog/x#article",
      "headline": "How we cut build times by 60%", "datePublished": "2026-10-02T09:00:00+00:00",
      "dateModified": "2026-10-20T14:30:00+00:00", "image": ["https://www.example.com/og/x.png"],
      "author": { "@type": "Person", "name": "Dana Ruiz", "url": "https://www.example.com/team/dana" },
      "publisher": { "@id": "https://www.example.com/#org" } },
    { "@type": "BreadcrumbList", "itemListElement": [
      { "@type": "ListItem", "position": 1, "name": "Blog", "item": "https://www.example.com/blog" },
      { "@type": "ListItem", "position": 2, "name": "How we cut build times by 60%" } ] }
  ]
}
```

The Sitelinks search box (`WebSite` + `SearchAction`) was retired in 2024; plain
`WebSite` with `name` still helps site-name display.

### 5. Lint locally

```bash
python3 scripts/check_jsonld.py dist/products/blue-widget/index.html
python3 scripts/check_jsonld.py $(find out -name '*.html' | head -200) --summary
python3 scripts/check_jsonld.py https://staging.example.com/p/blue-widget   # needs network
```

It reports invalid JSON, missing required properties for common Google types, non-ISO
dates, prices with symbols, relative URLs, retired types, and `name`/`headline`/`price`
values that do not appear in the visible text. Exit code 1 means errors. Treat
"not found in visible text" warnings as policy risks to inspect, not noise.

### 6. Confirm with Google

- Rich Results Test (search.google.com/test/rich-results) on a deployed URL or pasted
  code: zero errors for the target type. Warnings are optional properties; fill those
  you can back with visible data.
- Schema Markup Validator (validator.schema.org) for schema.org-level syntax on types
  Google does not test.
- After deploy, Search Console → Enhancements shows per-type valid/invalid counts; use
  Validate fix after correcting a template.

## Gotchas

- `price` must be a number or numeric string (`"1299.00"`), never `"$1,299"`. Use
  `priceSpecification` for ranges or unit prices. Merchant listings also want
  `shippingDetails` and `hasMerchantReturnPolicy`, which can be set once at Organization
  level in Search Console or markup.
- Dates need a timezone offset when they include a time; a bare local time is ambiguous.
- `ratingValue` without `reviewCount`/`ratingCount` is an error; zero-review products
  must omit `aggregateRating` entirely.
- `BreadcrumbList` positions start at 1 and must match the visible breadcrumb trail.
- `JSON.stringify` output inside a script tag must escape `<`; a product named
  `</script>` otherwise breaks the page and opens an XSS hole.
- Client-only frameworks that inject JSON-LD after hydration: verify with URL
  Inspection's rendered HTML that the markup is present for Googlebot.
- `Event` past `endDate` or cancelled events must update `eventStatus`; stale events
  produce errors and misleading results.

## Output

```markdown
**Templates covered:** product (Product+Offer+AggregateRating+BreadcrumbList), article
(BlogPosting+BreadcrumbList), sitewide (Organization+WebSite in layout).
**Source of truth:** lib/seo/jsonld.ts helpers, fed by the same props as the page.
**Removed:** duplicate Organization from theme header.
**Checks:** check_jsonld.py on 40 built pages: 0 errors; Rich Results Test on 3 staging
URLs: Product snippets and Breadcrumbs valid.
**Not marked up:** FAQ block (no rich result since 2026, kept as plain HTML).
```
