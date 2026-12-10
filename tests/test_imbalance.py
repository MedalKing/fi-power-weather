import numpy as np
import pandas as pd
import pytest

from fi_power_weather import analysis, fetch_imbalance


def _setup(spreads, actual, fc):
    """Spreads per quarter, actual and forecast per hour."""
    n = len(actual)
    hours = pd.date_range("2025-03-03 10:00", periods=n, freq="h", tz="UTC")
    quarters = pd.date_range(hours[0], periods=len(spreads), freq="15min")
    imb = pd.DataFrame({"imbalance_minus_dayahead_eur_mwh": spreads}, index=quarters)
    preds = {"2025": pd.DataFrame({"actual": actual, analysis.GBM_FC_WIND: fc}, index=hours)}
    df = pd.DataFrame({"wind_mw": 100.0 * np.arange(1, n + 1), "price_eur_mwh": 20.0 * np.arange(1, n + 1)}, index=hours)
    return df, preds, imb


def test_imbalance_cost_uses_each_quarter_and_the_sign_of_the_error():
    # hour 1: 100 MW short, quarters at +10, +20, +30, +40 -> 100 * 25 = 2500 EUR cost
    # hour 2: 200 MW long, quarters all at -50 -> -200 * -50 = 10000 EUR cost
    df, preds, imb = _setup([10, 20, 30, 40, -50, -50, -50, -50], [1100.0, 1000.0], [1000.0, 1200.0])
    m = analysis.imbalance_cost(df, preds, imb)["2025"]["models"]["this project's forecast"]
    assert m["net_meur"] == pytest.approx(0.01)  # 12,500 EUR, rounded to 0.01 MEUR
    assert m["gross_meur"] == pytest.approx(0.01)
    assert m["net_eur_per_mwh_consumed"] == pytest.approx(12500 / 2100, abs=0.01)
    assert m["worst_hour"]["short_mw"] == -200 and m["worst_hour"]["spread_eur_mwh"] == -50


def test_gross_counts_opposite_signs_and_quarters_net_does_not():
    # hour 1: 100 MW short, quarters +100, -100, +100, -100 -> net 0, gross 100 * 100 = 10,000
    # hour 2: 100 MW short at +200 (cost 20,000); hour 3: 100 MW long at +200 (gain 20,000)
    df, preds, imb = _setup([100.0, -100.0] * 2 + [200.0] * 8, [1100.0, 1100.0, 900.0], [1000.0] * 3)
    m = analysis.imbalance_cost(df, preds, imb)["2025"]["models"]["this project's forecast"]
    assert m["net_meur"] == pytest.approx(0.0)
    assert m["gross_meur"] == pytest.approx(0.05)  # 50,000 EUR


def test_imbalance_cost_peak_days_and_level_model():
    hours = pd.date_range("2026-01-07 22:00", periods=4 * 24, freq="h", tz="UTC")  # 8-11 Jan, Finnish time
    quarters = pd.date_range(hours[0], periods=4 * len(hours), freq="15min")
    imb = pd.DataFrame({"imbalance_minus_dayahead_eur_mwh": 10.0}, index=quarters)
    preds = {"2026 Jan-Nov": pd.DataFrame({"actual": 1100.0, analysis.GBM_FC_WIND: 1000.0}, index=hours)}
    df = pd.DataFrame({"wind_mw": np.arange(len(hours), dtype=float), "price_eur_mwh": 50.0}, index=hours)
    level = {"2026 Jan-Nov": pd.Series(1050.0, index=hours)}
    r = analysis.imbalance_cost(df, preds, imb, level)["2026 Jan-Nov"]["models"]
    assert r["this project's forecast"]["net_8_10_january_meur"] == pytest.approx(0.07)  # 72 h x 100 MW x 10
    assert r["the earlier model (predicts the level)"]["net_meur"] == pytest.approx(0.05)  # 96 h x 50 MW x 10


