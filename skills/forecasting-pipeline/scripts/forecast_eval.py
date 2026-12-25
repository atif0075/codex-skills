#!/usr/bin/env python3
"""Forecast evaluation: baseline backtests, model scoring on identical folds, accuracy monitoring.

Python 3.8+ standard library only. Input series CSV: unique_id,ds,y (column names configurable;
unique_id optional, defaults to a single series). One row per series per period, regular frequency.

Subcommands
  backtest HISTORY   Rolling-origin (expanding window) backtest of baselines: naive, snaive,
                     drift, mean, moving_avg. Empirical 80/95% intervals from in-sample h-step
                     errors. --save-folds writes the cutoffs every other model must reuse;
                     --save-preds writes predictions in the long format `score` reads.
  score HISTORY PREDS [PREDS ...]
                     Score prediction files (unique_id,cutoff,ds,model,yhat[,lo80,hi80,lo95,hi95])
                     against actuals with the same metrics, per model, per fold and per series.
  monitor HISTORY FORECASTS --lead L
                     Score production forecasts at one lead time over the most recent periods;
                     exit 1 when --max-wape / --min-coverage80 / --max-abs-bias is breached.

Metrics: MAE, RMSE, WAPE = sum|e|/sum|y|, bias = sum(yhat-y)/sum|y|, MASE (MAE / in-sample
seasonal-naive MAE of the training data before each cutoff), coverage of 80/95% intervals.
Exit codes: 0 ok, 1 monitor threshold breached, 2 bad input.
"""
import argparse
import csv
import math
import statistics
import sys
from collections import defaultdict
from datetime import datetime

BASELINES = ("naive", "snaive", "drift", "mean", "moving_avg")


def die(msg):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(2)


def norm_ds(v):
    s = str(v).strip().replace("Z", "+00:00")
    try:
        d = datetime.fromisoformat(s.replace(" ", "T", 1) if len(s) > 10 else s)
    except ValueError:
        die(f"cannot parse date {v!r} (use ISO format)")
    return d.date().isoformat() if (d.hour, d.minute, d.second) == (0, 0, 0) else d.isoformat()


def fnum(v, what="value"):
    try:
        return float(str(v).replace(",", ""))
    except (TypeError, ValueError):
        die(f"non-numeric {what}: {v!r}")


def read_history(path, id_col, ds_col, y_col):
    series = defaultdict(dict)
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            r = csv.DictReader(f)
            cols = r.fieldnames or []
            for c in (ds_col, y_col):
                if c not in cols:
                    die(f"{path}: missing column '{c}' (have {cols})")
            for row in r:
                uid = row.get(id_col, "series") if id_col in cols else "series"
                ds = norm_ds(row[ds_col])
                if ds in series[uid]:
                    die(f"duplicate period {ds} for series {uid}")
                series[uid][ds] = fnum(row[y_col], "y")
    except OSError as e:
        die(str(e))
    out = {}
    for uid, d in series.items():
        keys = sorted(d)
        out[uid] = (keys, [d[k] for k in keys])
        gaps = check_regular(keys)
        if gaps:
            print(f"warning: series {uid} has {gaps} irregular gaps; fill true zeros before backtesting",
                  file=sys.stderr)
    return out


def check_regular(keys):
    if len(keys) < 3:
        return 0
    ds = [datetime.fromisoformat(k) for k in keys]
    diffs = [(b - a).total_seconds() for a, b in zip(ds, ds[1:])]
    med = statistics.median(diffs)
    return sum(1 for x in diffs if x > med * 1.5 and not (27 * 86400 <= med <= 31 * 86400 and x <= 31 * 86400))


class Prefix:
    def __init__(self, y):
        self.p = [0.0]
        for v in y:
            self.p.append(self.p[-1] + v)

    def mean(self, a, b):  # mean of y[a:b]
        return (self.p[b] - self.p[a]) / (b - a)


def baseline(method, y, pre, end, k, m, w):
    """Forecast k steps ahead (k>=1) from training y[:end]."""
    last = y[end - 1]
    if method == "naive":
        return last
    if method == "snaive":
        if end < m:
            return last
        return y[end - m + ((k - 1) % m)]
    if method == "drift":
        if end < 2:
            return last
        return last + k * (last - y[0]) / (end - 1)
    if method == "mean":
        return pre.mean(0, end)
    if method == "moving_avg":
        a = max(0, end - w)
        return pre.mean(a, end)
    raise ValueError(method)


