import numpy as np
import pandas as pd
import pytest

from fi_power_weather import forecast


def _frame(hours=24 * 30, seed=0, start="2024-01-01"):
    rng = np.random.default_rng(seed)
    idx = pd.date_range(start, periods=hours, freq="h", tz="UTC")
    return pd.DataFrame({"consumption_mw": 9000 + rng.normal(0, 300, hours),
                         "temp_south_c": rng.normal(0, 5, hours)}, index=idx)


@pytest.mark.parametrize("temp", ["actual", "naive"])
@pytest.mark.parametrize("i", [200, 500, 719])
def test_features_use_no_consumption_from_the_last_47_hours(temp, i):
    """Changing consumption in the last 47 hours before an hour must not change that hour's inputs."""
    df = _frame()
    t = df.index[i]
    before = forecast.features(df, temp).loc[t]
    changed = df.copy()
    changed.loc[t - pd.Timedelta(hours=47):t, "consumption_mw"] += 5000
    after = forecast.features(changed, temp).loc[t]
    cols = [c for c in before.index if c != "target"]
    pd.testing.assert_series_equal(before[cols], after[cols])


@pytest.mark.parametrize("i", [200, 500, 719])
def test_naive_temperature_uses_no_weather_from_the_last_47_hours(i):
    df = _frame()
    t = df.index[i]
    before = forecast.features(df, "naive").loc[t]
    changed = df.copy()
    changed.loc[t - pd.Timedelta(hours=47):t, "temp_south_c"] -= 30
    after = forecast.features(changed, "naive").loc[t]
    pd.testing.assert_series_equal(before.drop("target"), after.drop("target"))


def test_holidays_and_local_hour():
    idx = pd.DatetimeIndex(["2025-12-05 22:00", "2025-12-05 23:00"], tz="UTC")  # 6.12. is Independence Day
    df = pd.DataFrame({"consumption_mw": [1.0, 1.0], "temp_south_c": [0.0, 0.0]}, index=idx)
    f = forecast.features(df)
    assert f["hour"].tolist() == [0, 1]
    assert f["holiday"].tolist() == [1, 1]
    assert f["weekday"].tolist() == [5, 5]  # Saturday


@pytest.mark.parametrize("start, hours, weekday", [
    ("2025-03-29 23:00", [1, 2, 4, 5], 6),  # clocks go forward 03:00 -> 04:00 on Sunday 30 March
    ("2025-10-25 23:00", [2, 3, 3, 4], 6),  # clocks go back 04:00 -> 03:00 on Sunday 26 October
])
def test_local_calendar_across_daylight_saving(start, hours, weekday):
    df = _frame(hours=4, start=start)
    f = forecast.features(df)
    assert f["hour"].tolist() == hours
    assert set(f["weekday"]) == {weekday}
    assert set(f["holiday"]) == {0}


def test_features_reject_gaps_and_naive_timestamps():
    df = _frame(hours=48)
    with pytest.raises(ValueError, match="continuous hourly"):
        forecast.features(df.drop(df.index[10]))
    with pytest.raises(ValueError, match="continuous hourly"):
        forecast.features(pd.concat([df, df.iloc[[5]]]).sort_index())
    with pytest.raises(ValueError, match="UTC"):
        forecast.features(df.tz_localize(None))


@pytest.mark.parametrize("end, last_local", [
    ("2025-03-30", "2025-03-30 23:00"),  # clocks go forward: 23-hour day
    ("2025-10-26", "2025-10-26 23:00"),  # clocks go back: 25-hour day
])
def test_period_ends_at_local_midnight_on_daylight_saving_days(end, last_local):
    X = forecast.features(_frame(hours=24 * 20, start=(pd.Timestamp(end) - pd.Timedelta(days=12)).strftime("%Y-%m-%d")))
    p = forecast._period(X, "2025-01-01", end)
    assert p.index.tz_convert(forecast.TZ)[-1].strftime("%Y-%m-%d %H:%M") == last_local


def test_train_cutoff():
    assert forecast.train_cutoff("2025-03-01") == "2025-02-27"
    assert forecast.train_cutoff("2025-01-01") == "2024-12-30"


