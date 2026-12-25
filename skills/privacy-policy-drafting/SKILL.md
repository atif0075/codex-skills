---
name: privacy-policy-drafting
description: Drafts and updates website and app privacy policies from the product's real data flows - inventories personal data by scanning code, schemas, SDKs, cookies and vendors, maps purposes, legal bases, recipients and retention, then writes a plain-language policy covering GDPR, UK GDPR, CCPA/CPRA and other US state disclosure items. Not legal advice. Use when asked to write or update a privacy policy, check a policy against what the app actually collects, add a new analytics or AI vendor, or prepare a data inventory for counsel.
license: MIT
---

# Privacy policy drafting

A privacy policy is correct when every statement matches what the product actually
does: every category of personal data collected appears, every vendor that receives it
is covered, every purpose is real, and nothing the code does is missing. A beautiful
policy that contradicts the code is worse than none, because regulators enforce the
promises a company makes.

Every output must say: "Draft for legal review. Not legal advice. Have a privacy lawyer
review before publishing, especially for children's data, health, financial or biometric
data, or sales of personal data." Publishing the policy is outward-facing; confirm with
the user before replacing a live policy.

## Workflow

- [ ] Read the existing policy, terms, cookie banner config and `AGENTS.md` notes
- [ ] Build the data inventory from the code and vendors (below)
- [ ] Confirm the inventory with the user: what is collected outside the code (support
      inbox, sales calls, events, offline forms)?
- [ ] Determine which laws likely apply (table below) and confirm with the user
- [ ] Draft the policy section by section from the inventory
- [ ] Run the consistency check: every inventory row appears in the policy and vice versa
- [ ] Deliver the draft, the inventory and open questions for counsel

## Build the data inventory from the code

Search for collection points and recipients:

```bash
# Third-party SDKs and services in dependencies
rg -n --glob 'package.json' --glob 'requirements*.txt' --glob 'pyproject.toml' --glob 'Gemfile' \
  -i 'analytics|segment|posthog|mixpanel|amplitude|sentry|datadog|intercom|hubspot|stripe|twilio|sendgrid|mailchimp|openai|anthropic|hotjar|clarity|gtag|facebook|tiktok|linkedin'
# Scripts and pixels injected into pages
rg -n -i '<script[^>]+src=|gtag\(|fbq\(|dataLayer' --glob '*.{html,tsx,jsx,vue,svelte,astro,erb,php}'
# Personal-data fields in schemas and models
rg -n -i '\b(email|phone|address|birth|dob|ssn|ip_address|ip|location|lat|lng|gender|passport|card)\b' \
  --glob '*.{sql,prisma,rb,py,ts}' | rg -i 'column|field|model|create table|schema'
# Cookies and local storage
rg -n -i 'document\.cookie|set-cookie|localStorage|sessionStorage|cookies\.set'
# Secrets naming vendors (names only; never print values)
rg -n -o '^[A-Z0-9_]*(KEY|TOKEN|SECRET|DSN)[A-Z0-9_]*' .env.example
```

Also check server logs (IP addresses, user agents), backups, support tooling, email
providers, payment processors, and any AI or LLM API that receives user content.

Record each flow as one row:

```markdown
| Data category | Examples | Source | Purpose | Legal basis (EU/UK) | Recipients / vendors | Location / transfer | Retention | Sold or shared for ads? |
|---|---|---|---|---|---|---|---|---|
| Account data | name, email, password hash | user signup | provide account | contract | AWS (hosting) | US; SCCs | life of account + 30 days | no |
| Usage analytics | page views, device, IP | SDK | product improvement | consent | PostHog | EU | 12 months | no |
| Ad conversion data | hashed email, click id | Meta pixel | ad measurement | consent | Meta | US | per vendor | yes (sharing under CCPA) |
```

If the user cannot answer retention, write "[RETENTION - TO CONFIRM]"; never invent a
period.

## Which rules likely apply

