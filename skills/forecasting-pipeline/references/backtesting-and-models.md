# Backtesting and models

## Data audit

Run these checks per series before any modeling. Record each finding and the treatment.

| Check | How | Typical treatment |
|---|---|---|
| Missing periods | Compare distinct periods with the expected calendar | Fill with 0 only if zero is real (no tickets that day); otherwise interpolate or leave missing and use a model that tolerates gaps |
| Duplicate periods | `group by unique_id, ds having count(*) > 1` | Fix the extraction |
| Incomplete last period | Is the latest period still accumulating? | Drop it from training |
| Outliers / one-off events | Robust z-score on residuals from a seasonal decomposition (`$time-series-analysis`) | Flag with a regressor or replace with the seasonal expectation; keep the original column |
| Level shifts | Visual check plus rolling mean comparison; ask the business what changed | Train after the break or add a step regressor |
| Definition changes | Ask: did counting rules change (new ticket categories, revenue recognition)? | Restate history or start after the change |
| Calendar effects | Holidays, month length, paydays, school terms | Holiday regressors; per-day-of-month effects |
| Leakage | Any feature computed after the target period, or revised later (finance restatements) | Use only data available at forecast time; snapshot drivers as of each cutoff |

A quick decomposition with statsmodels for eyeballing (third-party):

```python
import pandas as pd
from statsmodels.tsa.seasonal import STL

s = pd.read_csv("forecast/data/history.csv", parse_dates=["ds"]).query("unique_id == 'store_a'").set_index("ds")["y"]
res = STL(s, period=7, robust=True).fit()
resid_z = (res.resid - res.resid.median()) / (1.4826 * (res.resid - res.resid.median()).abs().median())
print(resid_z[resid_z.abs() > 4])
```

## Backtest design

Rolling-origin evaluation with an expanding window:

```
history: |=========================================================|
fold 1:  |train=================|gap|test(h)|
fold 2:  |train=========================|gap|test(h)|
fold 3:  |train=================================|gap|test(h)|
fold 4:  |train=========================================|gap|test(h)|
```

- Horizon `h` = production horizon.
- Gap = data latency in periods (actuals for yesterday arrive tomorrow: gap 1).
- Step between cutoffs: usually `h` (non-overlapping tests) or the forecast cadence.
- Number of folds: at least 4-6, and enough that the critical season appears in a test window.
- Sliding (fixed-length) windows instead of expanding are appropriate when old data no longer
  represents the process; test both if unsure.

Every model must use the same cutoffs. `scripts/forecast_eval.py backtest --save-folds`
writes them; the model code reads them:

```python
import pandas as pd

df = pd.read_csv("forecast/data/history.csv", parse_dates=["ds"])
folds = pd.read_csv("forecast/folds.csv", parse_dates=["cutoff", "first_ds", "last_ds"])

preds = []
for (uid, fold), f in folds.groupby(["unique_id", "fold"]):
    row = f.iloc[0]
    train = df[(df.unique_id == uid) & (df.ds <= row.cutoff)]
    target = df[(df.unique_id == uid) & (df.ds >= row.first_ds) & (df.ds <= row.last_ds)]
    yhat, lo80, hi80, lo95, hi95 = fit_and_forecast(train, target.ds)   # your model
    preds.append(pd.DataFrame({"unique_id": uid, "cutoff": row.cutoff.date(), "ds": target.ds.dt.date,
                               "model": "my_model", "yhat": yhat, "lo80": lo80, "hi80": hi80,
                               "lo95": lo95, "hi95": hi95}))
pd.concat(preds).to_csv("forecast/preds_my_model.csv", index=False)
```

This loop is slower than library-native cross-validation but guarantees identical splits
including the gap.

## Metrics: which to use