class _Recorder:
    """Stand-in model that remembers the last timestamp it was trained on."""
    seen = []

    def fit(self, X, y):
        _Recorder.seen.append(X.index.max())
        return self

    def predict(self, X):
        return np.zeros(len(X))


@pytest.mark.parametrize("monthly", [True, False])
def test_refit_trains_only_on_consumption_known_at_noon_on_d_minus_1(monkeypatch, monthly):
    df = _frame(hours=24 * 120, start="2024-11-01")
    monkeypatch.setattr(forecast, "TRAIN", ("2024-11-01", "2024-12-31"))
    monkeypatch.setattr(forecast, "models", lambda num=None: {"recorder": _Recorder()})
    _Recorder.seen = []
    X = forecast.features(df)
    test = forecast._period(X, "2025-01-01", "2025-02-28")
    forecast._fit_predict(X, forecast.TRAIN[1], test, monthly=monthly)
    first_days = ["2025-01-01", "2025-02-01"] if monthly else ["2025-01-01"]
    assert len(_Recorder.seen) == len(first_days)
    for last_trained, first_day in zip(_Recorder.seen, first_days, strict=True):
        made_at = pd.Timestamp(first_day, tz=forecast.TZ) - pd.Timedelta(hours=12)  # 12:00 on D-1
        # the last training hour must have ended before the forecast was made
        assert last_trained + pd.Timedelta(hours=1) <= made_at


def test_metrics():
    # 20:00 and 21:00 UTC are 1 Jan in Helsinki (UTC+2); 22:00 and 23:00 UTC are 2 Jan.
    idx = pd.date_range("2024-01-01 20:00", periods=4, freq="h", tz="UTC")
    y = pd.Series([100.0, 200.0, 150.0, 100.0], index=idx)
    m = forecast.metrics(y, y + [10.0, -20.0, 0.0, -30.0])
    assert m == {"mae_mw": 15.0, "rmse_mw": pytest.approx((1400 / 4) ** 0.5), "mape_pct": pytest.approx(12.5),
                 "bias_mw": -10.0, "peak_hour_mae_mw": 10.0, "n_hours": 4}  # peaks: 200 (error 20) and 150 (error 0)


def test_no_temperature_variant_has_no_weather_inputs():
    df = _frame(hours=24 * 10).assign(wind_forecast_mw=1000.0)
    f = forecast.features(df, "none")
    assert not set(forecast.TEMP_COLS) & set(f.columns)
    assert forecast.numeric("none", wind="forecast") == ["lag168", "lag48", "cons_24h_lag48", "doy_sin", "doy_cos", "holiday", "wind_fc"]
    assert (f["wind_fc"] == 1000.0).all()


def test_evaluate_scores_every_variant_and_baseline_on_the_same_hours(monkeypatch):
    df = _frame(hours=24 * 80, start="2024-11-01").assign(wind_forecast_mw=1000.0, consumption_forecast_mw=9000.0, wind_mw=900.0)
    jan = pd.date_range("2025-01-03", periods=3, freq="D", tz="UTC") + pd.Timedelta(hours=10)  # three test hours
    df.loc[jan[0], "wind_forecast_mw"] = np.nan  # input of one variant only
    df.loc[jan[1], "consumption_forecast_mw"] = np.nan  # benchmark only
    df.loc[jan[2], "temp_south_c"] = np.nan  # observed temperature at jan[2], naive temperature 48 h later
    monkeypatch.setattr(forecast, "TRAIN", ("2024-11-01", "2024-12-31"))
    monkeypatch.setattr(forecast, "TESTS", {"jan": ("2025-01-01", "2025-01-15")})
    variants = {"no temperature": ("none", None), "naive temperature": ("naive", None),
                "observed temperature + wind forecast": ("actual", "forecast")}
    scores, preds = forecast.evaluate(df, monthly=False, variants=variants)
    assert set(scores.model) == {"same hour last week", "same hour two days earlier", "Fingrid's forecast", "linear", "gradient boosting"}
    dropped = jan.append(pd.DatetimeIndex([jan[2] + pd.Timedelta(hours=48)]))
    assert set(scores.n_hours) == {15 * 24 - 4}
    assert not preds["jan"].index.isin(dropped).any()
    assert preds["jan"].notna().all().all()


