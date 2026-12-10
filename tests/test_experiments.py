from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from fi_power_weather import experiments, forecast


def test_relative_target_adds_the_recent_level_back(monkeypatch):
    idx = pd.date_range("2024-11-01", periods=24 * 75, freq="h", tz="UTC")
    level = pd.Series(np.where(idx < pd.Timestamp("2024-12-15", tz="UTC"), 8000.0, 11000.0), index=idx)
    df = pd.DataFrame({"consumption_mw": level + 100 * np.sin(np.arange(len(idx)) * 2 * np.pi / 24),
                       "temp_south_c": 0.0, "wind_forecast_mw": 0.0}, index=idx)
    monkeypatch.setattr(forecast, "TRAIN", ("2024-11-01", "2024-12-31"))
    X = forecast.features(df)
    test = forecast._period(X, "2025-01-05", "2025-01-10")
    num = experiments._num()
    rel = experiments.fit_predict(X, test, num, relative=True)
    # the level jumped late in training; predicting the change follows it
    assert abs(float((rel - test["target"]).mean())) < 100
    assert rel.index.equals(test.index)


def test_experiment_baseline_is_the_main_model(monkeypatch):
    """The experiments' baseline must give the same predictions as the gradient boosting model
    in the main table, so the README can call it that."""
    rng = np.random.default_rng(0)
    idx = pd.date_range("2024-10-01", periods=24 * 110, freq="h", tz="UTC")
    df = pd.DataFrame({"consumption_mw": 9000 + rng.normal(0, 300, len(idx)), "temp_south_c": rng.normal(0, 5, len(idx)),
                       "wind_forecast_mw": rng.uniform(0, 3000, len(idx))}, index=idx)
    monkeypatch.setattr(forecast, "TRAIN", ("2024-10-01", "2024-12-31"))
    X = forecast.features(df)
    test = forecast._period(X, "2025-01-01", "2025-01-20")
    num, predict_change = experiments.EXPERIMENTS["baseline"]
    ours = experiments.fit_predict(experiments.features(df, "actual"), test, num, predict_change)
    main = forecast._fit_predict(X, forecast.TRAIN[1], test, monthly=True, num=num)["gradient boosting"]
    pd.testing.assert_series_equal(ours, main, check_names=False)


def test_experiment_table_matches_results():
    root = Path(__file__).resolve().parents[1]
    csv = root / "results" / "bias_experiments.csv"
    if not csv.exists():
        pytest.skip("no results")
    r = pd.read_csv(csv)
    r = r[r.seed == 0].set_index(["period", "experiment"])
    lines = (root / "docs" / "forecast.md").read_text(encoding="utf-8").splitlines()

    def fmt(x):
        return f"{x:.0f}".replace("-", "−")

    assert set(experiments.README_LABELS) == set(r.index.get_level_values(1))
    for name, label in experiments.README_LABELS.items():
        cells = [fmt(r.loc[(p, name), c]) for p in ("2025", "2026 Jan-Nov") for c in ("mae_mw", "bias_mw", "peak_hour_mae_mw")]
        assert f"| {label} | " + " | ".join(cells) + " |" in lines, name
