"""The forecast table in README.md must match results/forecast_scores.csv."""
import re
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
BASELINES = {"same hour last week", "same hour two days earlier", "Fingrid's forecast"}


def _num(s):
    return float(s.replace("−", "-").replace("*", "").replace("%", "").replace(",", "").strip())


def _table_rows():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    for line in text.splitlines():
        m = re.match(r"\| (2025|2026 Jan–Nov) \| ([^|]+) \|" + r" ([^|]+) \|" * 5 + r"$", line)
        if m:
            name = re.sub(r"\s*\(this project's forecast\)$", "", m.group(2).replace("*", "").strip())
            yield m.group(1).replace("–", "-"), name, [_num(x) for x in m.groups()[2:]]


def test_readme_forecast_table_matches_results():
    csv = ROOT / "results" / "forecast_scores.csv"
    if not csv.exists():
        pytest.skip("no results")
    scores = pd.read_csv(csv)
    rows = list(_table_rows())
    assert len(rows) == 20
    for period, name, (mae, rmse, mape, bias, peak) in rows:
        model, inputs = (name, "-") if name in BASELINES else ("gradient boosting", name)
        r = scores[(scores.period == period) & (scores.model == model) & (scores.inputs == inputs)]
        assert len(r) == 1, (period, name)
        r = r.iloc[0]
        assert (round(r.mae_mw), round(r.rmse_mw), float(f"{r.mape_pct:.1f}"), round(r.bias_mw), round(r.peak_hour_mae_mw)) \
            == (mae, rmse, mape, bias, peak), (period, name)
