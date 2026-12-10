"""Day-ahead forecast of Finland's hourly electricity consumption.

The forecast for day D is made at 12:00 Finnish time on day D-1, an hour before
the day-ahead auction closes (12:00 CET = 13:00 Finnish time), for all 24 hours
of D. Every input must be known then: consumption only from 48 hours or more
before the target hour, and weather either from a forecast or, here, from two
stand-ins:

- ``actual``: the observed temperature of the target hour, a perfect forecast. It is a
  reference, not a bound: a biased real forecast can score better by chance.
- ``naive``: the temperature 48 h earlier, a forecast anyone has at noon D-1.
- ``none``: no temperature input at all.
- ``forecast``: the archived ECMWF forecast made about two days before the hour (see
  fetch_weather_forecast), a mean over 14 towns, corrected toward the station mean with
  the forecast's own error over the previous 30 days at the same hour, ending 48 h before
  the hour, so only observations known at noon on D-1 are used (``station_correction``).
  Every run it uses was out before noon on D-1.
- ``forecast_raw``: the same forecast without the correction.
- ``forecast_day1``: the corrected forecast made about one day before the hour. For most
  hours of D that comes from runs made after noon on D-1, so it is optimistic.

The model is trained on observed temperature and given a forecast only when predicting:
the forecast archive starts in December 2024, too late to train on.

Wind can be added as Fingrid's own day-ahead wind power forecast (dataset 246).
Fingrid says it is made at 12:00 EET on D-1: 12:00 Finnish time in winter and,
if EET is meant literally, 13:00 in summer, the moment the auction closes. Either
way it exists before the auction, so it is a usable input for a forecast made at
gate closure, though in summer not for one made at 12:00. ``observed wind`` (the
measured output of the hour) is the perfect-wind upper bound. The model is
compared with Fingrid's day-ahead consumption forecast (dataset 165), published
on the same schedule and made with real weather forecasts.

The models predict the change from the last known level: consumption minus the mean of the
24 hours ending 48 h before the hour (``cons_24h_lag48``), with the lags relative to that mean
too (``relative``). That level is added back to the prediction. A model that predicts the level
itself is pulled toward older, lower years and under-forecasts by about twice as much (see the
experiments module).

Models are retrained at the start of every test month on everything known when
the first forecast of that month is made (see ``train_cutoff``).
"""
import holidays
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

TZ = "Europe/Helsinki"
TRAIN = ("2017-01-01", "2024-12-31")
TESTS = {"2025": ("2025-01-01", "2025-12-31"), "2026 Jan-Nov": ("2026-01-01", "2026-11-30")}
HDD_BASE_C = 17.0


def check_hourly_index(index):
    """Raise unless index is a tz-aware UTC DatetimeIndex with one row per hour and no gaps.

    The features use shift() and rolling() on rows, so a row must be exactly one hour."""
    if not isinstance(index, pd.DatetimeIndex) or index.tz is None or str(index.tz) != "UTC":
        raise ValueError("index must be a tz-aware UTC DatetimeIndex")
    if len(index) > 1 and not (index.to_series().diff().iloc[1:] == pd.Timedelta(hours=1)).all():
        raise ValueError("index must be continuous hourly (no gaps, duplicates or other steps); reindex first")


TEMP_COLS = ["temp", "hdd", "temp_24h_lag48"]
TEMP_FORECASTS = {  # stand-in: (forecast column, corrected toward the station mean)
    "forecast": ("om_temp_day2_c", True), "forecast_raw": ("om_temp_day2_c", False), "forecast_day1": ("om_temp_day1_c", True)}
CORRECTION_DAYS = 30


def station_correction(df, src):
    """Mean of (station mean - forecast) at the same UTC hour of day over the CORRECTION_DAYS
    days ending 48 h before each hour: known at noon on D-1 for every hour of D."""
    err = (df["temp_south_c"] - df[src]).shift(48)
    return err.groupby(err.index.hour).transform(lambda g: g.rolling(CORRECTION_DAYS, min_periods=10).mean())
WIND_COLS = {"forecast": ("wind_fc", "wind_forecast_mw"), "observed": ("wind_obs", "wind_mw")}
VARIANTS = {  # name: (temperature stand-in, wind input: None, "forecast" or "observed")
    "no temperature": ("none", None),
    "naive temperature": ("naive", None),
    "observed temperature": ("actual", None),
    "naive temperature + wind forecast": ("naive", "forecast"),
    "observed temperature + wind forecast": ("actual", "forecast"),
    "observed temperature + observed wind": ("actual", "observed"),
    "temperature forecast": ("forecast", None),
    "temperature forecast + wind forecast": ("forecast", "forecast"),
    "uncorrected temperature forecast": ("forecast_raw", None),
    "uncorrected temperature forecast + wind forecast": ("forecast_raw", "forecast"),
    "1-day-old temperature forecast + wind forecast (optimistic)": ("forecast_day1", "forecast"),
}


