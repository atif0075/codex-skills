---
name: pricing-strategy
description: Works through SaaS and digital product pricing decisions - choosing a value metric, pricing model (flat, per seat, usage-based, tiered, hybrid), good-better-best packaging, and price points - backed by willingness-to-pay research (Van Westendorp price sensitivity survey with a bundled analysis script, Gabor-Granger, conjoint), competitor and cost floors, and a safe rollout plan for price changes with grandfathering. Use when asked to price a new product, restructure plans or tiers, design a pricing survey, analyze willingness-to-pay data, or plan a price increase.
license: MIT
---

# Pricing strategy

A pricing decision is done well when the price scales with the value customers receive
(the value metric), each tier exists for a named segment, price points rest on
willingness-to-pay evidence rather than competitor copying, and existing customers are
handled explicitly before anything changes. Pricing affects revenue, contracts and
consumer-law obligations: final decisions belong to the business owner, and price-change
notices should be reviewed by legal or finance.

## Order of decisions

Decide in this order; later choices depend on earlier ones.

```
1. Segments: who buys, and how their value differs
2. Value metric: the unit price scales with
3. Model: how the metric turns into a bill
4. Packaging: which features and limits go in which tier
5. Price points: the numbers
6. Rollout: new vs existing customers, discounts, communication
```

## Value metric

A good value metric grows as the customer gets more value, is easy for the buyer to
predict, and is easy to measure and bill.

| Candidate | Fits when | Risk |
|---|---|---|
| Seats / users | Value grows with people collaborating | Discourages adding users; seat sharing |
| Active users | Adoption varies a lot by customer | Bills are harder to predict |
| Usage (API calls, GB, minutes, messages) | Cost and value scale with volume | Bill shock; needs spend caps and alerts |
| Outcomes (transactions processed, revenue share) | Value is directly measurable | Hard to forecast; disputes |
| Entities (projects, contacts, locations) | Value tied to scale of what is managed | Customers game by consolidating |
| Flat fee | Single segment, simple product | Leaves money on the table with large customers |

Test each candidate: "If a customer gets twice the value, does this number roughly
double?" and "Could the buyer predict next month's bill?"

## Model and packaging

- **Good-better-best** (three tiers) is the default for self-serve SaaS. Design each tier
  for a named segment, put the features that segment cannot do without in its tier, and
  gate on things large customers need (SSO, audit logs, admin controls, higher limits),
  not on core value everyone needs.
- **Hybrid** (platform fee plus usage) when there is a fixed cost to serve plus variable
  consumption.
- **Free tier vs free trial:** free tier when network effects or bottom-up adoption drive
  growth and marginal cost is low; time-limited trial when value appears within days and
  serving free users is expensive.
- Keep the number of plans small enough to compare at a glance; add an "Enterprise -
  contact us" tier rather than a fourth self-serve tier.

Pricing page layout and copy belong to `$pricing-page`; Stripe implementation details to
`$stripe-billing`.

## Willingness-to-pay research

| Method | Use when | Sample | Output |
|---|---|---|---|
| Qualitative pricing interviews | Early, defining value and metric | 10-20 | Value drivers, budget owners, anchors |
| Van Westendorp PSM | Need an acceptable range for a defined offer | 100+ per segment (30 minimum) | Range and indicative points |
| Gabor-Granger | Choosing among specific price points | 100+ per segment | Demand curve, revenue-maximizing point |
| Conjoint (choice-based) | Trading off features vs price across packages | 200+; specialist tooling | Part-worths, feature value |
| Live price test | Self-serve traffic is large enough | Depends on conversion rate | Real conversion and revenue per visitor |

Stated willingness to pay overestimates real behaviour; treat survey output as a range
to test, not a final answer.

### Van Westendorp survey

Show the offer description first (what it includes, billing period, currency), then ask
in this order:

1. At what price would this be so cheap that you would question its quality? (too cheap)
2. At what price would it be a bargain, a great buy for the money? (cheap)
3. At what price would it start to feel expensive, but you would still consider it? (expensive)
4. At what price would it be too expensive to consider? (too expensive)

Analyze with the bundled script (drops respondents whose answers are out of order, needs
at least 30 valid rows):

```bash
python3 scripts/van_westendorp.py responses.csv
python3 scripts/van_westendorp.py responses.csv --segment-col company_size --segment 50-200
```

CSV columns: `too_cheap,cheap,expensive,too_expensive` plus optional segment columns. It
prints the point of marginal cheapness (PMC), optimal price point (OPP), indifference
price point (IPP), point of marginal expensiveness (PME) and the acceptable range PMC to
PME. Run it per segment; pooled results hide segments with very different budgets.
Curve-crossing conventions differ slightly between tools; report which one you used.

Survey sampling and question bias: `$survey-design`.

## Floors and anchors

- **Cost floor:** gross margin target (often 70-80%+ for SaaS) on cost to serve,
  including infrastructure, third-party API costs and support. Usage-heavy AI features
  need per-unit cost modelling before any flat price.
- **Alternatives:** what the customer pays today (competitor, spreadsheet plus staff
  time, agency). Competitor prices are anchors, not answers.
- **Value ceiling:** quantified value for the customer (hours saved x loaded cost,
  revenue gained). Price usually captures 10-30% of quantified value.

## Price changes for existing customers

Changing what existing customers pay is a high-trust, often contractual action.

```
- [ ] Inventory affected customers by plan, contract terms and renewal dates
- [ ] Choose: grandfather indefinitely, grandfather for N months, or migrate at renewal
- [ ] Model revenue and churn impact for each option (show assumptions)
- [ ] Check contract terms and notice obligations with legal/finance
- [ ] Draft customer communication: what changes, when, why, what they keep
- [ ] Get explicit approval before any email is sent or billing is changed
- [ ] Monitor churn, downgrades and support tickets for 60-90 days
```

Never change prices in a billing system or send pricing emails from Codex without the
user's explicit confirmation of the exact change and audience.

## Output template

```markdown
## Pricing recommendation: <product>
Segments: <list with value differences>
Value metric: <unit> - why: <scales with value, predictable, measurable>
Model: <e.g. good-better-best, per active seat, annual discount 15-20%>
| Tier | Target segment | Price | Key limits | Gated features |
Evidence: PSM range <x-y> (n=..., segment ...), interviews (n=...), cost floor <z>
Risks: <cannibalization, bill shock, migration churn>
Tests to run: <live test or follow-up research>
Decision owner: <name>; legal/finance review needed for <items>
```

## Gotchas

- Copying the market leader's price inherits their cost structure and segment, not yours.
- Too many discount levers (coupons, custom deals) destroy price integrity; set a
  discount policy with approval thresholds.
- Usage pricing without caps, alerts and a predictable minimum produces bill shock and
  churn.
- Annual-only plans raise cash but block small buyers; offer monthly at a premium.
- Survey respondents who are current customers anchor on what they already pay; segment
  them from prospects.
- This skill supports business pricing decisions; it is not financial or legal advice.

## Verification

Check that each tier names its target segment, the value metric passes the "twice the
value" and "predictable bill" tests, price points sit inside the measured acceptable
range and above the cost floor, the script output matches the reported numbers, and any
change to existing customers has a written plan and an approval step.
