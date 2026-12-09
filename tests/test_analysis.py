import numpy as np
import pandas as pd

from fi_power_weather import analysis


def test_heating_curve_recovers_a_known_slope(tmp_path):
    # Hourly data for 2023-2025 whose daily consumption is 10,000 MW - 150 MW per degree below 12 °C, flat above.
    idx = pd.date_range("2023-01-01", "2025-12-31 23:00", freq="h", tz="Europe/Helsinki").tz_convert("UTC")
    day = idx.tz_convert("Europe/Helsinki").normalize()
    temp = pd.Series(np.random.default_rng(0).uniform(-25, 25, day.nunique()), index=day.unique()).reindex(day).to_numpy()
    df = pd.DataFrame({"consumption_mw": 10_000 + 150 * np.clip(12 - temp, 0, None), "temp_south_c": temp}, index=idx)
    out = analysis.heating_curve(df, tmp_path / "curve.png")
    assert out["days"] == 1096
    assert abs(out["mw_per_degree_colder"] - 150) < 0.5
    assert out["breakpoint_c"] == 12.0
    assert (tmp_path / "curve.png").exists()
