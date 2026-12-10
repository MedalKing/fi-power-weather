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
