---
name: ghostwriting-voice
description: Writes posts, essays, newsletters, talks and emails in a specific person's voice by building a voice profile from their own samples - sentence rhythm, vocabulary, pronoun use, punctuation habits, recurring moves and things they never say - measured with a bundled stylometry script, then drafting from their ideas and checking the draft against the profile. Use when asked to write as or for someone (a founder, executive, client or the user), match the voice of existing posts, turn rough notes or a voice memo transcript into their writing, or make a draft sound less generic.
license: MIT
---

# Ghostwriting in a defined voice

A ghostwritten draft succeeds when the named author reads it and says "I would have
written that", their regular readers notice nothing, and every idea, story and opinion in
it actually belongs to the author. Voice is built from evidence (their real writing), not
adjectives like "witty and authentic".

## Consent and honesty

- The person whose voice is used must know and approve: either the user is that person,
  or the user writes on their behalf with their agreement (staff writer, agency, chief of
  staff). Ask if it is unclear.
- Do not write in a real person's voice to deceive others about who said something
  (fake quotes, reviews, testimonials, messages pretending to be someone who has not
  agreed), and do not produce work someone will submit where personal authorship is
  required (graded coursework, signed statements, some grant and journal contexts).
- Never invent experiences, anecdotes, customers, numbers or opinions and attribute them
  to the author. Use placeholders like `[STORY: a time a launch slipped?]` for the author
  to fill.
- Publishing or sending under the author's name happens only after they approve the final
  text.

Company-wide brand voice (one voice for many writers) belongs to `$brand-voice`.

## Collect samples

| Need | Guidance |
|---|---|
| Amount | 1,500+ words minimum; 5,000+ for a stable profile. Several pieces beat one long one |
| Type | Same genre and channel as the target (LinkedIn posts for LinkedIn, essays for essays) |
| Authenticity | Written by the author themselves, not previously edited by a team or ghostwriter |
| Recency | Last 1-2 years; voices drift |
| Unpolished input | Voice memos, Slack messages, talk transcripts: reveal natural phrasing and opinions |

Save samples as plain text or Markdown in one folder (for example `voice/samples/`).
Ask what the author dislikes in their own writing or in others' (phrases, formats); that
list is often the most useful input.

## Build the profile

1. Measure the mechanics with the bundled script:

```bash
python3 scripts/voice_profile.py voice/samples/*.md --json voice/profile.json
```

It reports sentence length (mean, median, p90, share of very short sentences), paragraph
length, bullet use, contractions, I / we / you rates, questions, exclamations, dashes,
semicolons, colons, parentheses, -ly adverbs, emoji, word length, Flesch reading ease,
favourite sentence openers, repeated phrases and top content words, with the range across
samples.

2. Read the samples and record what numbers cannot capture:

| Dimension | Questions to answer from the samples |
|---|---|
| Stance | Opinionated or balanced? Hedges ("I think") or asserts? Contrarian? |
| Openings | Starts with a story, a claim, a number, a question, a one-line hook? |
| Structure | Lists or prose? Headings? Short sections? How do pieces end (lesson, question, CTA, nothing)? |
| Evidence | Personal anecdote, data, named examples, analogies? From which domains (sport, cooking, engineering)? |
| Diction | Plain or technical? Jargon they use vs avoid? Profanity? British or American spelling? |
| Humour | Dry, self-deprecating, none? Where does it appear? |
| Signature moves | Recurring phrases, rhetorical patterns ("Here's the thing"), formatting quirks |
| Never | Words, topics, formats and tones they never use |

3. Write the profile file the drafts will follow:

```markdown
# Voice profile: <Name> (from 9 LinkedIn posts + 2 essays, 6,800 words, 2025-2026)

## In one line
Direct operator who teaches through one specific failure per post; short sentences, no jargon.

## Mechanics (from voice_profile.py)
- Sentences: median 9 words, 40% under 7 words; one long sentence per paragraph at most
- Paragraphs: 1-3 sentences; frequent one-line paragraphs
- Contractions always; "I" heavy, "we" for the team; questions about 1 per 150 words
- Dashes yes, semicolons never, no emoji, no exclamation marks

## Moves
- Opens with a concrete moment (time, place, number), never with a definition
- Middle: what went wrong, what changed, one number
- Ends with a single-sentence lesson; no "What do you think?" CTA

## Vocabulary
Uses: ship, customers, boring, fix. Avoids: leverage, synergy, journey, game-changer, "excited to announce".

## Never
Hashtag blocks, listicles over 5 items, motivational quotes, criticizing named competitors.

## Sample paragraph (verbatim, for calibration)
> ...
```

Keep the verbatim calibration paragraphs short (2-3) and from the author's own samples.

## Draft

1. Start from the author's material: notes, outline, transcript of them talking, bullet
   points of their opinion. If the user gives only a topic, ask for the author's view and
   one real example before drafting; generic content in a good imitation of the voice is
   still generic.
2. Write the draft following the profile's moves and mechanics. Use the author's terms for
   things, not synonyms.
3. Put `[CHECK]` markers on any fact, number or name you could not verify from the
   material, and `[STORY: ...]` placeholders where the piece needs a personal example.
4. Write two openings when the opening move is uncertain, and let the author choose.

From a voice memo transcript: keep their phrasing wherever it works in writing; remove
fillers, false starts and repetition; reorder for the written form; do not "upgrade" their
vocabulary.

## Check the draft against the profile

```bash
python3 scripts/voice_profile.py voice/samples/*.md --compare drafts/post.md
```

Lines marked `OFF` show metrics outside the samples' range (exit code 1 when any are).
Typical fixes:

| OFF metric | Fix |
|---|---|
| sentence_len_mean higher | Split compound sentences; cut clauses that start with "which" or "while" |
| contractions lower | Restore natural contractions (it is to it's) |
| ly_adverbs higher | Delete or replace with a concrete verb or detail |
| semicolons or colons higher | Use full stops, or the author's usual connector |
| flesch_reading_ease lower | Shorter words and sentences; replace abstractions with examples |
| i_per_1k much lower | The draft lectures instead of telling; put the author back in the story |

Metrics are a smoke alarm, not the target. A draft can match every number and still sound
wrong; read it aloud against a sample paragraph. Also scan for generic filler that no
individual voice contains:

```bash
rg -n -i "in today's|fast-paced|landscape|game.?changer|unlock|elevate|delve|journey|excited to (share|announce)|let's dive" drafts/post.md
```

## Hand-off

```markdown
**Draft:** drafts/2026-11-post-onboarding.md (412 words, LinkedIn)
**Profile check:** 0 metrics off range; 2 signature moves used (concrete opening, one-line lesson)
**For you to fill or confirm:**
- [STORY] paragraph 3: a customer moment where onboarding confused someone
- [CHECK] "support tickets dropped 48%" - from your notes, confirm the number and period
**Alternatives:** two opening lines at the end of the file
```

Then iterate on the author's edits: their changes to the draft are the best new samples.
Add approved, author-edited pieces to `voice/samples/` and rerun the profile periodically.

## Gotchas

- Imitating surface tics (one catchphrase in every post) produces parody. Use signature
  moves at the frequency they appear in the samples.
- Samples that were already ghostwritten or heavily edited teach the wrong voice. Ask.
- Mixing genres: someone's conference talk voice is not their LinkedIn voice.
- Smoothing out deliberate roughness (fragments, informal grammar) that is part of the voice.
- Adding claims or stories "for flavour". Every factual and personal claim must come from
  the author.

## Verification

- The draft passes `voice_profile.py --compare` or each `OFF` metric is a deliberate choice.
- The filler scan returns nothing.
- Every anecdote, number and opinion traces to the author's material or is marked for them.
- The author (or the user on their behalf) has approved the text before it is published or
  sent.