Applicability depends on facts counsel must confirm. Use this to decide which
disclosure sets to include:

| Situation | Likely in scope |
|---|---|
| Users or customers in the EU/EEA, or monitoring their behaviour | GDPR |
| Users in the UK | UK GDPR and the Data Protection Act 2018 |
| California consumers and the business meets a CCPA threshold (revenue above roughly $25M adjusted for inflation, 100,000+ consumers or households, or half of revenue from selling/sharing data) | CCPA as amended by CPRA |
| Any commercial site collecting personal information from California residents | CalOPPA (posting a policy, Do Not Track disclosure) |
| Consumers in other US states with general consumer privacy laws (Virginia, Colorado, Connecticut, Texas, Oregon and many more) | Their thresholds vary; most require an appeal process |
| Service directed at children under 13, or actual knowledge of collecting from them | COPPA, which needs specialist review |
| EU/UK cookies or trackers that are not strictly necessary | Consent before setting (ePrivacy / PECR) |

For the required disclosure items per law, read
[references/disclosure-requirements.md](references/disclosure-requirements.md) when
drafting the corresponding sections.

## Policy structure

1. Who we are and how to contact us (legal entity name, address, privacy email, DPO or
   EU/UK representative if required)
2. Scope (which sites, apps and services; what it does not cover)
3. Personal data we collect, grouped by source: you provide, collected automatically,
   from third parties
4. How we use it, with the legal basis for each purpose (EU/UK)
5. Cookies and similar technologies (link to cookie policy or table)
6. How we share it: categories of recipients, named key vendors or a sub-processor list
   link, sale or sharing for targeted advertising
7. International transfers and safeguards
8. Retention, by category
9. Your rights and how to exercise them, verification, authorised agents, appeals
10. Security (describe measures at a high level; do not promise "complete security")
11. Children
12. Region-specific sections (for example "California residents") where needed
13. Changes to this policy, and effective / last updated date

## Writing rules

- Plain language, second person ("you", "we"), short sentences. Target a reading level
  a general audience can follow.
- Specific beats vague: "we use PostHog to measure which features are used" rather than
  "we may use third-party tools to improve our services".
- Do not write "we never sell your data" if any ad pixel or data-sharing for cross-context
  behavioural advertising exists; under CCPA that sharing must be disclosed and opt-out
  offered.
- Do not copy another company's policy. It describes their data flows, not these.
- Keep the policy consistent with the cookie banner, the consent records and the DPA
  offered to business customers.

## Consistency check

- [ ] Every inventory row maps to a section of the policy
- [ ] Every vendor in the code appears in the sharing section or sub-processor list
- [ ] Every purpose in the policy is actually performed
- [ ] Consent-based processing (analytics, ads) is actually gated by the consent banner;
      check that scripts do not load before consent where consent is required
- [ ] Rights requests have a working channel (email or form) and someone who handles it
- [ ] Effective date updated; previous version archived

Report any mismatch between code and policy as a finding for engineering, not just a
wording change. Engineering fixes for gaps (consent gating, retention jobs, DSAR tooling)
belong to the gdpr-privacy-engineering skill.

## Gotchas

- Session replay and heatmap tools capture form contents and screen text unless masked.
  Check masking configuration before describing them.
- Sending user content to an LLM provider is a disclosure to a processor and often an
  international transfer. Cover it, and check the vendor's data-retention and training
  terms.
- IP addresses and device identifiers are personal data under GDPR.
- "Last updated" dates that never change signal neglect; CCPA requires review at least
  every 12 months.
- Mobile apps also need App Store privacy labels and Google Play Data safety forms; they
  must match the policy.

## Output

```markdown
> Draft for legal review. Not legal advice.

1. Data inventory table (as above)
2. Draft policy (markdown, ready for counsel)
3. Code vs policy mismatches found: <list, each with file path>
4. Open questions for counsel: <applicability, legal bases, transfers, children, sale/share>
5. Placeholders still to fill: <list>
```