def quantile(xs, q):
    if not xs:
        return None
    s = sorted(xs)
    pos = (len(s) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def mase_scale(y, end, m):
    lag = m if end > m + 1 else 1
    diffs = [abs(y[i] - y[i - lag]) for i in range(lag, end)]
    s = sum(diffs) / len(diffs) if diffs else 0.0
    return s if s > 0 else None


def metrics(recs):
    n = len(recs)
    if n == 0:
        return {}
    abs_e = [abs(r["yhat"] - r["y"]) for r in recs]
    sum_y = sum(abs(r["y"]) for r in recs)
    out = {
        "n": n,
        "mae": sum(abs_e) / n,
        "rmse": math.sqrt(sum(e * e for e in abs_e) / n),
        "wape": sum(abs_e) / sum_y if sum_y else float("nan"),
        "bias": sum(r["yhat"] - r["y"] for r in recs) / sum_y if sum_y else float("nan"),
    }
    groups = defaultdict(list)
    for r in recs:
        if r.get("scale"):
            groups[(r["uid"], r["cutoff"])].append(r)
    mases = [statistics.mean(abs(x["yhat"] - x["y"]) for x in g) / g[0]["scale"] for g in groups.values()]
    out["mase"] = statistics.mean(mases) if mases else float("nan")
    for lvl in ("80", "95"):
        inside = [r for r in recs if r.get("lo" + lvl) is not None and r.get("hi" + lvl) is not None]
        out["cov" + lvl] = (sum(1 for r in inside if r["lo" + lvl] <= r["y"] <= r["hi" + lvl]) / len(inside)
                            if inside else None)
    return out


def fmt_table(rows_by_model, title):
    lines = [f"## {title}", "", "| Model | n | MAE | RMSE | WAPE | Bias | MASE | Cov80 | Cov95 |",
             "|---|---|---|---|---|---|---|---|---|"]
    ranked = sorted(rows_by_model.items(), key=lambda kv: (math.isnan(kv[1]["mase"]), kv[1]["mase"], kv[1]["wape"]))
    for model, m in ranked:
        c80 = f"{m['cov80']:.1%}" if m.get("cov80") is not None else ""
        c95 = f"{m['cov95']:.1%}" if m.get("cov95") is not None else ""
        lines.append(f"| {model} | {m['n']} | {m['mae']:.3f} | {m['rmse']:.3f} | {m['wape']:.2%} | "
                     f"{m['bias']:+.2%} | {m['mase']:.3f} | {c80} | {c95} |")
    return lines


def report(recs, header):
    by_model = defaultdict(list)
    for r in recs:
        by_model[r["model"]].append(r)
    out = header + [""] + fmt_table({k: metrics(v) for k, v in by_model.items()}, "Overall (all series, all folds)")
    # per fold WAPE for stability
    folds = sorted({r["cutoff"] for r in recs})
    out += ["", "## WAPE by fold (cutoff)", "", "| Model | " + " | ".join(folds) + " |",
            "|---|" + "---|" * len(folds)]
    for model in sorted(by_model):
        cells = []
        for c in folds:
            m = metrics([r for r in by_model[model] if r["cutoff"] == c])
            cells.append(f"{m['wape']:.2%}" if m else "")
        out.append(f"| {model} | " + " | ".join(cells) + " |")
    uids = sorted({r["uid"] for r in recs})
    if 1 < len(uids) <= 50:
        out += ["", "## MASE by series", "", "| Series | " + " | ".join(sorted(by_model)) + " | best |",
                "|---|" + "---|" * (len(by_model) + 1)]
        for u in uids:
            vals = {mo: metrics([r for r in by_model[mo] if r["uid"] == u]).get("mase", float("nan"))
                    for mo in sorted(by_model)}
            finite = {k: v for k, v in vals.items() if not math.isnan(v)}
            best = min(finite, key=finite.get) if finite else ""
            out.append(f"| {u} | " + " | ".join(f"{v:.3f}" for v in vals.values()) + f" | {best} |")
    elif len(uids) > 50:
        out += ["", f"{len(uids)} series: per-series table omitted; use --format csv on score output if needed."]
    return out


def cmd_backtest(a):
    hist = read_history(a.history, a.id_col, a.ds_col, a.y_col)
    m, H, g, w = a.season, a.horizon, a.gap, a.ma_window or a.season
    recs, folds = [], []
    for uid, (keys, y) in sorted(hist.items()):
        n = len(y)
        pre = Prefix(y)
        last_cut = n - 1 - g - H  # index of last training point in the last fold
        cuts = [last_cut - i * a.step for i in range(a.windows)][::-1]
        cuts = [c for c in cuts if c + 1 >= max(2 * m, 3)]
        if not cuts:
            print(f"warning: series {uid} too short for this design (n={n}); skipped", file=sys.stderr)
            continue
        for fi, c in enumerate(cuts):
            end = c + 1
            scale = mase_scale(y, end, m)
            folds.append({"unique_id": uid, "fold": fi + 1, "cutoff": keys[c],
                          "first_ds": keys[c + g + 1], "last_ds": keys[c + g + H]})
            for method in BASELINES:
                # empirical h-step errors from in-sample origins (calibration)
                errs = defaultdict(list)
                lo_origin = max(max(m, 2), end - a.calib - g - H)
                for o in range(lo_origin, end):
                    for k in range(g + 1, g + H + 1):
                        t = o + k - 1
                        if t >= end:
                            break
                        errs[k].append(y[t] - baseline(method, y, pre, o, k, m, w))
                for h in range(1, H + 1):
                    k = g + h
                    t = c + k
                    yhat = baseline(method, y, pre, end, k, m, w)
                    e = errs.get(k, [])
                    rec = {"uid": uid, "cutoff": keys[c], "ds": keys[t], "model": method, "y": y[t],
                           "yhat": yhat, "scale": scale}
                    if len(e) >= 10:
                        rec.update(lo80=yhat + quantile(e, 0.10), hi80=yhat + quantile(e, 0.90),
                                   lo95=yhat + quantile(e, 0.025), hi95=yhat + quantile(e, 0.975))
                    recs.append(rec)
    if not recs:
        die("no series long enough for the requested design")
    if a.save_folds:
        with open(a.save_folds, "w", newline="", encoding="utf-8") as f:
            wr = csv.DictWriter(f, fieldnames=["unique_id", "fold", "cutoff", "first_ds", "last_ds"])
            wr.writeheader()
            wr.writerows(folds)
    if a.save_preds:
        with open(a.save_preds, "w", newline="", encoding="utf-8") as f:
            wr = csv.writer(f)
            wr.writerow(["unique_id", "cutoff", "ds", "model", "yhat", "lo80", "hi80", "lo95", "hi95"])
            for r in recs:
                wr.writerow([r["uid"], r["cutoff"], r["ds"], r["model"], round(r["yhat"], 6)] +
                            [("" if r.get(c) is None else round(r[c], 6)) for c in ("lo80", "hi80", "lo95", "hi95")])
    header = ["# Baseline backtest", "",
              f"Series: {len({r['uid'] for r in recs})}  Folds: {a.windows} every {a.step} periods  "
              f"Horizon: {H}  Gap: {g}  Season: {m}  Moving-average window: {w}  Calibration origins: {a.calib}",
              "", "Rolling origin, expanding window. Intervals: empirical quantiles of in-sample h-step errors.",
              "Lower MASE is better; MASE < 1 beats in-sample seasonal naive."]
    print("\n".join(report(recs, header)))
    return 0


def load_preds(paths):
    rows = []
    for p in paths:
        try:
            with open(p, newline="", encoding="utf-8-sig") as f:
                r = csv.DictReader(f)
                need = {"cutoff", "ds", "model", "yhat"}
                if not need <= set(r.fieldnames or []):
                    die(f"{p}: needs columns unique_id,cutoff,ds,model,yhat[,lo80,hi80,lo95,hi95]")
                for row in r:
                    rows.append(row)
        except OSError as e:
            die(str(e))
    return rows


def opt(row, c):
    v = (row.get(c) or "").strip()
    return float(v) if v else None


def cmd_score(a):
    hist = read_history(a.history, a.id_col, a.ds_col, a.y_col)
    idx = {uid: ({k: i for i, k in enumerate(keys)}, y) for uid, (keys, y) in hist.items()}
    recs, missing = [], 0
    for row in load_preds(a.preds):
        uid = row.get("unique_id") or "series"
        if uid not in idx:
            missing += 1
            continue
        pos, y = idx[uid]
        ds, cut = norm_ds(row["ds"]), norm_ds(row["cutoff"])
        if ds not in pos or cut not in pos:
            missing += 1
            continue
        end = pos[cut] + 1
        recs.append({"uid": uid, "cutoff": cut, "ds": ds, "model": row["model"], "y": y[pos[ds]],
                     "yhat": float(row["yhat"]), "scale": mase_scale(y, end, a.season),
                     "lo80": opt(row, "lo80"), "hi80": opt(row, "hi80"),
                     "lo95": opt(row, "lo95"), "hi95": opt(row, "hi95")})
    if not recs:
        die("no prediction rows matched the history (check unique_id, ds, cutoff formats)")
    models = sorted({r["model"] for r in recs})
    keyset = {m: {(r["uid"], r["cutoff"], r["ds"]) for r in recs if r["model"] == m} for m in models}
    common = set.intersection(*keyset.values())
    header = ["# Model comparison on shared folds", "",
              f"Prediction rows scored: {len(recs)}  Unmatched rows: {missing}  Models: {', '.join(models)}"]
    if any(len(v) != len(common) for v in keyset.values()):
        header.append(f"Warning: models cover different (series, cutoff, ds) sets; restricting to the "
                      f"{len(common)} points all models share.")
        recs = [r for r in recs if (r["uid"], r["cutoff"], r["ds"]) in common]
    print("\n".join(report(recs, header)))
    return 0


def cmd_monitor(a):
    hist = read_history(a.history, a.id_col, a.ds_col, a.y_col)
    idx = {uid: ({k: i for i, k in enumerate(keys)}, keys, y) for uid, (keys, y) in hist.items()}
    recs = []
    for row in load_preds([a.forecasts]):
        uid = row.get("unique_id") or "series"
        if uid not in idx:
            continue
        pos, keys, y = idx[uid]
        ds, cut = norm_ds(row["ds"]), norm_ds(row["cutoff"])
        if ds not in pos or cut not in pos:
            continue
        if pos[ds] - pos[cut] != a.lead:
            continue
        if pos[ds] < len(keys) - a.last_periods:
            continue
        recs.append({"uid": uid, "cutoff": cut, "ds": ds, "model": row["model"], "y": y[pos[ds]],
                     "yhat": float(row["yhat"]), "scale": None,
                     "lo80": opt(row, "lo80"), "hi80": opt(row, "hi80"), "lo95": None, "hi95": None})
    if not recs:
        die(f"no forecasts at lead {a.lead} with actuals in the last {a.last_periods} periods")
    m = metrics(recs)
    breaches = []
    if a.max_wape is not None and m["wape"] > a.max_wape:
        breaches.append(f"WAPE {m['wape']:.2%} > {a.max_wape:.2%}")
    if a.min_coverage80 is not None and m.get("cov80") is not None and m["cov80"] < a.min_coverage80:
        breaches.append(f"80% coverage {m['cov80']:.1%} < {a.min_coverage80:.1%}")
    if a.max_abs_bias is not None and abs(m["bias"]) > a.max_abs_bias:
        breaches.append(f"|bias| {abs(m['bias']):.2%} > {a.max_abs_bias:.2%}")
    cov = f"{m['cov80']:.1%}" if m.get("cov80") is not None else "n/a"
    print(f"# Forecast accuracy monitor (lead {a.lead}, last {a.last_periods} periods)")
    print(f"points: {m['n']}  WAPE: {m['wape']:.2%}  bias: {m['bias']:+.2%}  MAE: {m['mae']:.3f}  cov80: {cov}")
    print("result:", "BREACH - " + "; ".join(breaches) if breaches else "OK")
    return 1 if breaches else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--id-col", default="unique_id")
    ap.add_argument("--ds-col", default="ds")
    ap.add_argument("--y-col", default="y")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("backtest", help="baseline backtest on rolling-origin folds")
    b.add_argument("history")
    b.add_argument("--horizon", type=int, required=True)
    b.add_argument("--season", type=int, default=1, help="season length in periods (7 daily-weekly, 12 monthly-yearly, 52 weekly-yearly)")
    b.add_argument("--windows", type=int, default=5, help="number of cutoffs")
    b.add_argument("--step", type=int, help="periods between cutoffs (default: horizon)")
    b.add_argument("--gap", type=int, default=0, help="periods between cutoff and first forecast period (data latency)")
    b.add_argument("--ma-window", type=int, help="moving average window (default: season)")
    b.add_argument("--calib", type=int, default=150, help="in-sample origins used for interval errors")
    b.add_argument("--save-folds")
    b.add_argument("--save-preds")
    s = sub.add_parser("score", help="score prediction files against history")
    s.add_argument("history")
    s.add_argument("preds", nargs="+")
    s.add_argument("--season", type=int, default=1)
    mo = sub.add_parser("monitor", help="score production forecasts at a lead time; exit 1 on breach")
    mo.add_argument("history")
    mo.add_argument("forecasts")
    mo.add_argument("--lead", type=int, required=True, help="periods between cutoff and target period")
    mo.add_argument("--last-periods", type=int, default=28)
    mo.add_argument("--max-wape", type=float)
    mo.add_argument("--min-coverage80", type=float)
    mo.add_argument("--max-abs-bias", type=float)
    a = ap.parse_args()
    if a.cmd == "backtest":
        if a.horizon < 1 or a.windows < 1 or a.season < 1 or a.gap < 0:
            die("horizon, windows, season must be >= 1 and gap >= 0")
        a.step = a.step or a.horizon
        return cmd_backtest(a)
    if a.cmd == "score":
        return cmd_score(a)
    return cmd_monitor(a)


if __name__ == "__main__":
    sys.exit(main())
