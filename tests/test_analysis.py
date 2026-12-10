import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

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
    spread = r["since_15_minute_products"]["within_hour_spread_eur_mwh"]
    assert spread["median"] == 3.0 and spread["mean"] == 3.0  # hour 1: 5 - (-1) = 6, hour 2: 0
    assert analysis.market(df, None, tmp_path / "m.png").get("since_15_minute_products") is None


def test_market_recovers_a_known_price_slope_for_wind(tmp_path):
    idx = pd.date_range("2023-01-01", "2026-12-31 23:00", freq="h", tz="UTC")
    rng = np.random.default_rng(0)
    wind = rng.uniform(0, 6000, len(idx))
    cons = rng.uniform(8000, 14000, len(idx))
    df = pd.DataFrame({"wind_mw": wind, "consumption_mw": cons,
                       "price_eur_mwh": 50 - 20 * wind / 1000 + 10 * cons / 1000}, index=idx)
    r = analysis.market(df, None, tmp_path / "m.png")
    assert r["price_per_gw_eur_mwh"][2025] == {"wind": -20.0, "consumption": 10.0}
    assert set(r["price_per_gw_wind_by_residual_load_eur_mwh"][2025].values()) == {-20.0}


def test_readme_market_numbers_match_results():
    """Spot-check the numbers in the summary and section 5 against results.json."""
    root = Path(__file__).resolve().parents[1]
    res = root / "results" / "results.json"
    if not res.exists():
        pytest.skip("no results")
    m = json.loads(res.read_text(encoding="utf-8"))["market"]
    text = (root / "README.md").read_text(encoding="utf-8")
    jn = m["january_to_november"]
    gain = (jn["mean_consumption_mw"]["2026"] - jn["mean_consumption_mw"]["2025"]) / 1000
    assert f"{gain:.2f} GW higher than a year earlier" in text
    assert f"the {jn['hours_wind_above_5gw']['2026']} hours with more than 5 GW" in text
    assert f"{m['wind_capture_rate_pct']['2025']:.0f} % in 2025" in text
    assert f"{m['wind_capture_rate_pct']['2026']} % in January–November 2026" in text
    q = m["since_15_minute_products"]
    assert f"{q['negative_quarters_pct']:.1f} % of quarter-hour prices were negative" in text
    assert f"€{q['within_hour_spread_eur_mwh']['median']}/MWh at the median" in text
    bands = m["price_per_gw_wind_by_residual_load_eur_mwh"]
    low = sorted(-v["3-6 GW"] for v in bands.values())
    assert f"€{low[0]:.0f}–{low[-1]:.0f} per GW at 3–6 GW" in text