def features(df, temp="actual"):
    """Features for each UTC hour, using only data known at noon the day before.

    ``cons_24h_lag48`` and ``temp_24h_lag48`` are means of the 24 hours that end
    48 hours before the target hour (a rolling window, not calendar day D-2)."""
    check_hourly_index(df.index)
    c = df["consumption_mw"]
    local = df.index.tz_convert(TZ)
    fi_holidays = holidays.Finland(years=range(local.year.min() - 1, local.year.max() + 2))
    if temp not in ("actual", "naive", "none", *TEMP_FORECASTS):
        raise ValueError(f"unknown temperature stand-in {temp!r}")
    if temp in TEMP_FORECASTS:
        src, corrected = TEMP_FORECASTS[temp]
        if src not in df:
            t = pd.Series(np.nan, index=df.index)
        else:
            t = df[src] + station_correction(df, src) if corrected else df[src]
    else:
        t = df["temp_south_c"] if temp == "actual" else df["temp_south_c"].shift(48)
    out = pd.DataFrame(index=df.index)
    out["lag168"] = c.shift(168)
    out["lag48"] = c.shift(48)
    out["cons_24h_lag48"] = c.shift(48).rolling(24, min_periods=20).mean()
    out["temp"] = t
    out["hdd"] = (HDD_BASE_C - t).clip(lower=0)
    out["temp_24h_lag48"] = df["temp_south_c"].shift(48).rolling(24, min_periods=20).mean()
    out["hour"] = local.hour
    out["weekday"] = local.day_of_week
    out["holiday"] = np.array([d in fi_holidays for d in local.date]).astype(int)
    doy = local.day_of_year
    out["doy_sin"], out["doy_cos"] = np.sin(2 * np.pi * doy / 365.25), np.cos(2 * np.pi * doy / 365.25)
    if temp == "none":
        out = out.drop(columns=TEMP_COLS)
    # Fingrid's forecast is published on D-1 for all of D; the observed wind is the upper bound.
    for col, src in WIND_COLS.values():
        out[col] = df[src] if src in df else np.nan
    out["fingrid_fc"] = df["consumption_forecast_mw"] if "consumption_forecast_mw" in df else np.nan
    out["target"] = c
    return out


NUM = ["lag168", "lag48", "cons_24h_lag48", "temp", "hdd", "temp_24h_lag48", "doy_sin", "doy_cos", "holiday"]
CAT = ["hour", "weekday"]


def numeric(temp="actual", wind=None):
    """Numeric model inputs for a temperature stand-in and a wind input (None, "forecast" or "observed")."""
    return [c for c in NUM if temp != "none" or c not in TEMP_COLS] + ([WIND_COLS[wind][0]] if wind else [])


def models(num=None):
    num = NUM if num is None else num
    linear = make_pipeline(
        ColumnTransformer([("num", StandardScaler(), num), ("cat", OneHotEncoder(handle_unknown="ignore"), CAT)]),
        Ridge(alpha=1.0))
    gbm = HistGradientBoostingRegressor(max_iter=400, learning_rate=0.05, categorical_features=[len(num), len(num) + 1],
                                        random_state=0)
    return {"linear": linear, "gradient boosting": gbm}


def _period(X, start, end, cols=None):
    """Rows from local day start through local day end (inclusive) with no missing value in cols
    (default: the base model's inputs and the target)."""
    ts = X.index.tz_convert(TZ)
    # The next local midnight, not start + 24 h, which is off by an hour on daylight-saving days.
    after = (pd.Timestamp(end) + pd.Timedelta(days=1)).tz_localize(TZ)
    m = (ts >= pd.Timestamp(start, tz=TZ)) & (ts < after)
    cols = [c for c in NUM + CAT + ["target"] if c in X] if cols is None else cols
    return X[m].dropna(subset=cols)


def train_cutoff(first_day):
    """Last local calendar day whose consumption can be trained on when forecasting first_day.

    The forecast is made at 12:00 on first_day - 1, when that day's consumption is
    still incomplete, so training ends with first_day - 2."""
    return (pd.Timestamp(first_day) - pd.Timedelta(days=2)).strftime("%Y-%m-%d")


