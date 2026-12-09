import gzip

import numpy as np
import pandas as pd

from fi_power_weather import data


def _write(path, header, rows, gz=False):
    opener = gzip.open if gz else open
    with opener(path, "wt", newline="") as f:
        f.write(",".join(header) + "\n")
        for r in rows:
            f.write(",".join(map(str, r)) + "\n")


def test_hourly_reindexes_and_drops_duplicates(tmp_path, monkeypatch):
    raw, der = tmp_path / "raw", tmp_path / "derived"
    raw.mkdir(); der.mkdir()
    monkeypatch.setattr(data, "START", "2024-01-01 00:00")
    monkeypatch.setattr(data, "END", "2024-01-01 03:00")
    _write(der / "fingrid_124_consumption_mw.csv.gz", ["ts_utc", "consumption_mw", "n_values"],
           [("2024-01-01T00:00:00Z", 100, 1), ("2024-01-01T00:00:00Z", 999, 1), ("2024-01-01T02:00:00Z", 120, 4)], gz=True)
    _write(der / "fingrid_75_wind_mw.csv.gz", ["ts_utc", "wind_mw", "n_values"], [("2024-01-01T01:00:00Z", 5, 4)], gz=True)
    _write(raw / "fi_dayahead_prices.csv", ["ts_utc", "price_eur_mwh"], [("2024-01-01T00:00:00.000Z", -1.5)])
    _write(der / "fmi_hourly_temperature.csv.gz", ["ts_utc", "temp_south_c", "temp_all_c"], [("2024-01-01T03:00:00.000Z", -3, -4)], gz=True)
    df = data.hourly(raw, der)
    assert len(df) == 4 and str(df.index.tz) == "UTC"
    assert df.loc["2024-01-01 00:00", "consumption_mw"].item() == 100  # first duplicate kept
    assert np.isnan(df.loc["2024-01-01 01:00", "consumption_mw"].item())  # gap stays a gap
    assert df.loc["2024-01-01 00:00", "price_eur_mwh"].item() == -1.5


def test_daily_local_uses_finnish_calendar_days():
    # 21:00 UTC on 1 Jan is 23:00 in Helsinki (UTC+2), so only that hour belongs to 1 Jan.
    idx = pd.date_range("2024-01-01 21:00", periods=4, freq="h", tz="UTC")
    df = pd.DataFrame({"x": [1.0, 3.0, 10.0, 20.0]}, index=idx)
    d = data.daily_local(df)
    assert list(d.index.strftime("%Y-%m-%d")) == ["2024-01-01", "2024-01-02"]
    assert d["x"].tolist() == [1.0, 11.0]