| Metric | Use | Avoid when |
|---|---|---|
| MASE | Comparing across series of different scale; < 1 beats in-sample seasonal naive | Series with almost no variation (scale near zero) |
| WAPE (sum abs error / sum actuals) | Business-facing aggregate accuracy, robust to zeros | Comparing series where volume differences should not weight results |
| Bias (sum error / sum actuals) | Detect systematic over/under forecasting | |
| RMSE | When large errors are disproportionately costly | Comparing across scales |
| MAPE / sMAPE | Only for strictly positive, not-small series, if stakeholders insist | Zeros or intermittent demand |
| Interval coverage | Are 80% intervals right 80% of the time? | |
| Pinball loss at the planning quantile | When decisions use a quantile (q80 staffing) | |

Report accuracy at the lead time the decision uses (week 6 for a 6-week lead), not only
averaged over the horizon.

## Models

### statsforecast (ETS, ARIMA, MSTL, intermittent)

```python
from statsforecast import StatsForecast
from statsforecast.models import AutoETS, AutoARIMA, MSTL, CrostonOptimized, SeasonalNaive

models = [
    SeasonalNaive(season_length=7),
    AutoETS(season_length=7),
    AutoARIMA(season_length=7),
    MSTL(season_length=[7, 365], trend_forecaster=AutoETS(model="ZZN")),  # daily data with weekly + yearly
]
sf = StatsForecast(models=models, freq="D", n_jobs=-1)
fc = sf.forecast(df=df, h=56, level=[80, 95])
```

For intermittent demand use `CrostonOptimized()`, `TSB(alpha_d=0.2, alpha_p=0.2)` or `ADIDA()`;
they give flat forecasts of the demand rate, which is what inventory decisions need.

### Prophet

```python
from prophet import Prophet

def prophet_forecast(train, future_ds):
    m = Prophet(interval_width=0.80, weekly_seasonality=True, yearly_seasonality=True)
    m.add_country_holidays(country_name="US")
    m.fit(train[["ds", "y"]])
    fc = m.predict(pd.DataFrame({"ds": future_ds}))
    return fc["yhat"].values, fc["yhat_lower"].values, fc["yhat_upper"].values
```

Prophet produces one interval width per fit; fit twice (0.80 and 0.95) or derive the 95%
interval from backtest residuals. Prophet's own `prophet.diagnostics.cross_validation` uses
its own cutoffs; for comparison with other models use the shared folds loop above.

### Gradient boosting with mlforecast + LightGBM

One global model across many series, using lags, rolling statistics and calendar features:

```python
import lightgbm as lgb
from mlforecast import MLForecast
from mlforecast.lag_transforms import RollingMean
from mlforecast.utils import PredictionIntervals

mlf = MLForecast(
    models={"lgbm": lgb.LGBMRegressor(n_estimators=600, learning_rate=0.03, num_leaves=63, verbose=-1)},
    freq="D",
    lags=[7, 14, 28],
    lag_transforms={7: [RollingMean(window_size=7)], 28: [RollingMean(window_size=28)]},
    date_features=["dayofweek", "month"],
)
cv = mlf.cross_validation(
    df=df, h=56, n_windows=6, step_size=28,
    prediction_intervals=PredictionIntervals(n_windows=3, h=56),
    level=[80, 95],
)
```

Lags shorter than the horizon require recursive forecasting (mlforecast does this), which
compounds errors; lags of at least the horizon allow direct forecasting. Known-in-advance
exogenous features (planned promotions, price lists, holidays) are passed via
`X_df` at forecast time; anything not known in advance must not be a feature.

Quantile forecasts directly: train one LightGBM per quantile with `objective="quantile", alpha=0.8`.

### Hierarchies

When forecasts must add up (SKU to category to total), forecast all levels then reconcile,
for example with `hierarchicalforecast` (`HierarchicalReconciliation(reconcilers=[MinTrace(method="mint_shrink")])`).
Evaluate at the level decisions are made.

## Choosing: a worked reading of the comparison table

- Look at MASE overall, then WAPE by fold: a model that wins on average but loses in 2 of 6
  folds is less trustworthy than one that wins consistently by a smaller margin.
- Check bias: a model with lower WAPE but strong negative bias under-forecasts; for staffing
  that may be worse than a slightly less accurate unbiased model.
- Check coverage before trusting intervals.
- Check per-series results: a global model may win overall but lose on the largest series,
  which may matter most.
