---
name: forecasting-pipeline
description: Ships a business forecasting pipeline for demand, revenue, tickets or traffic - frames the decision and horizon, audits the history, scores naive and seasonal-naive baselines first, backtests candidate models (ETS/ARIMA, Prophet, gradient boosting with lag features) on identical rolling-origin splits, calibrates and checks prediction intervals, then productionizes scheduled training and forecasting with versioned outputs and monitors accuracy against actuals with alerts. Use when someone asks to "forecast demand", "predict next quarter's revenue", "forecast support ticket volume for staffing", "replace the spreadsheet forecast", "our forecast is always wrong", or needs prediction intervals and a retraining schedule rather than a one-off notebook.
license: MIT
---

# Forecasting Pipeline

Done well means: the forecast answers a stated decision at the right horizon and
granularity; every candidate model, including the chosen one, was scored on the same
rolling-origin backtest folds against naive baselines, with accuracy and interval coverage
reported per series and overall; the chosen model beats the best baseline by a margin that
holds across folds; the pipeline runs on a schedule, writes versioned forecasts with their
cutoff and model version, retrains on a defined cadence; and accuracy on new actuals is
monitored against the backtest expectation with an alert when it degrades.

## Before you start

| Input | Why |
|---|---|
| The decision the forecast feeds (staffing, purchasing, budget, capacity) and who makes it | Sets horizon, granularity and which errors cost more |
| Horizon and granularity (for example 8 weeks ahead, daily, per site) | Everything else follows |
| History: at least 2 full seasonal cycles where possible (2 years for yearly seasonality) | Backtesting and seasonality |
| Known drivers available in advance (promotions, price changes, holidays, launches) | Candidate regressors; only usable if known at forecast time |
| Where forecasts must land (warehouse table, planning tool, spreadsheet) | Output contract |
| Orchestrator and compute (Airflow, Dagster, dbt + Python, cron, Databricks jobs) | Scheduling |
| Python environment where packages can be installed | Modeling libraries |

Dependencies: the bundled `scripts/forecast_eval.py` uses only the Python standard library.
Model training uses third-party packages the user's environment must allow:
`statsforecast`, `prophet`, `mlforecast` + `lightgbm`, `pandas`. Install in the project's
environment with its package manager; ask before installing if the sandbox has no network.

Hard stops, confirm before:

- Writing forecasts into a production planning system or table that people act on.
  Run in shadow mode (written alongside the existing forecast) for at least one horizon first.
- Replacing an existing forecast that finance or operations reports against.
- Scheduling jobs on shared production compute.

## Phase 1 - Frame the problem

Write `forecast/FRAMING.md` with:

- [ ] Decision, decision-maker, and when they need the number (lead time).
- [ ] Target variable, unit and exact SQL definition (reuse the metric definition if a metrics
      layer exists).
- [ ] Horizon (how far ahead) and the forecast cadence (how often a new forecast is made).
- [ ] Granularity and hierarchy (total, region, store, SKU) and the level decisions use.
- [ ] Cost of error: is under-forecasting worse (stockouts, understaffing) or over? This picks
      the quantile to plan on (for example plan at the 80th percentile for staffing).
- [ ] Accuracy the decision needs, and what the current method achieves (if one exists, it
      becomes a baseline in the backtest).
- [ ] Data latency: how many periods after the period ends are actuals final? This becomes the
      gap between training cutoff and the first forecast period.

Exit gate: the decision-maker confirms horizon, granularity and the planning quantile.

## Phase 2 - Audit the history

Extract the series to `forecast/data/history.csv` with columns `unique_id,ds,y` (one row per
series per period; `unique_id` can be a single value). Then check:

```sql
-- Gaps and duplicates per series (Postgres/Snowflake style)
select unique_id, count(*) as periods, count(distinct ds) as distinct_periods,
       min(ds) as first_ds, max(ds) as last_ds
from forecast_history group by 1;
```

Read `references/backtesting-and-models.md` (section "Data audit") for the full checklist:
missing periods vs true zeros, outliers and one-off events, level shifts (a new product
line, a pricing change, a migration that changed how tickets are counted), the most recent
incomplete period, and leakage risks (features that are only known after the fact).

Decide and record treatment for each issue: fill missing periods with zero only when zero is
true; cap or flag outliers rather than deleting them; for structural breaks, train on data
after the break if enough remains, or add a regressor.

Exit gate: a cleaned history file plus a short audit note listing every adjustment.

