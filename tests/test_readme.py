"""The forecast tables in README.md and docs/forecast.md, and the imbalance table in README.md,
must match results/."""
import re
from pathlib import Path

import pandas as pd
import pytest

from fi_power_weather.analysis import IMBALANCE_MODELS

ROOT = Path(__file__).resolve().parents[1]
BASELINES = {"same hour last week", "same hour two days earlier", "Fingrid's forecast"}


def _num(s):
    return float(s.replace("−", "-").replace("*", "").replace("%", "").replace(",", "").strip())


def _table_rows():
    text = (ROOT / "docs" / "forecast.md").read_text(encoding="utf-8")
    for line in text.splitlines():
        m = re.match(r"\| (2025|2026 Jan–Nov) \| ([^|]+) \|" + r" ([^|]+) \|" * 5 + r"$", line)
        if m:
            name = re.sub(r"\s*\(this project's forecast\)$", "", m.group(2).replace("*", "").strip())
            yield m.group(1).replace("–", "-"), name, [_num(x) for x in m.groups()[2:]]


def test_full_forecast_table_matches_results():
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


def _readme_section(heading):
    """The README text from heading up to the next ### heading."""
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    rest = text[text.index(heading):]
    nxt = rest.find("\n### ", 1)
    return rest if nxt < 0 else rest[:nxt]


IMBALANCE_ROW = r"\| (" + "|".join(map(re.escape, IMBALANCE_MODELS)) + r") \|" + r" ([^|]+) \|" * 6 + r"$"


def test_readme_imbalance_table_matches_results():
    import json
    path = ROOT / "results" / "results.json"
    res = json.loads(path.read_text(encoding="utf-8")).get("imbalance_cost") if path.exists() else None
    if not res:
        pytest.skip("no imbalance results")
    rows = [re.match(IMBALANCE_ROW, line) for line in _readme_section("### 6.").splitlines()]
    rows = [m for m in rows if m]
    assert len(rows) == 5
    for m in rows:
        cells = [_num(x) for x in m.groups()[1:]]
        for period, (net, per_mwh, gross) in zip(("2025", "2026 Jan-Nov"), (cells[:3], cells[3:]), strict=True):
            r = res[period]["models"][m.group(1)]
            assert (round(r["net_meur"], 1), r["net_eur_per_mwh_consumed"], round(r["gross_meur"])) == (net, per_mwh, gross), (period, m.group(1))


# README's compact forecast table: its row label -> (model, inputs) in forecast_scores.csv
COMPACT = {
    "same hour two days earlier": ("same hour two days earlier", "-"),
    "no temperature": ("gradient boosting", "no temperature"),
    "temperature forecast": ("gradient boosting", "temperature forecast"),
    "this project's forecast (temperature forecast + wind forecast)": ("gradient boosting", "temperature forecast + wind forecast"),
    "Fingrid's forecast": ("Fingrid's forecast", "-"),
    "observed temperature + observed wind (reference)": ("gradient boosting", "observed temperature + observed wind"),
}


def test_readme_compact_forecast_table_matches_results():
    csv = ROOT / "results" / "forecast_scores.csv"
    if not csv.exists():
        pytest.skip("no results")
    scores = pd.read_csv(csv)
    rows = {}
    for line in _readme_section("### 5.").splitlines():
        m = re.match(r"\| ([^|]+) \|" + r" ([^|]+) \|" * 6 + r"$", line)
        if m and m.group(1).replace("*", "").strip() in COMPACT:
            rows[m.group(1).replace("*", "").strip()] = [_num(x) for x in m.groups()[1:]]
    assert set(rows) == set(COMPACT)
    for label, cells in rows.items():
        model, inputs = COMPACT[label]
        got = []
        for period in ("2025", "2026 Jan-Nov"):
            r = scores[(scores.period == period) & (scores.model == model) & (scores.inputs == inputs)].iloc[0]
            got += [round(r.mae_mw), round(r.peak_hour_mae_mw), round(r.bias_mw)]
        assert got == cells, label
