---
name: tech-debt-ledger
description: Makes tech debt measurable and fundable - mines git for hotspots (churn x complexity, bug-fix density, author spread), collects debt items with evidence, estimates interest and cost of delay as labeled ranges, validates everything into a ledger, ranks it by CD3 into a capacity-fitted roadmap, and writes a one-page leadership brief plus an evidence report. Use when someone says "we need to pay down tech debt but can't justify it", "make a tech debt roadmap", "leadership wants numbers before giving us a refactoring quarter", "where is our code rotting", or asks to turn a list of complaints into a prioritized, owned and budgeted plan.
license: MIT
---

# Tech Debt Ledger & Roadmap

Done well means: every debt item in the ledger points at evidence a skeptic can check
(file paths, git numbers, incident links, timings), its ongoing cost and its paydown
effort are written as ranges and labeled as estimates with the basis stated, items are
ranked by a formula anyone can recompute, the roadmap fits the capacity leadership
actually offered, and a one-page brief asks for a specific decision. The report shows
how each number was produced so the ledger can be re-run next quarter and compared.

## Before you start

Ask the user for:

- Scope: whole repo, or named services/directories. Multiple repos are fine; run the
  hotspot step per repo.
- Window: default the last 12 months of git history. Shorter if the codebase was
  restructured recently (renames reset churn).
- Sources of pain beyond git: incident tracker or postmortems, bug tracker label, CI
  timings, on-call pages, a developer survey if one exists. Get read access or exports.
- Capacity: how many engineer-days per quarter leadership will consider for debt work.
  If unknown, produce the roadmap at two capacity levels and let the brief ask.
- Loaded hourly cost, if the user wants money figures. If not provided, keep everything
  in engineer-hours; never invent a salary figure.
- Who decides: the audience of the brief (CTO, VP Eng, product leadership).

Hard stops: this skill is analysis and planning. It does not refactor code. Do not open
refactoring PRs, delete code, or change CI as part of this engagement unless the user
separately asks; hand execution to `$safe-refactoring`, `$dependency-upgrades` or
`$dead-code-removal`. Developer survey answers are personal data: aggregate them and do
not quote individuals by name without consent.

## Phase 0 - Frame the engagement

Set up the working folder and agree on definitions before collecting anything:

```bash
mkdir -p ledger/items
git rev-parse HEAD > ledger/ANALYZED_COMMIT
git log -1 --format=%cd --date=short >> ledger/ANALYZED_COMMIT
```

Agree with the user on what counts as debt for this exercise. Use this test: an item is
debt only if (a) it makes future change slower, riskier or more expensive, (b) paying it
down is a finishable piece of work, and (c) someone can name what it costs today.

| Often raised | Debt? | Why |
|---|---|---|
| "This code is ugly" with no churn or bugs | No | Costs nothing while untouched; note it and move on |
| Framework or runtime past end of life | Yes | Security and hiring exposure with a date attached |
| Feature the product team wants | No | That is roadmap work; do not launder features through the debt budget |
| Missing tests on code that changes every week | Yes | Every change carries regression risk and review drag |
| Choice the team disagrees with but that works | Usually no | Record as an ADR question, not debt, unless it causes measurable cost |
| Slow CI or flaky tests | Yes | Measurable minutes and reruns per day |
| Manual deploy or recovery steps | Yes | Toil with a frequency and a duration |

Interview two or three engineers per area for 20 minutes each with fixed questions, and
record answers as aggregated notes (no names in the ledger):

1. Which part of the code do you avoid touching, and what happens when you have to?
2. What did the last change there cost you that it should not have?
3. What breaks most often after a release, and how do you find out?
4. If you had two weeks with no feature work, what would you fix first and why?

Each answer becomes a candidate item only after evidence is found for it in Phase 1 or 2.

## Phase 1 - Hotspots from git

```bash
python3 <skill>/scripts/hotspots.py --since "12 months ago" --depth 2 --top 30 --csv ledger/hotspots.csv > ledger/hotspots.md
```

What the columns mean and how to read them:

| Signal | Reads as | Watch out |
|---|---|---|
| High commits x high ws_complexity | Expensive to change and changed often: the classic hotspot | Generated files and lockfiles; the script skips common vendor/generated paths, add your own |
| High fix_commits / commits | Defect-prone area | Commit messages must use fix/bug words; check a sample of 10 messages before trusting it |
| Many authors on one file | Coordination cost, merge conflicts | Also normal for config/registry files |
| One author, high churn | Knowledge concentration (bus factor) | Confirm the author is still on the team |
| recent_share > 0.5 | Getting worse now | Could be an active feature, ask the owner |

