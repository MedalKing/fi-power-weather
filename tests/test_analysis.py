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


def test_market_capture_rate_and_quarter_shares(tmp_path):
    idx = pd.date_range("2023-01-01", "2026-12-31 23:00", freq="h", tz="UTC")
    n = len(idx)
    wind = np.where(np.arange(n) % 2 == 0, 4000.0, 0.0)  # windy every other hour
    df = pd.DataFrame({"wind_mw": wind, "consumption_mw": 10000.0 + (np.arange(n) % 7) * 100,
                       "price_eur_mwh": np.where(wind > 0, 10.0, 90.0)}, index=idx)
    q_idx = pd.date_range("2026-01-01", periods=8, freq="15min", tz="UTC")
    quarters = pd.Series([-1.0, 5, 5, 5, 5, 5, 5, 5], index=q_idx)
    r = analysis.market(df, quarters, tmp_path / "m.png")
    assert r["wind_capture_price_eur_mwh"][2025] == 10.0
    assert r["wind_capture_rate_pct"][2025] == 20.0  # 10 / mean(10, 90)
    assert r["since_15_minute_products"]["negative_quarters_pct"] == 12.5
    assert r["since_15_minute_products"]["hours_with_a_negative_quarter_pct"] == 50.0