## Phase 3 - Baselines and the backtest design

Baselines first, because a model that cannot beat seasonal naive is not worth running.

```bash
python3 scripts/forecast_eval.py backtest forecast/data/history.csv \
  --horizon 56 --season 7 --windows 6 --step 28 --gap 1 \
  --save-folds forecast/folds.csv --save-preds forecast/preds_baselines.csv \
  > forecast/backtest_baselines.md
```

This runs rolling-origin evaluation (expanding window) with `--windows` cutoffs spaced
`--step` periods apart, a `--gap` of periods between cutoff and first forecast period for
data latency, and scores naive, seasonal naive, drift, moving average and historical mean,
each with empirical 80% and 95% intervals from in-sample h-step errors. Metrics per series
and overall: MAE, RMSE, WAPE, bias, MASE (scaled by in-sample seasonal-naive error) and
interval coverage. See `--help` for all options.

Rules for the design:

- Folds cover the seasons that matter (if December is critical, a fold must forecast December).
- Horizon in the backtest equals the production horizon.
- `forecast/folds.csv` is the contract: every candidate model is trained and scored on exactly
  these cutoffs.

Exit gate: baseline table reviewed; the best baseline per series is known.

## Phase 4 - Candidate models

Read `references/backtesting-and-models.md` before choosing. Decision table:

| Situation | Start with |
|---|---|
| Few series, clear trend/seasonality, short history | ETS / ARIMA (`statsforecast` AutoETS, AutoARIMA) |
| Daily data with multiple seasonalities and holiday effects, business users want components | Prophet, or MSTL in statsforecast |
| Many related series (SKUs, stores), known-in-advance drivers, enough history | Gradient boosting on lag features (`mlforecast` + LightGBM), one global model |
| Intermittent demand (many zeros) | Croston / TSB / ADIDA (statsforecast), evaluate with MAE/WAPE not MAPE |
| Hierarchy must add up (store to region to total) | Forecast at levels, then reconcile (`hierarchicalforecast`, MinTrace) |

Train each candidate on the same folds and write predictions in the long format the
evaluator reads: `unique_id,cutoff,ds,model,yhat[,lo80,hi80,lo95,hi95]`. Example with
statsforecast:

```python
import pandas as pd
from statsforecast import StatsForecast
from statsforecast.models import AutoETS, AutoARIMA

df = pd.read_csv("forecast/data/history.csv", parse_dates=["ds"])
sf = StatsForecast(models=[AutoETS(season_length=7), AutoARIMA(season_length=7)], freq="D", n_jobs=-1)
cv = sf.cross_validation(df=df, h=56, step_size=28, n_windows=6, level=[80, 95])
cv = cv.reset_index() if "unique_id" not in cv.columns else cv

rows = []
for m in ["AutoETS", "AutoARIMA"]:
    part = cv[["unique_id", "cutoff", "ds", m, f"{m}-lo-80", f"{m}-hi-80", f"{m}-lo-95", f"{m}-hi-95"]].copy()
    part.columns = ["unique_id", "cutoff", "ds", "yhat", "lo80", "hi80", "lo95", "hi95"]
    part["model"] = m
    rows.append(part)
pd.concat(rows).to_csv("forecast/preds_stats.csv", index=False)
```

Check that the library's cutoffs equal `forecast/folds.csv` (statsforecast places the last
window at the end of the data, as the bundled script does when `--gap 0`; with a gap, pass
the cutoffs explicitly by trimming the training frame per fold, as in the reference).

Score every candidate against the same actuals:

```bash
python3 scripts/forecast_eval.py score forecast/data/history.csv \
  forecast/preds_baselines.csv forecast/preds_stats.csv forecast/preds_lgbm.csv \
  --season 7 > forecast/backtest_all.md
```

Exit gate: one table with all models and baselines on identical folds.

## Phase 5 - Prediction intervals

Point forecasts alone are not enough for staffing or inventory. For the chosen model:

- [ ] Coverage of the 80% interval in the backtest is close to 80% (say 75-85%) and 95% close
      to 95%. Under-coverage means intervals are too narrow, the most common failure.
- [ ] If coverage is off, calibrate: conformal intervals from backtest residuals per horizon
      step (`mlforecast` `PredictionIntervals`, statsforecast `ConformalIntervals`), or widen
      using the empirical error quantiles the evaluator reports.
- [ ] The planning quantile from Phase 1 is produced and stored (for example `q80`).

