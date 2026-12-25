# Production pipeline and monitoring

## Job layout

```
forecast/
  pipeline/
    ingest.py        # pull history from the warehouse, write history snapshot (parquet/csv) with run_id
    validate.py      # assertions on the snapshot; non-zero exit stops the run
    train.py         # fit chosen model on data up to cutoff; save model artifact + params
    predict.py       # produce horizon forecasts with intervals and planning quantile
    publish.py       # write to the versioned table; update the "latest" view after checks
    monitor.py       # score past forecasts vs new actuals (wraps scripts/forecast_eval.py monitor)
  config.yaml        # horizon, season, gap, model params, thresholds, planning quantile
```

Each step reads its inputs from the previous step's outputs keyed by `run_id`, so a failed
run can be resumed or rerun without side effects.

## Validation in the ingest step

```python
import pandas as pd

def validate(df: pd.DataFrame, expected_last_ds: pd.Timestamp, min_rows: int) -> None:
    assert not df.duplicated(["unique_id", "ds"]).any(), "duplicate periods"
    assert df["y"].notna().all(), "null targets"
    assert (df.groupby("unique_id")["ds"].max() >= expected_last_ds).all(), "a series is behind"
    assert len(df) >= min_rows, f"too few rows: {len(df)}"
    assert (df["y"] >= 0).all(), "negative values in a non-negative target"
```

`expected_last_ds` = today minus the data latency gap. If the check fails, alert and do
not publish; the previous forecast stays current.

## Output table

```sql
create table if not exists forecasting.forecasts (
  run_id          varchar      not null,   -- e.g. 2026-11-02T06:00:00Z_tickets
  created_at      timestamp    not null,
  target_name     varchar      not null,   -- tickets, revenue, demand_units
  unique_id       varchar      not null,
  cutoff          date         not null,   -- last period of training data
  ds              date         not null,   -- period being forecast
  lead            integer      not null,   -- periods between cutoff and ds
  model_name      varchar      not null,
  model_version   varchar      not null,   -- git sha or artifact version
  yhat            double precision not null,
  lo80            double precision,
  hi80            double precision,
  lo95            double precision,
  hi95            double precision,
  q_plan          double precision,        -- planning quantile, e.g. q80
  primary key (run_id, unique_id, ds)
);

create or replace view forecasting.forecasts_latest as
select f.*
from forecasting.forecasts f
join (
  select target_name, max(run_id) as run_id
  from forecasting.forecasts
  group by target_name
) l on f.target_name = l.target_name and f.run_id = l.run_id;
```

Never update rows; append runs. Monitoring needs what was forecast at the time.

Export for the monitor (long format the evaluator reads):

```sql
select unique_id, cutoff, ds, model_name as model, yhat, lo80, hi80
from forecasting.forecasts
where target_name = 'tickets' and ds >= current_date - 90;
```

## Publish checks

Before updating the latest view or pushing to a planning tool:

| Check | Rule |
|---|---|
| Complete horizon | Every series has exactly `h` rows |
| No nulls / negatives | Where the target is non-negative, clip intervals at 0 and assert yhat >= 0 |
| Intervals ordered | lo95 <= lo80 <= yhat <= hi80 <= hi95 |
| Sanity vs previous run | Sum over the overlapping periods within, say, +-25% of the previous run; otherwise hold and alert a human |
| Model version recorded | `model_version` matches the deployed artifact |

## Scheduling examples

Airflow (TaskFlow API, Airflow 2.x/3.x):

```python
from datetime import datetime
from airflow.decorators import dag, task

@dag(schedule="0 6 * * MON", start_date=datetime(2026, 1, 5), catchup=False, tags=["forecasting"])
def tickets_forecast():
    @task
    def ingest() -> str: ...
    @task
    def validate(run_id: str) -> str: ...
    @task
    def train(run_id: str) -> str: ...
    @task
    def predict(run_id: str) -> str: ...
    @task
    def publish(run_id: str) -> None: ...
    publish(predict(train(validate(ingest()))))

tickets_forecast()
```

Cron with a single entry point works too:
`0 6 * * 1 cd /srv/forecast && .venv/bin/python -m pipeline.run --target tickets >> logs/run.log 2>&1`.
`$airflow-dags` and `$dagster-pipelines` cover orchestrator specifics.

## Retraining cadence

| Situation | Cadence |
|---|---|
| Stable process, statistical models (ETS/ARIMA) | Refit every run; they are cheap and adapt automatically |
| Global ML model | Retrain weekly or monthly; refresh features every run |
| After a monitored breach persists 2 runs | Retrain now and review data |
| After a known structural change (pricing, product launch) | Retrain with a regressor or restricted history; rerun the backtest |

Every retrain of a global model reruns the backtest on the latest folds and compares with
the currently deployed version; deploy only if it is not worse beyond a tolerance.

## Monitoring

Run after actuals for a period are final:

```bash
python3 scripts/forecast_eval.py monitor history.csv prod_forecasts.csv \
  --lead 14 --last-periods 28 --max-wape 0.20 --min-coverage80 0.70 --max-abs-bias 0.08
```

Thresholds from the backtest: for example max WAPE = 1.25 x backtest WAPE at that lead,
min coverage80 = 0.70, max absolute bias = 2 x backtest bias or a business tolerance.

Also monitor:

- Run health: a forecast run exists for every scheduled slot (`select max(created_at)`).
- Input freshness: last actual period loaded vs expected.
- Drift signals: rolling mean of actuals vs training mean, share of zeros, new series appearing
  without history (cold start needs a fallback, such as a category-level forecast scaled down).

Write each monitoring result to a table (`forecasting.accuracy_log`: run date, lead, wape,
bias, coverage, breach flag) so accuracy over time is visible on the same dashboard as the
forecast.

## Shadow period

Run the new pipeline alongside the existing forecast (spreadsheet or old model) for at least
one full horizon. Score both with `forecast_eval.py score` on the same periods (put the old
forecast in the long format with its own model name). Switch only when the new forecast is
at least as accurate at the decision lead time and the decision-maker agrees.