def test_evaluate_skips_variants_whose_inputs_are_absent(monkeypatch):
    df = _frame(hours=24 * 80, start="2024-11-01")  # no wind or Fingrid forecast columns
    monkeypatch.setattr(forecast, "TRAIN", ("2024-11-01", "2024-12-31"))
    monkeypatch.setattr(forecast, "TESTS", {"jan": ("2025-01-01", "2025-01-15")})
    scores, _ = forecast.evaluate(df, monthly=False)
    assert set(scores.inputs) == {"-", "no temperature", "naive temperature", "observed temperature"}
    assert "Fingrid's forecast" not in set(scores.model)


def test_metrics_do_not_depend_on_row_order():
    idx = pd.date_range("2024-01-01 20:00", periods=4, freq="h", tz="UTC")
    y, yhat = pd.Series([200.0, 100.0, 150.0, 100.0], index=idx), pd.Series([205.0, 150.0, 150.0, 70.0], index=idx)
    assert forecast.metrics(y, yhat) == forecast.metrics(y.iloc[::-1], yhat)


def _with_forecasts(hours=24 * 60, seed=1):
    df = _frame(hours=hours)
    rng = np.random.default_rng(seed)
    return df.assign(om_temp_c=df.temp_south_c + rng.normal(0, 0.5, len(df)),
                     om_temp_day1_c=df.temp_south_c - 1 + rng.normal(0, 0.5, len(df)),
                     om_temp_day2_c=df.temp_south_c - 1 + rng.normal(0, 1, len(df)))


@pytest.mark.parametrize("temp", ["forecast", "forecast_raw", "forecast_day1"])
@pytest.mark.parametrize("i", [24 * 40, 24 * 50 + 13, 24 * 60 - 1])
def test_temperature_forecast_uses_no_observation_from_the_last_47_hours(temp, i):
    """Observations from 47 hours before an hour onward must not change that hour's forecast input."""
    df = _with_forecasts()
    t = df.index[i]
    before = forecast.features(df, temp).loc[t]
    changed = df.copy()
    changed.loc[t - pd.Timedelta(hours=47):, "temp_south_c"] += 5
    after = forecast.features(changed, temp).loc[t]
    pd.testing.assert_series_equal(before.drop("target"), after.drop("target"))


def test_station_correction_removes_a_constant_forecast_bias():
    df = _with_forecasts()
    raw = forecast.features(df, "forecast_raw")["temp"] - df.temp_south_c
    corrected = forecast.features(df, "forecast")["temp"] - df.temp_south_c
    assert raw.iloc[24 * 40:].mean() == pytest.approx(-1, abs=0.05)
    assert corrected.iloc[24 * 40:].mean() == pytest.approx(0, abs=0.05)
    assert forecast.features(_frame(hours=24), "forecast")["temp"].isna().all()  # no forecast file


def test_temperature_forecast_variants_train_on_observed_and_predict_on_forecast(monkeypatch):
    df = _frame(hours=24 * 80, start="2024-11-01").assign(om_temp_c=np.nan, om_temp_day1_c=np.nan, om_temp_day2_c=np.nan)
    test_hours = df.index >= "2024-12-31 22:00"
    df.loc[test_hours, "om_temp_day2_c"] = 10.0  # the archive starts with the test period
    seen = {}

    class Rec(_Recorder):
        def fit(self, X, y):
            seen["train_temp"] = X["temp"].copy()
            return self

        def predict(self, X):
            seen["test_temp"] = X["temp"].copy()
            return np.zeros(len(X))

    monkeypatch.setattr(forecast, "TRAIN", ("2024-11-01", "2024-12-31"))
    monkeypatch.setattr(forecast, "TESTS", {"jan": ("2025-01-01", "2025-01-15")})
    monkeypatch.setattr(forecast, "models", lambda num=None: {"rec": Rec()})
    forecast.evaluate(df, monthly=False, variants={"fc": ("forecast_raw", None)})
    assert seen["train_temp"].notna().all() and len(seen["train_temp"]) > 24 * 40  # trained on observed temperature
    assert np.allclose(seen["test_temp"], 10.0)  # predicted with the forecast
