"""Day-ahead forecast of Finland's hourly electricity consumption.

The forecast for day D is made at 12:00 Finnish time on day D-1, an hour before
the day-ahead auction closes (12:00 CET = 13:00 Finnish time), for all 24 hours
of D. Every input must be known then: consumption only from 48 hours or more
before the target hour, and weather either from a forecast or, here, from two
stand-ins:

- ``actual``: the observed temperature of the target hour. A perfect forecast,
  so this is an upper bound on what a real weather forecast gives.
- ``naive``: the temperature 48 h earlier, a forecast anyone has at noon D-1.

Real weather forecasts land between the two, closer to ``actual`` for the next day.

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


def features(df, temp="actual"):
    """Features for each UTC hour, using only data known at noon the day before.

    ``cons_24h_lag48`` and ``temp_24h_lag48`` are means of the 24 hours that end
    48 hours before the target hour (a rolling window, not calendar day D-2)."""
    check_hourly_index(df.index)
    c = df["consumption_mw"]
    local = df.index.tz_convert(TZ)
    fi_holidays = holidays.Finland(years=range(local.year.min() - 1, local.year.max() + 2))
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
    out["target"] = c
    return out


NUM = ["lag168", "lag48", "cons_24h_lag48", "temp", "hdd", "temp_24h_lag48", "doy_sin", "doy_cos", "holiday"]
CAT = ["hour", "weekday"]


def models():
    linear = make_pipeline(
        ColumnTransformer([("num", StandardScaler(), NUM), ("cat", OneHotEncoder(handle_unknown="ignore"), CAT)]),
        Ridge(alpha=1.0))
    gbm = HistGradientBoostingRegressor(max_iter=400, learning_rate=0.05, categorical_features=[len(NUM), len(NUM) + 1],
                                        random_state=0)
    return {"linear": linear, "gradient boosting": gbm}


def _period(X, start, end):
    """Rows from local day start through local day end (inclusive), without missing values."""
    ts = X.index.tz_convert(TZ)
    # The next local midnight, not start + 24 h, which is off by an hour on daylight-saving days.
    after = (pd.Timestamp(end) + pd.Timedelta(days=1)).tz_localize(TZ)
    m = (ts >= pd.Timestamp(start, tz=TZ)) & (ts < after)
    return X[m].dropna()


def train_cutoff(first_day):
    """Last local calendar day whose consumption can be trained on when forecasting first_day.

    The forecast is made at 12:00 on first_day - 1, when that day's consumption is
    still incomplete, so training ends with first_day - 2."""
    return (pd.Timestamp(first_day) - pd.Timedelta(days=2)).strftime("%Y-%m-%d")


def metrics(y, yhat):
    err = yhat - y
    return {"mae_mw": float(np.abs(err).mean()), "mape_pct": float((np.abs(err) / y).mean() * 100),
            "bias_mw": float(err.mean()), "n_hours": int(len(y))}


def _chunks(test, monthly):
    if not monthly:
        return [test]
    return [g for _, g in test.groupby(test.index.tz_convert(TZ).strftime("%Y-%m"))]


def _fit_predict(X, train_end, test, monthly):
    """Fit on TRAIN[0]..train_end and predict test; with monthly=True, refit at each month
    start on everything known at noon on the day before the month's first day."""
    out = {name: [] for name in models()}
    for chunk in _chunks(test, monthly):
        first_day = chunk.index.tz_convert(TZ)[0].strftime("%Y-%m-%d")
        end = train_cutoff(first_day) if monthly else min(train_end, train_cutoff(first_day))
        train = _period(X, TRAIN[0], end)
        for name, m in models().items():
            m.fit(train[NUM + CAT], train["target"])
            out[name].append(pd.Series(m.predict(chunk[NUM + CAT]), index=chunk.index))
    return {name: pd.concat(v) for name, v in out.items()}


def evaluate(df, monthly=True):
    """Scores per model, temperature stand-in and test period, plus test-set predictions.

    monthly=False trains once on 2017-2024; monthly=True refits at the start of every
    test month, the way a model in use would be kept up to date."""
    rows, preds = [], {}
    for temp in ("actual", "naive"):
        X = features(df, temp)
        for period, (s, e) in TESTS.items():
            test = _period(X, s, e)
            p = {"same hour last week": test["lag168"], **_fit_predict(X, TRAIN[1], test, monthly)}
            for name, yhat in p.items():
                if temp == "naive" and name == "same hour last week":
                    continue  # does not use temperature
                rows.append({"period": period, "model": name,
                             "temperature": "-" if name == "same hour last week" else temp,
                             **metrics(test["target"], yhat)})
            preds[(temp, period)] = pd.DataFrame({"actual": test["target"], **p})
    return pd.DataFrame(rows), preds
