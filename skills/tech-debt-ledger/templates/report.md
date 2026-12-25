# Tech Debt Ledger report - <repo(s)>

- Prepared: <date> by <name / Codex>
- Commit analyzed: <sha> on <branch>. History window: <since> to <date>
- Data sources and access dates: <git, tracker query, CI history, survey (aggregated)>

## Hotspots (measured)

Command: `python3 scripts/hotspots.py --since "<window>" --depth <n> --top 30`

| Rank | File | Commits | Fix commits | Authors | WS complexity | Human diagnosis |
|---|---|---|---|---|---|---|

Area roll-up (top 5):

| Area | Commits | Fix ratio | Hotspot sum |
|---|---|---|---|

## Ledger summary

- Items: <n> open, <n> planned. Unverified (excluded): <n>
- Summed cost of delay: <low>-<high> h/month (estimate)
- Summed effort: <low>-<high> engineer-days (estimate)
- Validation: `python3 scripts/ledger.py ledger/ledger.csv` -> exit <0>, output: <paste>

## Roadmap

At <capacity A> days/quarter: <link ledger/roadmap.md>
At <capacity B> days/quarter: <link ledger/roadmap-low.md>

Sensitivity: top 5 under low-end-only inputs: <ids>; under high-end-only: <ids>. Stable: <yes/no, which assumption matters>.

## Basis appendix (top 10 items)

| ID | Interest basis (measured part / assumed part) | Effort source | Risk basis |
|---|---|---|---|

## Measured vs estimated

- Measured: <list>
- Estimated: <list, with who estimated>

## Unverified items

| Claim | Source | Why excluded | What evidence would admit it |
|---|---|---|---|

## Tracking plan

| Funded item | Metric | Command | Baseline value | Next measurement date |
|---|---|---|---|---|
