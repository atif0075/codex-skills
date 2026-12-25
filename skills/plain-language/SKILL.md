---
name: plain-language
description: Rewrites text for broad audiences in plain language - public notices, policies, help-center articles, onboarding, consent and error text, letters, benefits and health information - so readers can find what they need, understand it the first time and act on it. Applies plain-language rules (reader's task first, everyday words, short sentences, active voice, defined terms, clear headings), keeps legal and technical meaning intact, and measures with a stdlib readability script. Use when asked to simplify, make something easier to understand, lower the reading level, de-jargon, or write for the general public or non-native readers.
license: MIT
---

# Plain language

Text is plain when its intended readers can find what they need, understand what they
find, and use it to act, on the first read. Reading-level scores are a symptom check,
not the goal; the goal is that a real reader does the right thing.

## Before rewriting

Answer these from the source text and the user. Ask when unsure.

| Question | Example answer |
|---|---|
| Who reads this, and in what situation? | Benefit recipients, on a phone, worried about losing payments |
| What must they do, by when? | Upload pay stubs by 5 May or benefits stop |
| What do they already know or not know? | Do not know what "redetermination" means |
| Which wording is fixed? | Statutory phrases, legal definitions, regulated disclosures |
| Who must approve the result? | Legal, compliance or clinical reviewer |

If text has legal, medical, financial or safety consequences (contracts, consent forms,
dosage, eligibility, privacy notices), the plain version must be reviewed by the
responsible professional before use. Say so in the output; do not present it as cleared.

## Workflow

```
- [ ] 1. Identify reader, situation, required action and fixed wording
- [ ] 2. Measure the original: python3 scripts/readability.py original.md
- [ ] 3. Extract the facts: actions, deadlines, amounts, conditions, consequences, contacts
- [ ] 4. Reorder: what the reader must do and why it matters goes first
- [ ] 5. Rewrite with the rules below; keep every fact from step 3
- [ ] 6. Measure again; work on the flagged sentences, not the average
- [ ] 7. Check meaning: every fact from step 3 present and unchanged
- [ ] 8. Test with real readers or the paraphrase check; hand off for expert review
```

## Rules

### Structure
- Put the reader's main question and required action first. Background last, if at all.
- Use headings written as questions or tasks: "What you need to do", "What happens if
  you do not reply", "How to get help".
- One topic per paragraph; paragraphs of one to three sentences.
- Numbered lists for steps in order; bullets for items with no order.
- Tables for if-then rules and comparisons ("If you earn less than X, you pay Y").
- Put dates, amounts and contact details where the reader needs them, not in a footer.

### Sentences
- Average 15-20 words; break anything over 25 words unless it is a simple list.
- One idea per sentence. Split at "and", "which", "however".
- Active voice with a clear actor: "We will stop your payments", not "Payments will be
  discontinued".
- Address the reader as "you" and the organisation as "we".
- Positive form where possible: "Send the form by Friday" over "Do not fail to send...".
- Put conditions before consequences: "If you move, tell us within 10 days."

### Words
| Instead of | Use |
|---|---|
| commence, initiate | start |
| terminate, discontinue | end, stop |
| utilise | use |
| prior to, subsequent to | before, after |
| in the event that | if |
| sufficient, insufficient | enough, not enough |
| ascertain | find out |
| pursuant to | under |
| remuneration | pay |
| facilitate | help, make possible |

- Keep a necessary technical or legal term, but define it at first use in plain words:
  "your deductible (the amount you pay before your insurance starts paying)".
- Use one word for one thing throughout. Switching "claim", "application" and "request"
  makes readers think there are three things.
- Avoid noun strings, double negatives, Latin abbreviations (e.g., i.e., etc.) and
  undefined acronyms.
- Write numbers as numerals; write dates unambiguously ("5 May 2026", not "05/05").

## Before and after

```text
Before (grade 16):
Pursuant to the applicable regulations, your application for continued eligibility has
been reviewed and a determination has been made that the documentation submitted was
insufficient to substantiate the eligibility criteria.

After (grade 6):
We need more information to keep paying your benefits.
Send us your last 2 pay stubs by 5 May 2026.
If we do not get them by then, your payments will stop.
```

The rewrite keeps every fact (more documents needed, which documents, deadline,
consequence) and adds the one the original implied but never said: what to send.

## Measuring

```bash
python3 scripts/readability.py notice.md                      # report, exit 1 if grade > 8
python3 scripts/readability.py notice.md --max-grade 6 --top 5
python3 scripts/readability.py notice.md --jargon jargon.txt  # one term per line
pbpaste | python3 scripts/readability.py -                    # from stdin
```

The script prints Flesch Reading Ease, Flesch-Kincaid grade, sentence-length stats, the
share of three-syllable words, likely passive sentences, jargon hits and the longest
sentences. It ignores code blocks, URLs and tables.

| Audience | Target |
|---|---|
| General public, public services | Grade 6-8 |
| Health, benefits, safety information | Grade 6 or lower where possible |
| Consumer product help | Grade 7-9 |
| Professional but non-specialist | Grade 9-11 |

Formulas only count syllables and sentence length. Short sentences full of undefined
jargon still score well, and a necessary long word ("prescription") scores badly. Fix
the specific flagged sentences; never chop sentences mechanically to hit a number.

## Testing with readers

The strongest check is a reader from the audience. If none is available:

- **Paraphrase check**: for each section, can you state in one sentence what the reader
  must do and what happens if they do not? If you cannot, neither can they.
- **Task check**: write three questions a reader arrives with ("When is the deadline?",
  "What do I send?", "Who do I call?") and time how fast each answer is found.
- **Skim check**: read only the headings and bold text. The required action must be visible.
- Suggest a short usability test (5 readers, ask them to find and explain the action)
  for high-stakes text.

## Gotchas

- Losing a legal condition while simplifying ("may" vs "will", "within 30 days of the
  date on this letter" vs "within 30 days"). Keep the precise condition; simplify around it.
- Talking down to readers. Plain is not childish: no exclamation marks, no cartoons of
  serious topics, no "Don't worry!".
- Removing the definition of a term the reader will meet elsewhere (on a form, a phone
  menu). Keep the term and explain it.
- Translating word-for-word afterwards: plain English helps translation, but translated
  text needs its own review.
- Accessibility overlaps: also use descriptive link text ("Upload your pay stubs", not
  "click here") and do not rely on colour alone to signal urgency.

## Output

```markdown
**Reader / action:** benefit recipients / upload 2 pay stubs by 5 May 2026
**Readability:** grade 15.8 -> 6.4; sentences over 25 words 9 -> 0; passive 60% -> 10%
**Facts preserved:** 7/7 (list attached: deadline, documents, consequence, appeal right, phone, hours, case number)
**Fixed wording kept:** appeal rights paragraph (statutory text), defined in plain words above it
**Needs review by:** legal/compliance before sending; not reviewed by a professional
**Suggested test:** 5-person comprehension check on the "what to send" section
```