def metrics(y, yhat):
    """MAE, RMSE, MAPE and bias over all hours, and the mean absolute error at each local
    day's peak hour (the hour with the highest actual consumption)."""
    err = yhat.reindex(y.index) - y  # in y's order, so the positions below line up
    peak = y.reset_index(drop=True).groupby(y.index.tz_convert(TZ).date).idxmax()  # positions
    return {"mae_mw": float(np.abs(err).mean()), "rmse_mw": float(np.sqrt((err ** 2).mean())),
            "mape_pct": float((np.abs(err) / y).mean() * 100), "bias_mw": float(err.mean()),
            "peak_hour_mae_mw": float(np.abs(err.iloc[peak.to_numpy()]).mean()), "n_hours": int(len(y))}


def _chunks(test, monthly):
    if not monthly:
        return [test]
    return [g for _, g in test.groupby(test.index.tz_convert(TZ).strftime("%Y-%m"))]


RELATIVE_LAGS = ["lag168", "lag48"]


def relative(X):
    """The lags as differences from the recent level, cons_24h_lag48."""
    X = X.copy()
    for c in RELATIVE_LAGS:
        X[c] = X[c] - X["cons_24h_lag48"]
    return X


def _fit_predict(X, train_end, test, monthly, num=None, predict_change=True):
    """Fit on X from TRAIN[0]..train_end and predict test; with monthly=True, refit at each month
    start on everything known at noon on the day before the month's first day. X and test may
    come from different features() calls (trained on observed temperature, tested on a forecast).
    With predict_change=True the models learn target - cons_24h_lag48 from the relative lags, and
    cons_24h_lag48 is added back to their predictions."""
    num = NUM if num is None else num
    cols = num + CAT
    out = {name: [] for name in models(num)}
    for chunk in _chunks(test, monthly):
        first_day = chunk.index.tz_convert(TZ)[0].strftime("%Y-%m-%d")
        end = train_cutoff(first_day) if monthly else min(train_end, train_cutoff(first_day))
        train = _period(X, TRAIN[0], end, cols + ["target", "cons_24h_lag48"])
        level = chunk["cons_24h_lag48"].to_numpy() if predict_change else 0
        y = train["target"] - train["cons_24h_lag48"] if predict_change else train["target"]
        tr, te = (relative(train), relative(chunk)) if predict_change else (train, chunk)
        for name, m in models(num).items():
            m.fit(tr[cols], y)
            out[name].append(pd.Series(m.predict(te[cols]) + level, index=chunk.index))
    return {name: pd.concat(v) for name, v in out.items()}


BASELINES = {"same hour last week": "lag168", "same hour two days earlier": "lag48", "Fingrid's forecast": "fingrid_fc"}


def evaluate(df, monthly=True, variants=None):
    """Scores per model, input variant and test period, plus test-set predictions.

    Every model and baseline is scored on the same hours: those where all inputs of
    every variant, and Fingrid's forecast if df has it, are known.
    monthly=False trains once on 2017-2024; monthly=True refits at the start of every
    test month, the way a model in use would be kept up to date."""
    variants = VARIANTS if variants is None else variants
    variants = {k: v for k, v in variants.items()  # skip variants whose inputs are absent
                if (v[1] is None or WIND_COLS[v[1]][1] in df) and (v[0] not in TEMP_FORECASTS or TEMP_FORECASTS[v[0]][0] in df)}
    X = {name: features(df, temp) for name, (temp, _) in variants.items()}
    observed = features(df, "actual")  # forecast variants train on observed temperature
    nums = {name: numeric(temp, wind) for name, (temp, wind) in variants.items()}
    baselines = {k: v for k, v in BASELINES.items() if k != "Fingrid's forecast" or "consumption_forecast_mw" in df}
    rows, preds = [], {}
    for period, (s, e) in TESTS.items():
        ok = None
        for name, x in X.items():
            m = _period(x, s, e, nums[name] + CAT + ["target"] + list(baselines.values())).index
            ok = m if ok is None else ok.intersection(m)
        y = X[next(iter(X))].loc[ok, "target"]
        p = {b: X[next(iter(X))].loc[ok, col] for b, col in baselines.items()}
        for b, yhat in p.items():
            rows.append({"period": period, "model": b, "inputs": "-", **metrics(y, yhat)})
        for name, x in X.items():
            train_x = observed if variants[name][0] in TEMP_FORECASTS else x
            fitted = _fit_predict(train_x, TRAIN[1], x.loc[ok], monthly, nums[name])
            for model, yhat in fitted.items():
                rows.append({"period": period, "model": model, "inputs": name, **metrics(y, yhat)})
                p[f"{model}, {name}"] = yhat
        preds[period] = pd.DataFrame({"actual": y, **p})
    return pd.DataFrame(rows), preds
