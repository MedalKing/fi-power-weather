import numpy as np
import pandas as pd
import pytest

from fi_power_weather import forecast


def _frame(hours=24 * 30, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2024-01-01", periods=hours, freq="h", tz="UTC")
    return pd.DataFrame({"consumption_mw": 9000 + rng.normal(0, 300, hours),
                         "temp_south_c": rng.normal(0, 5, hours)}, index=idx)


@pytest.mark.parametrize("temp", ["actual", "naive"])
def test_features_use_no_consumption_after_day_d_minus_2(temp):
    """Changing consumption in the last 47 hours before an hour must not change that hour's inputs."""
    df = _frame()
    t = df.index[500]
    before = forecast.features(df, temp).loc[t]
    changed = df.copy()
    changed.loc[t - pd.Timedelta(hours=47):t, "consumption_mw"] += 5000
    after = forecast.features(changed, temp).loc[t]
    cols = [c for c in before.index if c != "target"]
    pd.testing.assert_series_equal(before[cols], after[cols])


def test_naive_temperature_uses_no_weather_after_day_d_minus_2():
    df = _frame()
    t = df.index[500]
    before = forecast.features(df, "naive").loc[t]
    changed = df.copy()
    changed.loc[t - pd.Timedelta(hours=47):t, "temp_south_c"] -= 30
    after = forecast.features(changed, "naive").loc[t]
    pd.testing.assert_series_equal(before.drop("target"), after.drop("target"))


def test_holidays_and_local_hour():
    idx = pd.DatetimeIndex(["2025-12-05 22:00", "2025-12-06 10:00"], tz="UTC")  # 6.12. is Independence Day
    df = pd.DataFrame({"consumption_mw": [1.0, 1.0], "temp_south_c": [0.0, 0.0]}, index=idx)
    f = forecast.features(df)
    assert f["hour"].tolist() == [0, 12]
    assert f["holiday"].tolist() == [1, 1]


def test_metrics():
    m = forecast.metrics(pd.Series([100.0, 200.0]), pd.Series([110.0, 180.0]))
    assert m == {"mae_mw": 15.0, "mape_pct": 10.0, "bias_mw": -5.0, "n_hours": 2}