def test_imbalance_cost_gains_when_the_spread_goes_the_other_way():
    df, preds, imb = _setup([-1000.0] * 4 + [0.0] * 4, [1100.0, 1000.0], [1000.0, 1000.0])
    m = analysis.imbalance_cost(df, preds, imb)["2025"]["models"]["this project's forecast"]
    assert m["net_meur"] == pytest.approx(-0.1)  # short 100 MW when imbalance is 1000 below day-ahead
    assert m["net_when_short_meur"] == pytest.approx(-0.1) and m["net_when_long_meur"] == 0


def test_imbalance_cost_skips_hours_without_four_quarters():
    df, preds, imb = _setup([10.0] * 23, [1100.0] * 6, [1000.0] * 6)  # the last hour has 3 quarters
    r = analysis.imbalance_cost(df, preds, imb)["2025"]
    assert r["hours"] == 5 and r["hours_without_four_quarters"] == 1


def test_fetch_imbalance_months_and_rows():
    assert fetch_imbalance.months("2025-11", "2026-02") == ["2025-11", "2025-12", "2026-01", "2026-02"]
    rec = [{"timestampUTC": "2025-01-01T00:00:00Z", "imblSalesPrice": 5.0, "imblPurchasePrice": 5.0,
            "imblSpotDifferencePrice": -1.0}]
    assert fetch_imbalance.to_rows(rec) == [("2025-01-01T00:00:00Z", 5.0, -1.0)]
    with pytest.raises(ValueError, match="differ"):
        fetch_imbalance.to_rows([{**rec[0], "imblSalesPrice": 4.0}])
    with pytest.raises(ValueError, match="quarter-hours"):
        fetch_imbalance.to_rows(rec + rec)
    with pytest.raises(ValueError, match="quarter-hours"):
        fetch_imbalance.to_rows([{**rec[0], "timestampUTC": "2025-01-01T00:05:00Z"}])


def test_imbalance_quarters_absent_returns_none(tmp_path):
    from fi_power_weather import data
    assert data.imbalance_quarters(tmp_path) is None
    (tmp_path / "fi_imbalance_prices_15min.csv").write_text(
        "ts_utc,imbalance_eur_mwh,imbalance_minus_dayahead_eur_mwh\n2025-01-01T00:00:00Z,5,-1\n")
    q = data.imbalance_quarters(tmp_path)
    assert list(q.columns) == ["imbalance_eur_mwh", "imbalance_minus_dayahead_eur_mwh"]
    assert np.isclose(q.iloc[0, 1], -1)


def test_imbalance_cap_applies_to_each_quarter_before_averaging():
    # one hour 100 MW short; quarters +2000, -400, 0, 0: hourly mean 400 (under the cap),
    # but capping each quarter first gives (500 - 400) / 4 = 25
    df, preds, imb = _setup([2000.0, -400.0, 0.0, 0.0] + [0.0] * 16, [1100.0] + [1000.0] * 4, [1000.0] * 5)
    m = analysis.imbalance_cost(df, preds, imb)["2025"]["models"]["this project's forecast"]
    assert m["net_meur"] == pytest.approx(0.04)  # 100 * 400 = 40,000 EUR
    assert m["net_with_spread_clipped_to_500_meur"] == pytest.approx(0.0, abs=0.005)  # 100 * 25 = 2,500 EUR


def test_extreme_quarters_include_the_last_hour():
    df, preds, imb = _setup([0.0] * 19 + [5000.0], [1000.0] * 5, [1000.0] * 5)
    assert analysis.imbalance_cost(df, preds, imb)["2025"]["quarters_with_abs_spread_above_1000"] == 1


def test_fetch_starts_at_finnish_midnight():
    assert fetch_imbalance.utc_start("2025-01") == "2024-12-31T22:00:00.000Z"
    assert fetch_imbalance.utc_start("2025-07") == "2025-06-30T21:00:00.000Z"
    assert fetch_imbalance.utc_start("2026-12") == "2026-11-30T22:00:00.000Z"
