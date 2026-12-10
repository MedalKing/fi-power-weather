import numpy as np
import pandas as pd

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


def test_readme_experiment_table_matches_results():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    csv = root / "results" / "bias_experiments.csv"
    if not csv.exists():
        return
    r = pd.read_csv(csv)
    r = r[r.seed == 0].set_index(["period", "experiment"])
    text = (root / "README.md").read_text(encoding="utf-8")
    base = r.loc[("2025", "baseline")]
    rel = r.loc[("2026 Jan-Nov", "relative target")]
    assert f"| as in the table above | {base.mae_mw:.0f} | −{-base.bias_mw:.0f} | {base.peak_hour_mae_mw:.0f} |" in text
    assert f"| {rel.mae_mw:.0f} | **−{-rel.bias_mw:.0f}** |" in text