## Phase 6 - Choose the model

Choose using the backtest, not intuition:

| Criterion | Rule of thumb |
|---|---|
| Beats best baseline | MASE (or WAPE) lower than the best baseline in most folds, not just on average |
| Stability | Fold-to-fold variance of WAPE not much worse than baseline |
| Bias | Absolute bias small relative to WAPE; persistent bias is fixable and must be explained |
| Coverage | Within the band from Phase 5 |
| Cost | Training time fits the schedule; simpler model wins ties |

If nothing beats seasonal naive by a meaningful margin, ship seasonal naive with calibrated
intervals and say so. That is a legitimate, honest result.

Exit gate: decision recorded in `forecast/MODEL_CHOICE.md` with the backtest table.

## Phase 7 - Productionize

Read `references/production-and-monitoring.md` for the job layout, output table schema and
orchestrator examples. Required pieces:

1. Ingest and validate: pull history, assert no duplicate periods, last period complete,
   row count within expected range; stop the run on failure.
2. Train on the schedule from Phase 1 (retrain cadence can be slower than forecast cadence).
3. Forecast and write to a versioned table: one row per series per target period per run,
   with `run_id`, `cutoff`, `model_name`, `model_version`, `yhat`, interval columns,
   planning quantile, `created_at`. Never overwrite past runs; consumers read the latest run
   through a view.
4. Publish: update the view or push to the planning tool only after validation passes
   (non-negative where required, no nulls, horizon complete, total within a sanity band of
   the previous run).
5. Shadow period: run alongside the existing forecast for at least one full horizon.

## Phase 8 - Monitor accuracy

As actuals arrive, score past forecasts at the lead time the decision uses:

```bash
python3 scripts/forecast_eval.py monitor forecast/data/history.csv forecast/prod_forecasts.csv \
  --lead 7 --last-periods 28 --max-wape 0.18 --min-coverage80 0.70
```

`--lead` counts periods from the forecast's cutoff (last training period) to the target
period, so with a one-period data gap the first forecast period is lead 2. The forecasts
file uses the same long format as backtest predictions (`unique_id,cutoff,ds,model,yhat,lo80,hi80`),
exported from the versioned forecast table.

It computes WAPE, bias and 80% coverage over the most recent scored periods at that lead
and exits 1 when a threshold is breached, so the orchestrator can alert. Set thresholds from
the backtest (for example 1.25 x backtest WAPE). Also alert on: job failures, a forecast run
missing, and input data freshness. Retrain immediately and review the series when a breach
persists for two runs, and record the cause (data issue, structural change, model drift).

## Phase 9 - Proof: fill the report

Fill `templates/report.md` with: framing confirmed by the decision-maker, data audit
adjustments, the fold definitions, the full backtest table (baselines and models, per series
and overall), interval coverage, model choice rationale, pipeline locations and schedule,
shadow-period comparison with the old forecast, and the first monitoring output. Accuracy
claims come only from these backtests and monitoring runs; do not quote expected accuracy
beyond them.

## Pitfalls

- Skipping baselines. Complex models routinely lose to seasonal naive on short, noisy series.
- Random train/test splits or k-fold CV on time series: future leaks into training.
- Features that are not known at forecast time (actual promotions that were decided later,
  same-day weather) inflate backtest accuracy and collapse in production.
- MAPE on series with zeros or small values: undefined or explosive. Use WAPE and MASE.
- Evaluating only one cutoff. One lucky fold is not evidence.
- Training on the last, incomplete period, which looks like a sudden drop.
- Overwriting forecasts in place, so nobody can measure what was forecast at the time.
- Intervals that are never checked; 80% intervals that cover 50% of actuals mislead planners.
- Monitoring at the wrong lead: a 1-day-ahead error says nothing about the 8-week staffing plan.
- Tuning hyperparameters on the same folds used to report accuracy. Hold out the last fold
  for the final comparison, or report that the numbers are optimistic.
- Forecasting at a finer level than the data supports (daily per SKU with mostly zeros) when
  the decision is weekly per category; aggregate first, then disaggregate if needed.
- Planning on the median when under-forecasting is the expensive error; use the agreed quantile.

Hand off: exploratory decomposition and stationarity checks to `$time-series-analysis`;
model-specific depth to `$time-series-forecasting`; scheduling the job to `$airflow-dags` or
`$dagster-pipelines`; data validation in the ingest step to `$data-quality-checks`.
