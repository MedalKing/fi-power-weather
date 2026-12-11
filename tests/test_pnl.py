import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from fi_power_weather import pnl

ROOT = Path(__file__).resolve().parents[1]


def _two_hours():
    # hour 1: plan 10, actual 12 (long 2 MWh), day-ahead 50, imbalance 70
    # hour 2: plan 10, actual 6 (short 4 MWh), day-ahead -20 (negative), imbalance 30
    idx = pd.date_range("2025-03-03 10:00", periods=2, freq="h", tz="UTC")
    s = lambda *v: pd.Series(v, index=idx, dtype=float)  # noqa: E731
    return pnl.settle(s(10, 10), s(12, 6), s(50, -20), s(70, 30))


def test_settle_by_hand():
    s = _two_hours()
    assert s.da_revenue_eur.tolist() == [500, -200]  # plan x day-ahead
    assert s.imbalance_eur.tolist() == [140, -120]  # long sells 2 at 70; short buys 4 at 30
    assert s.realised_eur.tolist() == [640, -320]
    assert s.volume_effect_eur.tolist() == [100, 80]  # deviation x day-ahead: short at -20 gains
    assert s.price_effect_eur.tolist() == [40, -200]  # deviation x (imbalance - day-ahead)
    gap = s.realised_eur - s.da_revenue_eur
    assert (gap == s.volume_effect_eur + s.price_effect_eur).all()


def test_summary_by_hand():
    m = pnl.summary(_two_hours())
    assert m["actual_mwh"] == 18 and m["plan_mwh"] == 20
    assert m["capture_eur_mwh"] == pytest.approx(480 / 18)  # 12 x 50 + 6 x -20 = 480
    assert m["baseload_eur_mwh"] == 15
    assert m["capture_rate_pct"] == pytest.approx(100 * (480 / 18) / 15)
    assert m["profile_cost_eur_mwh"] == pytest.approx(15 - 480 / 18)  # negative: output fell in the dear hour
    assert (m["plan_value_eur"], m["realised_eur"], m["gap_eur"]) == (300, 320, 20)
    assert (m["volume_effect_eur"], m["price_effect_eur"]) == (180, -160)
    assert m["imbalance_cost_eur_mwh"] == pytest.approx((480 - 320) / 18)
    assert m["imbalance_cost_eur_mwh"] == pytest.approx(-m["price_effect_eur"] / m["actual_mwh"])
    assert m["realised_eur_mwh"] == pytest.approx(320 / 18)
    assert m["gap_pct_of_plan_value"] == pytest.approx(100 * 20 / 300)
    assert m["negative_price_hours"] == 1


def test_diagnostics_by_hand():
    d = pnl.diagnostics(_two_hours())
    assert d["actual_below_plan_pct"] == pytest.approx(100 * 2 / 20)  # (20 - 18) / plan, not / actual
    assert d["actual_below_plan_pct_negative_price_hours"] == pytest.approx(40)  # hour 2: (10 - 6) / 10
    assert d["actual_below_plan_pct_other_hours"] == pytest.approx(-20)  # hour 1: above plan
    assert d["gap_eur_negative_price_hours"] == -120 and d["realised_eur_negative_price_hours"] == -320
    assert d["negative_price_hours_largest_day"] == "2025-03-03"
    assert d["gap_eur_negative_price_hours_largest_day"] == -120
    assert (d["price_effect_eur_short_hours"], d["price_effect_eur_long_hours"]) == (-200, 40)
    # mean deviation -1 MWh x mean gap (20 + 50) / 2 = 35, over two hours: -70; the rest is timing
    assert d["price_effect_from_mean_deviation_x_mean_gap_eur"] == pytest.approx(-70)
    assert d["price_effect_from_timing_eur"] == pytest.approx(-160 + 70)


def _frame(hours, quarters_missing=0):
    idx = pd.date_range("2025-01-30 22:00", periods=hours, freq="h", tz="UTC")  # 31 Jan, Finnish time
    rng = np.random.default_rng(0)
    df = pd.DataFrame({"wind_mw": rng.uniform(500, 3000, hours), "wind_forecast_mw": rng.uniform(500, 3000, hours),
                       "price_eur_mwh": rng.normal(40, 30, hours)}, index=idx)
    q = pd.date_range(idx[0], periods=4 * hours, freq="15min")
    imb = pd.DataFrame({"imbalance_eur_mwh": rng.normal(40, 60, len(q))}, index=q)
    return df, imb.iloc[: len(q) - quarters_missing]


