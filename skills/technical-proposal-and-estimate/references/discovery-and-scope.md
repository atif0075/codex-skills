# Discovery questions and scope patterns

Read in Phase 1 to build the question list and in Phase 2 when writing scope. Pick only
questions whose answer changes the estimate, architecture or risk. Tag each with what it
changes, so the client sees why you ask.

## Goals and success

- What business outcome makes this project a success six months after launch? (sets
  acceptance criteria)
- What happens if it is not delivered by the date mentioned? Is the date fixed by an
  external event? (sets schedule risk and whether scope or date flexes)
- Who signs off on acceptance, and how? (acceptance process, calendar time)

## Users and scale

- Who are the user groups, and roughly how many of each? (auth roles, load targets)
- Expected peak concurrent users or requests per second, now and in 12 months? (architecture
  option, load testing scope)
- Which devices and browsers must be supported? Any accessibility requirement (WCAG level)?
  (QA matrix, accessibility tasks)
- Which languages and locales? (i18n tasks)

## Data

- What data exists today, where, in what format, how much? (migration tasks)
- Is any of it personal, health, payment or otherwise regulated data? Which regions?
  (compliance tasks, hosting constraints)
- Data retention and deletion requirements? (feature tasks)
- Who owns data quality fixes found during migration? (risk ownership)

## Integrations

For each external system:

- Is there API documentation, and when was it last updated? (uncertainty on integration tasks)
- Is there a sandbox or test environment we can use from week one? (schedule risk)
- Rate limits, authentication method, who issues credentials and how long does that take?
  (calendar gaps)
- Who at the client or vendor answers questions about it? (risk owner)

## Non-functional requirements

- Availability target and support hours? (architecture, on-call, hypercare)
- Performance targets (page load, API latency at what load)? (hardening tasks)
- Security requirements: SSO, pen test, security questionnaire, audit logging? (security
  tasks, calendar time for pen test scheduling)
- Backup and recovery expectations (RPO/RTO)? (infra tasks)

## Environments and delivery

- Who hosts production and pays cloud costs? Existing cloud account and conventions? (setup
  tasks, assumptions)
- Existing CI/CD, coding standards, repos we must use? (setup tasks)
- Change approval or release process on the client side? (calendar time per release)

## Constraints

- Mandated technologies or vendors? Forbidden ones? (architecture options)
- Budget range, if the client is willing to share? (which options to present; never changes
  task estimates)
- Team: does the client provide any people (designers, QA, product owner)? Availability?
  (assumptions, capacity)

## Handover

- Who maintains the system after launch? Their skills? (documentation, training tasks,
  architecture option fit)
- Warranty or support period expected? (commercial; flag for the user)

## Scope writing patterns

Each scope item: actor + capability + constraint + acceptance.

> **S4.** Finance users can export monthly invoices as CSV and PDF for any closed month.
> Exports for up to 10,000 invoices complete within 60 seconds. *Accepted by:* demo on
> staging with the client's anonymised March dataset.

## Non-goal patterns

- Platforms: "Native iOS and Android apps are not included."
- Data: "Migration covers records created since 2022-01-01; older records stay in the legacy
  system read-only."
- Integrations: "Only the order system integration is included; the CRM integration is a
  candidate for phase two."
- Operations: "Production on-call after the two-week hypercare period is not included."
- Content: "Client provides all copy, images and translations."
- Compliance: "Formal certification (SOC 2, ISO 27001, PCI DSS) is out of scope; we will
  follow the client's security requirements listed in section X."

## Known / assumed / unknown table

| Topic | Known (source) | Assumed (to confirm) | Unknown (question or risk) |
|---|---|---|---|
| Order API | REST, OAuth2 (client email 2026-10-02) | Docs accurate | Rate limits? -> Q7, R1 |
