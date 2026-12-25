# PRISMA 2020 reporting: working checklist and flow diagram

This is a paraphrased working aid, grouped by manuscript section. Always check the
final manuscript against the official PRISMA 2020 checklist and its explanation and
elaboration paper, and any journal-specific requirements. For abstracts, PRISMA 2020
also has a separate 12-item abstract checklist.

## Item map (27 items, some with sub-items)

### Title and abstract
- Title says the work is a systematic review (and meta-analysis, if one is done).
- Structured abstract following the PRISMA abstract checklist: objectives, eligibility,
  sources and dates, risk-of-bias method, synthesis method, number of studies and
  participants, main results with effect sizes and certainty, limitations, funding,
  registration.

### Introduction
- Rationale: what is already known and why this review is needed now.
- Objectives framed explicitly (PICO or equivalent).

### Methods
- Eligibility criteria and how studies were grouped for synthesis.
- Every information source with the last date searched.
- Full search strategies for all databases, registers and websites, including limits.
- Selection process: number of reviewers, independence, automation tools used.
- Data collection process: reviewers, independence, contacting authors, tools.
- Data items: all outcomes sought (and which results were eligible per outcome), plus
  other variables (participants, interventions, funding) and assumptions for missing data.
- Risk-of-bias tool(s), reviewers and process.
- Effect measures per outcome (risk ratio, mean difference, SMD, ...).
- Synthesis methods: eligibility for each synthesis, data preparation, tabulation and
  visual display, model and software, heterogeneity exploration, sensitivity analyses.
- Reporting bias assessment method.
- Certainty assessment method (for example GRADE).

### Results
- Study selection: numbers at each stage (flow diagram) and studies that looked
  eligible but were excluded, with reasons.
- Characteristics of each included study, with citation.
- Risk-of-bias results per study.
- Results of individual studies: summary data per group and effect estimates with
  precision, ideally in tables or forest plots.
- Results of syntheses: study characteristics and risk of bias contributing to each,
  pooled estimates with confidence intervals and heterogeneity, results of
  heterogeneity investigations and sensitivity analyses.
- Reporting bias assessments.
- Certainty of evidence per outcome.

### Discussion
- Interpretation in the context of other evidence.
- Limitations of the included evidence.
- Limitations of the review process.
- Implications for practice, policy and future research.

### Other information
- Registration name and number, or a statement that it was not registered.
- Where the protocol can be accessed, or that none was prepared.
- Amendments to registration or protocol, with reasons.
- Sources of support and the role of funders.
- Competing interests of review authors.
- Availability of data, code, extraction forms and other materials.

## Flow diagram template (new review, databases plus other sources)

```text
IDENTIFICATION
  Records from databases (n = )           Records from other sources (n = )
    per database: MEDLINE n= , Embase n= ,   websites n= , registers n= ,
    CENTRAL n=                               citation searching n=
  Records removed before screening:
    duplicates (n = ), marked ineligible by automation (n = ), other reasons (n = )

SCREENING
  Records screened (n = )             -> Records excluded (n = )
  Reports sought for retrieval (n = ) -> Reports not retrieved (n = )
  Reports assessed for eligibility (n = )
                                      -> Reports excluded, by reason:
                                           wrong population (n = )
                                           wrong comparator (n = )
                                           wrong design (n = ) ...

INCLUDED
  Studies included in review (n = )
  Reports of included studies (n = )
  Studies in meta-analysis (n = )   (if applicable)
```

Arithmetic checks before submitting:

- identified - removed before screening = screened
- screened - excluded = sought for retrieval
- sought - not retrieved = assessed for eligibility
- assessed - excluded (sum of reasons) = reports of included studies
- Studies can be fewer than reports when several reports describe one study.

Updated reviews use the variant of the diagram that shows studies carried over from the
previous version alongside new records.