def test_report_months_add_up_and_drops_incomplete_hours():
    df, imb = _frame(24 * 3, quarters_missing=1)  # 31 Jan to 2 Feb; the last hour lacks a quarter
    r = pnl.report(df, imb, {"p": ("2025-01-31", "2025-02-02")}, share=0.02)["p"]
    assert r["hours_dropped_for_missing_inputs"] == 1
    assert set(r["monthly"]) == {1, 2} and r["total"]["hours"] == 71
    pnl.check_monthly_adds_up(r)
    r["monthly"][2]["realised_eur"] += 100
    with pytest.raises(ValueError, match="realised_eur"):
        pnl.check_monthly_adds_up(r)


def test_monthly_check_catches_one_euro_at_scale():
    # totals of €10M: a relative tolerance would let errors of €100 or more through
    month = {k: 0.0 for k in pnl.ADDITIVE}
    period = {"monthly": {m: dict(month, realised_eur=1e6) for m in range(1, 11)},
              "total": dict(month, realised_eur=1e7)}
    pnl.check_monthly_adds_up(period)
    period["monthly"][1]["realised_eur"] += 1
    with pytest.raises(ValueError, match="realised_eur"):
        pnl.check_monthly_adds_up(period)


def test_report_rejects_period_across_years():
    df, imb = _frame(48)
    with pytest.raises(ValueError, match="calendar year"):
        pnl.report(df, imb, {"p": ("2025-01-31", "2026-02-01")})


def test_portfolio_scales_and_averages_quarters():
    df, imb = _frame(2)
    p = pnl.portfolio(df, imb, share=0.5)
    assert p.plan.tolist() == pytest.approx((0.5 * df.wind_forecast_mw).tolist())
    assert p.imb.iloc[0] == pytest.approx(imb.imbalance_eur_mwh.iloc[:4].mean())


def _results():
    path = ROOT / "results" / "results.json"
    res = json.loads(path.read_text(encoding="utf-8")).get("plan_to_pnl") if path.exists() else None
    if not res:
        pytest.skip("no plan-to-P&L results")
    return res


def test_results_months_add_up_to_totals():
    for period in _results().values():
        if isinstance(period, dict):
            pnl.check_monthly_adds_up(period)


def test_docs_monthly_tables_match_results():
    doc = (ROOT / "docs" / "plan-to-pnl.md").read_text(encoding="utf-8")
    for period in ("2025", "2026 Jan-Nov"):
        assert pnl.monthly_table(_results()[period]) in doc, period


README_ROWS = {  # README row label: (key in total, scale, decimals, suffix)
    "Output (GWh)": ("actual_mwh", 1e-3, 0, ""),
    "Baseload price (€/MWh)": ("baseload_eur_mwh", 1, 2, ""),
    "Capture price (€/MWh)": ("capture_eur_mwh", 1, 2, ""),
    "Capture rate": ("capture_rate_pct", 1, 1, " %"),
    "Profile cost (€ per MWh produced)": ("profile_cost_eur_mwh", 1, 2, ""),
    "Imbalance cost (€ per MWh produced)": ("imbalance_cost_eur_mwh", 1, 2, ""),
    "Realised revenue (€ per MWh produced)": ("realised_eur_mwh", 1, 2, ""),
    "Plan value, the financial forecast (M€)": ("plan_value_eur", 1e-6, 2, ""),
    "Realised revenue (M€)": ("realised_eur", 1e-6, 2, ""),
    "Gap (M€)": ("gap_eur", 1e-6, 2, ""),
    "of which volume effect (M€)": ("volume_effect_eur", 1e-6, 2, ""),
    "of which price effect (M€)": ("price_effect_eur", 1e-6, 2, ""),
}


def test_readme_portfolio_table_matches_results():
    res = _results()
    lines = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
    for label, (key, scale, d, suffix) in README_ROWS.items():
        cells = [f"{res[p]['total'][key] * scale:.{d}f}".replace("-", "−") + suffix for p in ("2025", "2026 Jan-Nov")]
        assert f"| {label} | {cells[0]} | {cells[1]} |" in lines, label