Then confirm the top 10 by reading code, not just numbers: open each file, note the
concrete problem (god class, copy-pasted logic, missing tests, tangled layers, outdated
framework). If the problem is not visible, it is not debt; drop it.

Optional precision: `lizard --csv <dir>` (cyclomatic complexity, many languages),
`radon cc -s -j <dir>` (Python), `npx eslint --rule 'complexity: [warn, 10]'` (JS/TS).
Use these to confirm, not to replace, the ranking.

Exit gate: `ledger/hotspots.md` exists, top 10 files have a one-line human diagnosis each.

## Phase 2 - Collect the rest of the debt

Hotspots find code debt. Other debt hides elsewhere. For each category, gather evidence:

| Category | Evidence command or source |
|---|---|
| Outdated or end-of-life runtime/framework | `node -v`, `python3 -V`, framework versions in manifests vs vendor EOL dates (endoflife.date) |
| Outdated dependencies | `npm outdated --json`, `pip list --outdated --format=json`, `go list -m -u all` |
| Slow build/test feedback | CI run durations (`gh run list --json createdAt,updatedAt,conclusion`), local build timings |
| Flaky tests | Re-run evidence from CI history (hand to the Pro `test-suite-rescue` skill if large) |
| Missing tests on risky code | Coverage report crossed with hotspots |
| Manual operational toil | On-call pages and runbook steps that are done by hand weekly |
| Incidents rooted in a component | Postmortem "root cause" sections that name a module |
| Markers left in code | `git grep -nE "TODO|FIXME|HACK|XXX" -- ':!vendor' | wc -l`, plus age via `git blame` |
| Architecture drift | Imports crossing intended boundaries (dependency-cruiser, import-linter, `go list -deps`) |

Write each item with `templates/debt-item.md`. One item = one thing that can be paid down
as a unit of work with a clear "done". "The billing module is bad" is not an item;
"Split `billing/calc.py` pricing rules from tax rules and cover both with tests" is.

Exit gate: every item has a title, area, owner, evidence link and a done-definition.
Items without evidence go to an "unverified" list in the report, not the ledger.

## Phase 3 - Estimate interest and cost of delay

Read `references/cost-of-delay.md` before estimating. Summary of the rules:

- Interest is the ongoing cost of not paying: extra hours per month spent working
  around the debt, plus expected incident/rework hours (probability x impact).
- Every estimate is a low/high range with a written basis: "PRs touching `calc.py` took
  a median 3.1 days to merge vs 1.2 days elsewhere (gh pr list, last 6 months); 9 PRs/month;
  assume 40-70% of the gap is due to the debt" is a basis. "Feels like a lot" is not.
- Effort is a low/high range in engineer-days from the owner, not from you alone.
- Deadlines (EOL dates, contract renewals, compliance dates) are recorded separately;
  they change urgency, not interest.

Measure what you can before estimating:

```bash
# time-to-merge for PRs touching a path vs the rest (last 6 months)
gh pr list --state merged --limit 500 --search "merged:>=2026-05-01" \
  --json number,createdAt,mergedAt,files > ledger/prs.json
python3 - <<'PY'
import json, statistics, datetime as d
prs = json.load(open("ledger/prs.json")); path = "src/billing/"
def days(p): return (d.datetime.fromisoformat(p["mergedAt"].rstrip("Z")) - d.datetime.fromisoformat(p["createdAt"].rstrip("Z"))).total_seconds()/86400
hit = [days(p) for p in prs if any(f["path"].startswith(path) for f in p["files"])]
rest = [days(p) for p in prs if not any(f["path"].startswith(path) for f in p["files"])]
print("touching", path, len(hit), "median days", round(statistics.median(hit), 2) if hit else None)
print("others", len(rest), "median days", round(statistics.median(rest), 2) if rest else None)
PY
```

Note: `gh pr list --json files` returns at most the first 100 files per PR; very large
PRs may be under-counted. Say so in the basis.

Exit gate: every ledger row has interest and effort ranges with a basis sentence; the
basis cites a measurement or an explicitly named assumption.

## Phase 4 - Build and validate the ledger

Put the items into `ledger/ledger.csv` with the columns documented in `scripts/ledger.py`
(`--help`). Keep the long-form item writeups in `ledger/items/<id>.md`.

