---
name: launch-week-playbook
description: Runs a developer-product launch week end to end - sets the goal metric and baseline, builds a day-by-day plan from T-14 to T+7, produces and checks every launch asset (changelog, docs quickstart, demo, landing page, Open Graph cards, Product Hunt listing, Show HN post, X thread, email), prepares the product for launch traffic with load tests, caching, abuse limits, monitoring and an incident plan with named roles, follows each venue's rules and etiquette, staffs the reply rota, and finishes with a post-launch readout of signups, activation and paid conversion by source against baseline. Use when someone says "we're launching next week", "plan our Product Hunt launch", "prepare a Show HN", "launch week for our dev tool / API / open source project", "make sure the site survives launch day", or "how did the launch go".
license: MIT
---

# Launch Week Playbook

Done well means: before launch day every asset exists, has been reviewed by the user
and checked (links resolve, cards render, docs quickstart works on a clean machine);
the product has been load-tested beyond the expected peak with monitoring, alerts,
kill switches and an on-call rota in place; posts follow each venue's rules (no vote
solicitation, no sockpuppets, no fake reviews); the team answers comments for the whole
first day; and a week later a readout compares signups, activation and paid
conversion by source with the pre-launch baseline, lists what broke and what was fixed,
and states what the launch cohort did after the spike. No result is predicted in
advance; goals are labelled goals.

## Before you start

| Input | Why | If missing |
|---|---|---|
| What is launching (product, major version, open source release) and for whom | Shapes venues and assets | Ask; write a one-paragraph positioning |
| Launch date and time zone of the team | Calendar, rota | Propose; check against holidays and big industry events |
| Repo(s), docs site, marketing site, status page | Assets and readiness | Ask for access |
| Analytics with UTM/referrer attribution, signup and activation events | Readout | Set up in T-14 tasks |
| Infra overview (hosting, DB, queues, CDN), current peak traffic | Load plan | Read infra code; ask |
| Who is on the team that week, and their accounts on PH / HN / X | Rota, posting | Ask |

Hard stops (explicit confirmation needed):

- Publishing anything: posts, emails, changelog, releases, tags. Codex drafts and
  checks; the user (or named owner) publishes from their own accounts.
- Running load tests against production or shared infrastructure. Use staging or an
  isolated environment unless the infra owner approves a production test window.
- Changing production infrastructure (scaling, CDN rules, rate limits) - prepare
  changes as PRs; owners apply.
- Sending email to lists: confirm the list has consent and the content is approved.
- Anything that games a venue: asking for upvotes, coordinated voting, posting from
  multiple accounts, undisclosed incentives. Refuse and explain the venue's rules.

## Phase 1 - Goal, baseline and launch shape (T-14)

1. Write the goal in `launch/plan.md`: one primary metric (activated signups in the
   launch week, or paid conversions for paid products), two secondary (e.g. GitHub
   stars, waitlist conversions), and the baseline from the last 4 weeks.
2. Pick venues and days. Read `references/channel-playbooks.md` first.

| Product | Default shape |
|---|---|
| Dev tool with a free tier or OSS | Show HN on one day, Product Hunt on another, X/LinkedIn thread + email + changelog on PH day, community posts across the week |
| API / infrastructure product | Docs-first: quickstart, example repo, Show HN if it can be tried without sales; partner and newsletter outreach |
| Major version of an existing product | Changelog + email to users + in-app announcement + social; HN only if independently interesting |
| Paid-only, no trial | Fix the try-it path first (sandbox, demo, free tier); otherwise skip HN |

Staggering venues gives the team capacity to answer comments well and gives two
traffic peaks. Avoid launching the day of a major platform event that floods the same
audience (the user knows their calendar; ask).

3. Instrument attribution: signup and activation events must carry the first-touch
   source. Generate tagged links per channel:

```bash
python3 scripts/launch_preflight.py links --base https://acme.dev/ --campaign launch-2026-11 \
  --channel producthunt:launch --channel x:social --channel linkedin:social \
  --channel newsletter:email --channel community:social --out launch/links.csv
```

For Hacker News, link the plain URL (the community dislikes tracking parameters);
attribute via the `news.ycombinator.com` referrer instead. For deeper attribution work,
hand off to `$utm-attribution`.

Exit gate: goal, baseline, venue-by-day plan and owners approved by the user.

## Phase 2 - Day-by-day plan

Copy `templates/launch-calendar.md` to `launch/calendar.md` and fill it. Skeleton:

| Day | Product & infra | Assets | Distribution | People |
|---|---|---|---|---|
| T-14 | Feature freeze scope; analytics events verified | Positioning, asset list, owners | Venue plan; list of communities and their rules | Rota draft |
| T-10 | Load test 1; fix top bottleneck | Changelog draft, docs quickstart, demo script | PH listing draft (scheduled, not live) | Confirm availability |
| T-7 | Abuse limits, kill switches, alerts | Demo video, screenshots, OG images | Show HN draft, X thread, email draft | Brief supporters on rules (share, never ask for votes) |
| T-5 | Load test 2 at target; status page ready | Landing page final | Press/newsletter notes sent with embargo if any | Incident roles assigned |
| T-3 | Deploy freeze except fixes | All assets reviewed by user | Final review of every post | Reply rota per time zone |
| T-1 | Preflight checks green; on-call briefed | Cards validated | Schedule what can be scheduled | Sleep plan for launch day |
| T0 | Monitor dashboards, incident channel open | Changelog live, release tagged | Venue A goes live; posts published by owners | Rota answers every comment |
| T+1 | Fix what broke | FAQ from comments into docs | Venue B (if staggered) | Same |
| T+2..T+5 | Ship small fixes; thank-you changelog entry | Write-up / blog if useful | Community posts within rules; reply to follow-ups | Hand-off back to normal support |
| T+7 | Readout | | | Retro |

## Phase 3 - Assets

Read `references/channel-playbooks.md` for venue-specific formats. Asset checklist:

- [ ] **Changelog entry / release notes** - what is new, who it is for, upgrade notes,
      links to docs. `$changelog-writing`; for announcement copy from it,
      `$changelog-to-announcement`.
- [ ] **Docs quickstart** that gets a new user to the first working result in minutes,
      tested on a clean environment by someone (or a container) without prior setup.
- [ ] **README** (open source) with install, a minimal example, and a screenshot or GIF.
      `$readme-writing`.
- [ ] **Demo**: 30-90 second video showing the real product doing the core job, no
      stock footage; captions burned in or provided; a GIF version for the README and
      X; a live sandbox or demo account if signup is heavy.
- [ ] **Landing page**: what it is, who it is for, how to try it, pricing or "free",
      one primary call to action, works on mobile.
- [ ] **Open Graph / Twitter cards** for the landing page, docs quickstart and
      changelog post (absolute https image URLs, 1200x630 is the common size).
- [ ] **Product Hunt listing**: name, tagline, description, gallery images, video,
      maker comment, topics; scheduled in advance.
- [ ] **Show HN post**: title in the venue's format, link to something people can try,
      a first comment with background and what feedback is wanted.
- [ ] **X / LinkedIn thread**: hook post with the demo video uploaded natively, 3-6
      follow-ups with specifics, link in the first or last post per platform norms,
      alt text on images. `$social-media-content` for drafting.
- [ ] **Email** to users/waitlist with consent; plain, short, one link.
- [ ] **FAQ / prepared answers** for predictable questions: pricing, open source
      licence, data handling, self-hosting, roadmap, comparisons with alternatives.

Every draft goes in `launch/assets/` and is approved by the user before T-3.

Preflight every public URL that posts will link to:

```bash
python3 scripts/launch_preflight.py check --file launch/urls.txt --runs 5 --max-ms 1500
```

It checks status, redirects, median response time, title, description, canonical, Open
Graph and Twitter tags and whether the og:image loads. Fix every failure, then paste the
URLs into each platform's composer once to warm and verify the card previews.

Exit gate: preflight passes; user approved all assets.

## Phase 4 - Launch traffic readiness

Read `references/launch-readiness.md` and work its checklist. The essentials:

- **Load test** signup, login, the quickstart's API calls and the landing/docs pages at
  several times the expected peak (estimate from past spikes or venue traffic the user
  has seen; label it an estimate). Use k6 or the team's tool on staging:

```bash
k6 run -e BASE_URL=https://staging.acme.dev scripts-k6/signup-flow.js   # staged ramp defined in the script; see references/launch-readiness.md and $load-testing
```

- **Cache** marketing pages, docs and images at the CDN; make sure launch pages do not
  hit the database per request.
- **Protect** signup and free-tier APIs: rate limits per IP/account, bot protection on
  signup, email verification queue that cannot stall signups, limits on expensive
  free-tier operations.
- **Kill switches** (feature flags) for heavy or risky features; a way to show a
  "high demand" waitlist instead of failing. `$feature-flags`.
- **Monitoring**: dashboards for traffic, error rate, p95 latency, signup success,
  queue depth, DB connections; alerts with launch-day thresholds; synthetic check of
  the signup and quickstart path every few minutes (`$synthetic-monitoring`,
  `$uptime-monitoring`); error tracking with release tagging (`$sentry-error-tracking`).
- **Incident plan**: roles (incident lead, fixer, communicator), channel, status page,
  pre-written status updates and a venue reply for "site is down". `$incident-command`
  covers running an incident.

