"""Cheap experiments on the forecast's bias: python -m fi_power_weather.experiments

Every experiment changes one thing in the main model with forecast inputs (gradient boosting
predicting the change from the last known level, the corrected temperature forecast and
Fingrid's wind forecast; trained on observed temperature) and is scored on the same hours,
refitted monthly like the main models. Fingrid's wind forecast may
only be published at gate closure in summer, so the model is realistic for a forecast made then,
not at noon. Results go to results/bias_experiments.csv (not results.json).

- predict the level: learn consumption itself instead of the change from cons_24h_lag48 (the
  earlier model, which is pulled toward older, lower years);
- no day-of-year: drop the seasonal inputs;
- holiday lags: flags saying whether the hour 48 h or 168 h earlier was a holiday, since a
  holiday distorts those lags;
- heating degree base: 13 C (the heating curve's breakpoint) or several bases at once, instead
  of 17 C;
- station count: drop temperature hours with fewer than 80 stations south of 64 N. Only 33
  hours qualify, none in the test periods, so this mostly measures noise.
"""
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from fi_power_weather import data, forecast

BASE_TEMP, WIND = "forecast", "forecast"
EXTRA_HDD_BASES_C = (5.0, 13.0)
DOY = ["doy_sin", "doy_cos"]


def _num(add=(), drop=()):
    return [c for c in forecast.numeric("actual", WIND) if c not in drop] + list(add)


EXPERIMENTS = {  # name: (numeric inputs, predict the change)
    "baseline": (_num(), True),
    "predict the level": (_num(), False),
    "no day-of-year": (_num(drop=DOY), True),
    "holiday lags": (_num(add=["lag168_holiday", "lag48_holiday"]), True),
    "heating degree base 13 °C": (_num(add=["hdd13"], drop=["hdd"]), True),
    "heating degree bases 5, 13 and 17 °C": (_num(add=["hdd5", "hdd13"]), True),
}
README_LABELS = {  # experiment: its row label in the docs/forecast.md table
    "baseline": "the model in the table above (temperature forecast + wind forecast)",
    "predict the level": "**predict the level instead of the change** (the earlier model)",
    "no day-of-year": "no day-of-year inputs",
    "holiday lags": "flags for a holiday 48 h and 168 h earlier",
    "heating degree base 13 °C": "heating degrees from 13 °C instead of 17 °C",
    "heating degree bases 5, 13 and 17 °C": "heating degrees from 5, 13 and 17 °C",
    "at least 80 stations": "drop temperature hours with fewer than 80 stations"}
MIN_STATIONS = 80
SEEDS = (1, 2, 3)


def features(df, temp):
    """forecast.features plus the experiment-only inputs: holiday flags for the lagged hours and
    heating degrees from other bases."""
    X = forecast.features(df, temp)
    X["lag168_holiday"], X["lag48_holiday"] = X["holiday"].shift(168), X["holiday"].shift(48)
    for base in EXTRA_HDD_BASES_C:
        X[f"hdd{base:g}"] = (base - X["temp"]).clip(lower=0)
    return X


def _gbm(num, seed=0):
    return HistGradientBoostingRegressor(max_iter=400, learning_rate=0.05, random_state=seed,
                                         categorical_features=[len(num), len(num) + 1])


def fit_predict(train_x, test_x, num, relative, seed=0):
    """Monthly refit as in forecast._fit_predict; with relative=True the model learns
    target - cons_24h_lag48 and the level is added back to its prediction."""
    cols = num + forecast.CAT
    preds = []
    for chunk in forecast._chunks(test_x, True):
        first_day = chunk.index.tz_convert(forecast.TZ)[0].strftime("%Y-%m-%d")
        train = forecast._period(train_x, forecast.TRAIN[0], forecast.train_cutoff(first_day),
                                 cols + ["target", "cons_24h_lag48"])
        y = train["target"] - train["cons_24h_lag48"] if relative else train["target"]
        tr, te = (forecast.relative(train), forecast.relative(chunk)) if relative else (train, chunk)
        m = _gbm(num, seed).fit(tr[cols], y)
        p = m.predict(te[cols]) + (chunk["cons_24h_lag48"].to_numpy() if relative else 0)
        preds.append(pd.Series(p, index=chunk.index))
    return pd.concat(preds)


def run(df, experiments=EXPERIMENTS, min_stations=None, seed=0):
    """Scores per experiment and test period; min_stations, a Series of station counts,
    adds a run with temperature hours below MIN_STATIONS set to missing. seed sets the
    random validation split gradient boosting uses for early stopping."""
    runs = {name: (df, num, rel) for name, (num, rel) in experiments.items()}
    if min_stations is not None:
        few = min_stations.reindex(df.index) < MIN_STATIONS
        runs[f"at least {MIN_STATIONS} stations"] = (df.assign(temp_south_c=df.temp_south_c.mask(few)), *experiments["baseline"])
    feats = {name: (features(d, "actual"), features(d, BASE_TEMP)) for name, (d, _, _) in runs.items()}
    rows = []
    for period, (s, e) in forecast.TESTS.items():
        ok = None
        for name, (_, num, _) in runs.items():
            idx = forecast._period(feats[name][1], s, e, num + forecast.CAT + ["target"]).index
            ok = idx if ok is None else ok.intersection(idx)
        for name, (_, num, rel) in runs.items():
            train_x, test_x = feats[name]
            yhat = fit_predict(train_x, test_x.loc[ok], num, rel, seed)
            rows.append({"period": period, "experiment": name, "seed": seed, **forecast.metrics(test_x.loc[ok, "target"], yhat)})
    return pd.DataFrame(rows)


def main():
    df = data.hourly()
    n = pd.read_csv(data.DERIVED / "fmi_hourly_temperature.csv.gz", usecols=["ts_utc", "n_south"])
    n = n.set_index(pd.to_datetime(n.ts_utc, utc=True)).n_south
    # Other seeds for the main comparisons show how much of a difference is noise.
    again = {k: EXPERIMENTS[k] for k in ("baseline", "predict the level", "holiday lags")}
    scores = pd.concat([run(df, min_stations=n)] + [run(df, again, min_stations=n, seed=s) for s in SEEDS]).round(2)
    Path("results").mkdir(exist_ok=True)
    scores.to_csv("results/bias_experiments.csv", index=False)
    print(scores.to_string())


if __name__ == "__main__":
    np.seterr(all="ignore")
    main()