```bash
python3 <skill>/scripts/ledger.py ledger/ledger.csv                  # validate + rank
python3 <skill>/scripts/ledger.py ledger/ledger.csv --capacity 40 --quarters 4 \
  --start 2027-01-01 --md ledger/roadmap.md --json ledger/roadmap.json
python3 <skill>/scripts/ledger.py ledger/ledger.csv --capacity 20 --quarters 4 \
  --start 2027-01-01 --md ledger/roadmap-low.md                    # second capacity level
```

Ranking logic, so you can explain it: items with a deadline inside the horizon go first;
the rest are ordered by CD3 = cost of delay per month / effort. High CD3 means the most
cost avoided per day invested. Payback months = effort hours / monthly cost of delay.

Illustrative reading of two rows (made-up inputs, to show the arithmetic only):

| Item | Interest h/mo | risk_h | Effort d | CoD h/mo | CD3 | Payback (6 h/day) |
|---|---|---|---|---|---|---|
| Split pricing rules from tax rules | 10-30 | 8 | 5-10 | 20 + 8 = 28 | 28 / 7.5 = 3.7 | 45 h / 28 = 1.6 months |
| Upgrade runtime before end of life | 2-4 | 0 | 3-6 | 3 | 3 / 4.5 = 0.7 | 27 h / 3 = 9 months |

The runtime upgrade still ranks first if its end-of-life date falls inside the horizon:
deadline items are not about interest, they are about avoiding a forced, unplanned
upgrade later. The brief should say exactly that.

Sanity-check the result with the owners:

- Does the top 5 match what the team would pick? If not, find out why: usually a missing
  risk (security, key-person) or an effort estimate that is off. Fix the inputs, never
  hand-reorder the output.
- Are dependencies between items respected? If TD-7 needs TD-3 first, move TD-3 up and
  note it in both items.

Exit gate: validation passes (exit 0), owners have reviewed their items, and the roadmap
exists at the agreed capacity (or two levels).

## Phase 5 - Leadership brief

Write `ledger/brief.md` from `templates/leadership-brief.md`. One page. It must contain:

1. The decision requested (for example "allocate 40 engineer-days per quarter for 2
   quarters to items TD-1..TD-6").
2. What it buys, in their terms: summed cost of delay avoided (range, estimate, hours or
   money if a loaded rate was provided), deadlines met, incident risk reduced.
3. What happens if not funded: the cost keeps accruing; name the deadline items.
4. How progress will be shown: the same hotspot and ledger commands re-run quarterly,
   with the metrics listed in Phase 6.

No adjectives where a number exists. Every number in the brief appears in the ledger
with its basis.

## Phase 6 - Make it repeatable

- Commit `ledger/` to the repo (or a docs repo) so the next run diffs against this one.
- Define 3-5 tracking metrics per funded item, measured the same way as the estimate
  (for example median time-to-merge for PRs touching the area, fix-commit ratio, CI duration).
- Add a quarterly reminder: re-run `hotspots.py` with the same window length and update
  `status` in the ledger.
- Debt intake: new items go in through the same template; reviewers can ask "where is
  the evidence?" and point to this skill's rules.

## Phase 7 - Proof

Fill `templates/report.md`:

- Inputs: repos, window, commit SHA analyzed, data sources and their access dates.
- Hotspot table (top 10) with the command that produced it.
- Ledger summary: item count, summed CoD range, summed effort range, and the validation
  output.
- Roadmap at each capacity level.
- Basis appendix: for each top-10 item, the measurement or assumption behind interest and effort.
- Unverified items and why they were excluded.
- What was measured vs estimated, stated explicitly.

## Pitfalls

- **Ranking by complexity alone.** Complex code nobody touches costs little. Churn makes
  it expensive. Use both.
- **Debt as a moral judgment.** Items are costs and options, not blame. Never attribute a
  hotspot to a named person in the brief.
- **Precise-looking numbers.** "37.4 hours/month" invites false confidence. Ranges with a
  basis are more honest and easier to defend.
- **Inventing money.** Without a loaded rate from the user, stay in hours.
- **Kitchen-sink items.** Items that cannot be finished in a quarter cannot be shown done.
  Split them.
- **Ignoring deadlines.** End-of-life runtimes and expiring contracts jump the queue even
  with low interest; the script handles this only if the deadline column is filled.
- **Renames resetting history.** Large moves make old files look cold and new ones look
  hot; check `git log --follow` on top items when a rename happened in the window.
- **Hand-editing the ranking.** If the order looks wrong, an input is wrong. Fix the input
  and re-run, so the next quarter's run is comparable.