Exit gate: load test results recorded (p95, error rate at target load); alerts tested
by triggering one; rota and incident roles confirmed.

## Phase 5 - Go/no-go review (T-1)

Hold a 30-minute review with the launch lead and owners. Every line needs a yes, or an
explicit decision to proceed without it:

| Check | Evidence | Go? |
|---|---|---|
| Quickstart works on a clean machine/container today | Run log or recording | |
| Preflight passes for every linked URL | `launch_preflight.py check` output | |
| Social cards render on X, LinkedIn and Slack | Screenshots | |
| Load test at target passed after last fixes | k6 summary | |
| Alerts tested, on-call reachable, incident channel open | Test alert screenshot | |
| Kill switches and waitlist mode tested in staging | Flag names, test notes | |
| Deploy freeze in place; rollback tested | Release notes | |
| All posts and emails approved by the user | Approval note per asset | |
| Reply rota covers the venue's active hours | Calendar | |
| Analytics: test signup from each tagged link shows the right source | Event screenshots | |

If the quickstart, signup, or attribution check fails, move the date. A launch only
happens once per venue; a day's delay costs far less than a broken first impression.

## Phase 6 - Launch day and week

- Publish in the planned order; the owner posts from their own account.
- Reply rota answers every substantive comment on each venue within the agreed time,
  honestly, including criticism. Thank people; do not argue. Log bugs and feature
  requests from comments in one list with links.
- Watch dashboards on a fixed cadence (e.g. every 30 minutes for the first 8 hours).
  If an alert fires, follow the incident plan; post status updates where users are.
- Share the launch with your own audiences without asking for votes; a link to the
  post with "we launched today, feedback welcome" is fine on most venues.
- Ship small fixes from comments quickly and say so in the thread.
- Track the day in `launch/log.md` (time, event, action, link) - it feeds the readout.

Comment triage for the rota:

| Comment type | Response | Also |
|---|---|---|
| Bug report | Thank, reproduce, give an ETA or workaround | Issue/ticket with link to the comment |
| "How is this different from X?" | Prepared answer, adapted; be fair to X | Note if the answer was unclear |
| Pricing/licence question | Prepared answer, link to the page | Fix the page if people keep asking |
| Harsh criticism with substance | Acknowledge, explain trade-offs, say what you will change | Add to feedback themes |
| Off-topic or hostile | One polite reply at most, or none | Do not escalate |
| Security report | Thank, move to private channel immediately | Follow the security process |

Exit gate for launch week: every comment thread has an answer or a deliberate
non-answer, every reported bug has a ticket, and fixes shipped are noted in the threads.

## Phase 7 - Proof: post-launch readout (T+7 to T+14)

Export a daily CSV (`date, source, visits, signups, activated, paid`) covering the
baseline, launch and after windows, then:

```bash
python3 scripts/launch_readout.py --csv launch/daily.csv --launch 2026-11-04 --launch-days 7 --baseline-days 28
```

Fill `templates/report.md` with: goal vs result (labelled), source table with signup
and activation rates, lift vs baseline and the after-window decay, launch cohort
activation and early retention, incidents and what was fixed, top feedback themes with
links, venue outcomes (rank or front-page status as observed, with screenshots), costs
and time spent, and what to repeat or change. Run a short retro and record decisions.

Readout rules:

- Compare launch-week signups with baseline signups on activation and week-2 activity,
  not only on volume. A large, low-intent cohort can lower activation rates while
  raising absolute activations; report both.
- Attribute to venues with first-touch source and referrer; state the share that landed
  in direct/unknown rather than reallocating it by guesswork.
- Record venue outcomes as observed (rank, featured, front page) with screenshots and
  times; do not estimate traffic you did not measure.
- Hand the feedback list to the product owner as tickets, and the incident notes to
  `$postmortem-writing` if anything user-facing broke.

Exit gate: the user has the filled report, the retro decisions are written down, and
every launch-week bug is either fixed or ticketed.

## Pitfalls

- **Upvote campaigns.** Asking for votes, voting rings and fake accounts violate
  Product Hunt's and Hacker News's rules and get posts penalised or removed.
- **Landing pages as Show HN.** Show HN is for things people can try now.
- **Measuring votes instead of activation.** A top rank with no activated users is a
  failed launch for a product business.
- **Launching untested quickstarts.** The first comment will be "it doesn't install".
- **No one available to reply** in the hours when the venue's audience is awake.
- **Deploying big changes on launch day.** Freeze except fixes.
- **Broken social cards** because the image is relative, too large, or cached from an
  old version.
- **Free-tier abuse** spikes (crypto mining, spam signups) right after launch; limits
  must exist before T0.
