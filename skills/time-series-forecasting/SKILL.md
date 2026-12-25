---
name: time-series-forecasting
description: Builds and backtests forecasts with Nixtla statsforecast (AutoETS, AutoARIMA, seasonal naive), mlforecast with LightGBM lags, and Prophet - long-format data prep, rolling-origin cross-validation, MASE, sMAPE and WAPE scoring against naive baselines, prediction intervals, hierarchical and intermittent demand, and exogenous regressors. Use when asked to forecast sales, demand, traffic or capacity, compare forecasting models, backtest a forecast, explain why a forecast is off, or produce prediction intervals.
license: MIT
---

# Time-series forecasting

Done well means: every model is judged by rolling-origin backtests against a seasonal naive
baseline on the horizon the business uses, the reported error is scale-free (MASE or WAPE),
and the forecast ships with calibrated prediction intervals, not just a line.

## Frame the problem first

| Question | Why it matters |
|---|---|
| Horizon `h` and frequency (daily, weekly) | Backtest windows and lags depend on it |
| Decision the forecast drives (staffing, inventory, budget) | Picks the loss: over- vs under-forecast cost, quantiles |
| How many series, how long, how sparse | 1-10 long series vs 10k short or intermittent ones need different tools |
| Known future inputs (price, promotions, holidays) | Only usable as regressors if known at forecast time |
| Data cutoff and latency | Last complete period; partial current week must be dropped |

Read `AGENTS.md`, the data source and any existing forecast code. Check the series for
gaps, duplicates and timezone issues (`$time-series-analysis` covers exploratory work).

## Data format

Use long format: one row per series per timestamp.

```python
import pandas as pd

df = (raw.rename(columns={"store_sku": "unique_id", "date": "ds", "units": "y"})
         [["unique_id", "ds", "y"]])
df["ds"] = pd.to_datetime(df["ds"])
# make every series regular: missing days are zero sales, not absent rows
full = (df.set_index("ds").groupby("unique_id")["y"]
          .resample("D").sum().reset_index())
```

Decide explicitly whether a missing period means zero (sales) or unknown (sensor); fill
zeros only for the first.

## Model ladder

| Step | Model | Use when |
|---|---|---|
| 0 | `Naive`, `SeasonalNaive(season_length=7)` | Always: the baseline every model must beat |
| 1 | `AutoETS`, `AutoARIMA`, `AutoTheta` (statsforecast) | Few to thousands of regular series; fast and strong |
| 2 | `CrostonOptimized`, `ADIDA`, `IMAPA` | Intermittent demand (many zeros) |
| 3 | `mlforecast` with LightGBM + lags, date features, exogenous vars | Many related series, promotions/prices matter |
| 4 | Prophet | Strong yearly/weekly seasonality with holidays, analyst-friendly components; rarely the most accurate |
| 5 | Neural / foundation models (neuralforecast, TimeGPT-style APIs) | Only after 1-3 are tuned and the gain is backtested |

Install with `pip install statsforecast mlforecast lightgbm utilsforecast` (network
required; ask in a sandbox). Foundation-model APIs send data to a third party: confirm
with the user before using one.

## Backtest with statsforecast

```python
from statsforecast import StatsForecast
from statsforecast.models import AutoETS, AutoARIMA, AutoTheta, SeasonalNaive

h = 28
sf = StatsForecast(
    models=[SeasonalNaive(season_length=7), AutoETS(season_length=7),
            AutoARIMA(season_length=7), AutoTheta(season_length=7)],
    freq="D", n_jobs=-1,
)
cv = sf.cross_validation(df=full, h=h, step_size=7, n_windows=6, level=[80, 95])
# columns: unique_id, ds, cutoff, y, SeasonalNaive, AutoETS, ..., AutoETS-lo-80, ...
```

Score per model with scale-free metrics (bundled script, stdlib only):

```bash
python3 scripts/backtest_metrics.py cv.csv --season 7 \
  --models SeasonalNaive,AutoETS,AutoARIMA,AutoTheta --train train.csv
```

It prints MAE, RMSE, WAPE, sMAPE, bias and (with `--train`) MASE per model, and the
empirical coverage of any `-lo-XX`/`-hi-XX` interval columns. Export with
`cv.to_csv("cv.csv", index=False)` and `full.to_csv("train.csv", index=False)`.

## Metrics: which and why

| Metric | Use | Avoid when |
|---|---|---|
| MASE (vs seasonal naive in-sample) | Default model comparison across series; < 1 beats naive | Series with almost no history |
| WAPE = sum abs error / sum actuals | Business reporting on volumes | Series with total near zero |
| sMAPE | Comparisons with published benchmarks | Values near zero (unstable) |
| Bias = mean(forecast - actual) | Systematic over/under-forecast | - |
| Pinball loss / interval coverage | Quantile or interval forecasts | - |

Never use MAPE on series containing zeros. Aggregate per-series errors weighted by volume
when the business cares about volume.

## ML approach with mlforecast

```python
import lightgbm as lgb
from mlforecast import MLForecast
from mlforecast.lag_transforms import RollingMean

mlf = MLForecast(
    models={"lgbm": lgb.LGBMRegressor(n_estimators=500, learning_rate=0.05, verbose=-1)},
    freq="D",
    lags=[7, 14, 28],
    lag_transforms={7: [RollingMean(window_size=7)], 28: [RollingMean(window_size=28)]},
    date_features=["dayofweek", "month"],
)
cv_ml = mlf.cross_validation(df=full, h=28, n_windows=6, step_size=7)
```

- Lags shorter than the horizon need recursive prediction; mlforecast handles it, but
  errors compound. Lags of at least `h` avoid that at some accuracy cost.
- Exogenous columns in `df` must also be provided for the future via `X_df` at predict time;
  if a value is not known in advance (weather actuals), it cannot be a feature.

## Prophet in brief

```python
from prophet import Prophet
m = Prophet(interval_width=0.9, weekly_seasonality=True, yearly_seasonality=True)
m.add_country_holidays(country_name="US")
m.fit(series[["ds", "y"]])
fc = m.predict(m.make_future_dataframe(periods=28))
```

Backtest it with `prophet.diagnostics.cross_validation(m, initial="730 days", period="28 days", horizon="28 days")`
and compare to the same naive baseline before adopting it.

## Gotchas

- Random K-fold on time series leaks the future. Only rolling-origin splits.
- Partial last period (current week to date) looks like a crash; drop it.
- Structural breaks (COVID, a pricing change, a new channel) make older data misleading;
  test shorter training windows or a break indicator.
- Forecasting the sum of many series: reconcile hierarchy (`hierarchicalforecast`) rather
  than forecasting the total and each child independently.
- Log transform for multiplicative growth must be inverted with bias care; forecast
  medians, not means, come back from `exp`.
- Interval coverage well below nominal (80% interval covering 60%) means intervals are
  too narrow; use conformal intervals or widen before decisions rely on them.

## Report template

```markdown
**Series:** 1,240 store-SKU daily series, 2023-01-01 to 2026-09-30 | **Horizon:** 28 days
**Backtest:** 6 rolling windows, step 7 days
| Model | MASE | WAPE | Bias | 80% coverage |
|---|---|---|---|---|
| SeasonalNaive | 1.00 | 31.2% | +0.4 | 74% |
| AutoETS | 0.86 | 27.0% | -1.1 | 79% |
| LightGBM (mlforecast) | 0.79 | 24.6% | +0.6 | n/a |
**Chosen:** LightGBM point forecast + conformal 80/95% intervals
**Caveats:** 112 intermittent series use CrostonOptimized; promo calendar needed 4 weeks ahead
```
