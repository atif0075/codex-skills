# Forecasting Pipeline - Evidence Report

Target: <tickets / revenue / demand units>   Granularity: <daily per site / weekly total / ...>
Horizon: <h periods>   Decision lead time: <periods>   Planning quantile: <q80 / ...>
Decision-maker: <name, role>   Date range of work: <start> to <end>
Prepared by: Codex with <user name> reviewing

## 1. Summary

<3-5 sentences: chosen model, its backtest accuracy vs the best baseline at the decision lead
time, interval coverage, where forecasts land and on what schedule, monitoring status.
Only numbers from the backtest and monitoring runs.>

## 2. Framing (confirmed)

`forecast/FRAMING.md` approved by <name> on <date>.

| Item | Value |
|---|---|
| Decision | |
| Horizon / cadence | |
| Granularity / hierarchy | |
| Cost of error (which direction is worse) | |
| Data latency (gap) | |

## 3. Data audit

| Series / scope | Issue found | Treatment |
|---|---|---|
| | | |

History used: <first ds> to <last ds>, <n series>, snapshot <path / run_id>

## 4. Backtest design

Folds: `forecast/folds.csv` - <n> cutoffs, step <s>, horizon <h>, gap <g>, expanding window.
Baselines command: `<forecast_eval.py backtest ...>`

## 5. Results (identical folds)

Command: `<forecast_eval.py score ...>`

<paste overall table: Model | n | MAE | RMSE | WAPE | Bias | MASE | Cov80 | Cov95>

WAPE by fold:

<paste table>

Accuracy at decision lead time (<lead>):

| Model | WAPE | Bias | Cov80 |
|---|---|---|---|
| | | | |

## 6. Intervals

| Model | Nominal 80% coverage | Nominal 95% coverage | Calibration applied |
|---|---|---|---|
| | | | |

## 7. Model choice

Chosen: <model> - rationale with reference to the tables above (`forecast/MODEL_CHOICE.md`).
If no model beat seasonal naive meaningfully, state that and what was shipped.

## 8. Pipeline

| Piece | Location | Schedule |
|---|---|---|
| Ingest + validation | | |
| Train | | |
| Predict + publish | | |
| Output table / view | | |
| Monitor | | |

First production run: <run_id, date, row count, publish checks passed>

## 9. Shadow period

| Period | Old forecast WAPE | New forecast WAPE | Lead | Source |
|---|---|---|---|---|
| | | | | |

Switch-over decision: <date, by whom>

## 10. Monitoring

Command and thresholds: `<forecast_eval.py monitor ... --max-wape ... --min-coverage80 ...>`
Threshold basis: <e.g. 1.25 x backtest WAPE at lead 14>
Latest output:

```
<paste>
```

Alert route: <channel>   Breach test (forced low threshold) evidence: <link/log>

## 11. Open items

- <items, owners>
