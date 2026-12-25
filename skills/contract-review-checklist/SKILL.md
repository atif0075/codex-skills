---
name: contract-review-checklist
description: Reviews commercial contracts against a structured checklist - MSAs, SaaS subscription agreements, SOWs, NDAs, DPAs, consulting and vendor agreements - extracting key terms, flagging one-sided or missing clauses (liability caps, indemnities, IP, termination, auto-renewal, data protection, payment), and producing an issues list with suggested asks for a lawyer to confirm. Not legal advice. Use when asked to review a contract, summarise an agreement's key terms, compare a redline to the original, or prepare questions for counsel.
license: MIT
---

# Contract review checklist

A good first-pass review tells the business owner, in plain language, what they are
agreeing to, which terms are unusual or one-sided for their position, and exactly what to
ask for, while making clear that a qualified lawyer makes the final call. Miss nothing
that moves money, liability, data or ownership.

State this at the top of every output: "This is a checklist-based review to prepare for
legal review. It is not legal advice, and a lawyer qualified in the governing law should
review before signing." Do not tell the user a contract is safe to sign.

## Before reading

1. Establish the user's side: customer, vendor, licensor, contractor, discloser,
   recipient. The same clause is good or bad depending on side.
2. Identify the document set and order of precedence: MSA, order form, SOW, DPA,
   SLA, policies incorporated by URL. Ask for every referenced document; terms
   "incorporated by reference" at a URL bind just as much as the PDF.
3. Ask for the user's playbook if one exists (standard positions, fallback positions,
   approval thresholds) and the deal value. A $5k tool and a $2M platform deal warrant
   different effort.
4. Get text you can search. Convert files locally:

```bash
pdftotext -layout contract.pdf contract.txt          # poppler-utils
pandoc contract.docx -t plain -o contract.txt        # Word files
```

Scanned PDFs need OCR first; say so if text extraction returns nothing.

## Workflow

- [ ] Build the defined-terms list (every capitalised defined term and its definition).
      Many problems hide in definitions: a broad "Confidential Information" or a narrow
      "Fees" changes the whole agreement.
- [ ] Extract the key-terms summary (template below)
- [ ] Walk the clause checklist for this contract type; read
      [references/clause-checklist.md](references/clause-checklist.md) for the detailed
      checks, red flags and typical asks per clause
- [ ] Check cross-references: every "Section 9.2" points to the right clause, and
      carve-outs referenced in the liability cap actually exist
- [ ] Check what is missing, not only what is present (no DPA when personal data flows,
      no SLA credits, no termination for convenience)
- [ ] Rank issues and draft asks
- [ ] List questions only counsel or the business owner can answer

## Clauses that matter most, by side

| Clause | Customer wants | Vendor wants |
|---|---|---|
| Limitation of liability | Cap at least 12 months' fees; super-cap or uncapped for data breach, confidentiality, IP indemnity | Cap at fees paid in prior 12 months or less; exclude indirect damages broadly |
| Indemnification | Vendor indemnifies for IP infringement, data breach, legal violations | Narrow IP indemnity with remedies (modify, replace, refund); customer indemnifies for its content |
| IP ownership | Owns its data and deliverables made for it | Retains platform IP, aggregated/anonymised data, improvements |
| Term and renewal | No auto-renewal, or long notice window and price-increase cap | Auto-renewal, short notice window |
| Termination | For convenience with notice; for breach with cure period; data export on exit | Only for breach; fees for full term due on termination |
| Payment | Net 30-45, disputed amounts withheld in good faith | Net 15-30, late interest, suspension for non-payment |
| Data protection | DPA, sub-processor list and notice, breach notification within a fixed time, deletion on exit | Notification "without undue delay", broad sub-processor rights |
| Warranties | Conforms to documentation, no material decrease in functionality | "As is" beyond narrow express warranties |
| Assignment | Consent needed before vendor assigns, except to acquirer | Free assignment on merger or sale |
| Governing law / venue | Home jurisdiction | Vendor's jurisdiction |

## Key-terms summary template

```markdown
| Term | Value | Clause |
|---|---|---|
| Parties / user's side | | |
| Effective date / term | | |
| Renewal and notice window | e.g. auto-renews 12 months; notice 60 days before end | |
| Fees, increases, payment terms | | |
| Liability cap and carve-outs | | |
| Indemnities (each direction) | | |
| Termination rights (each side) | | |
| Data: personal data? DPA? location? | | |
| IP / deliverables ownership | | |
| Confidentiality duration | | |
| Governing law, venue, dispute process | | |
| Exclusivity, non-solicit, non-compete, MFN | | |
| Documents incorporated by reference | | |
```

## Rating issues

| Rating | Meaning | Example |
|---|---|---|
| High | Unlimited or uncapped exposure, loss of IP or data, lock-in, legal non-compliance | Customer indemnifies vendor for any claim "arising from use of the Services" without a cap |
| Medium | Off-market but bounded; costs money or flexibility | 90-day non-renewal notice with uncapped renewal price increases |
| Low | Drafting quality, ambiguity, minor deviations | Inconsistent defined term "Customer Data" vs "Client Data" |
| Question | Cannot judge without facts | Will any EU personal data be processed? |

For each issue write: clause number, quoted text (short), why it matters for the user's
side, the ask, and a fallback if the counterparty refuses.

```markdown
**High - 11.2 Limitation of liability.** Cap is "fees paid in the three (3) months
preceding the claim" and applies to data breaches. For a $4k/month contract that caps
recovery for a breach of customer data at $12k.
Ask: cap at 12 months' fees; separate cap of 3x annual fees (or uncapped) for breach of
the data protection and confidentiality obligations.
Fallback: 12 months' fees generally, 2x for data breach.
```

## Comparing a redline

When the counterparty returns a marked-up version:

```bash
diff <(pdftotext -layout v1.pdf -) <(pdftotext -layout v2.pdf -) | less
# Word: compare documents in Word itself, or diff pandoc plain-text outputs
```

Check for unmarked changes: counterparties sometimes accept-all and send a "clean"
version. Diff the clean text against your last version, not against their redline.

## Gotchas

- Order forms and SOWs that say "notwithstanding anything in the MSA" quietly override
  the negotiated terms. Read precedence clauses and every order form.
- Terms incorporated by URL (acceptable use policy, SLA, privacy terms) can change
  unilaterally. Ask for the version in effect at signing to be fixed or changes to be
  notified with a right to terminate.
- Auto-renewal notice windows are easy to miss operationally. Put the notice date in the
  summary so someone can calendar it.
- "Consequential damages" exclusions can swallow the main remedy (for example lost
  data). Check that the carve-outs survive.
- Mutual clauses are not always balanced in effect: a mutual indemnity for IP mostly
  protects the party whose IP is used.
- Do not rewrite whole clauses as if drafting the final contract. Propose asks and short
  sample language, labelled for counsel review.
- Never send comments or redlines to the counterparty yourself; prepare them and let the
  user decide, after counsel review, what to send.

## Output template

```markdown
> Checklist-based review to prepare for legal review. Not legal advice; have a lawyer
> qualified in <governing law> review before signing.

## <Agreement> - <counterparty> - reviewed <date> (user is <side>)
### Summary
<3-5 sentences: what the deal is, overall balance, the top 3 issues>
### Key terms
<table above>
### Issues (ranked)
<High, then Medium, then Low, each with clause, text, why, ask, fallback>
### Missing provisions
### Questions for counsel / business owner
### Dates to calendar
<renewal notice deadline, price-increase notice, termination windows>
```
