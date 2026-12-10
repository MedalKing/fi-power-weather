import gzip

import numpy as np
import pandas as pd
import pytest

from fi_power_weather import data, fetch_fingrid, fetch_prices


def _write(path, header, rows, gz=False):
    opener = gzip.open if gz else open
    with opener(path, "wt", newline="") as f:
        f.write(",".join(header) + "\n")
        for r in rows:
            f.write(",".join(map(str, r)) + "\n")


def _files(tmp_path, consumption_rows, price_rows=(("2024-01-01T00:00:00.000Z", -1.5),)):
    raw, der = tmp_path / "raw", tmp_path / "derived"
    raw.mkdir(); der.mkdir()
    _write(der / "fingrid_124_consumption_mw.csv.gz", ["ts_utc", "consumption_mw", "n_values", "n_expected"], consumption_rows, gz=True)
    _write(der / "fingrid_75_wind_mw.csv.gz", ["ts_utc", "wind_mw", "n_values", "n_expected"],
           [("2024-01-01T01:00:00Z", 5, 3, 4)], gz=True)
    _write(raw / "fi_dayahead_prices.csv", ["ts_utc", "price_eur_mwh"], price_rows)
    _write(der / "fmi_hourly_temperature.csv.gz", ["ts_utc", "temp_south_c", "temp_all_c"], [("2024-01-01T03:00:00.000Z", -3, -4)], gz=True)
    return raw, der


@pytest.fixture
def short_range(monkeypatch):
    monkeypatch.setattr(data, "START", "2024-01-01 00:00")
    monkeypatch.setattr(data, "END", "2024-01-01 03:00")


def test_hourly_reindexes_and_warns_on_duplicates(tmp_path, short_range):
    raw, der = _files(tmp_path, [("2024-01-01T00:00:00Z", 100, 1, 1), ("2024-01-01T00:00:00Z", 999, 1, 1),
                                 ("2024-01-01T02:00:00Z", 120, 4, 4)])
    with pytest.warns(UserWarning, match="1 duplicate hours"):
        df = data.hourly(raw, der)
    assert len(df) == 4 and str(df.index.tz) == "UTC"
    assert df.loc["2024-01-01 00:00", "consumption_mw"].item() == 100  # first duplicate kept
    assert np.isnan(df.loc["2024-01-01 01:00", "consumption_mw"].item())  # gap stays a gap
    assert df.loc["2024-01-01 00:00", "price_eur_mwh"].item() == -1.5


def test_hourly_rejects_sub_hourly_prices(tmp_path, short_range):
    raw, der = _files(tmp_path, [("2024-01-01T00:00:00Z", 100, 1, 1)],
                      price_rows=[("2024-01-01T00:00:00.000Z", 1.0), ("2024-01-01T00:15:00.000Z", 2.0)])
    with pytest.raises(ValueError, match="not on the hour"):
        data.hourly(raw, der)


def test_fingrid_quality_counts_partial_hours(tmp_path, short_range):
    _, der = _files(tmp_path, [("2024-01-01T00:00:00Z", 100, 4, 4), ("2024-01-01T01:00:00Z", 100, 2, 4),
                               ("2024-01-01T02:00:00Z", 100, 1, 1), ("2024-01-01T05:00:00Z", 100, 1, 4)])
    q = data.fingrid_quality(der)
    assert q["consumption_mw"] == {"hours": 3, "partial_hours": 1, "excess_hours": 0, "shifted_hours": 0, "partial_hours_by_n_values": {2: 1}}
    assert q["wind_mw"]["partial_hours"] == 1


def test_daily_local_uses_finnish_calendar_days():
    # 21:00 UTC on 1 Jan is 23:00 in Helsinki (UTC+2), so only that hour belongs to 1 Jan.
    idx = pd.date_range("2024-01-01 21:00", periods=4, freq="h", tz="UTC")
    df = pd.DataFrame({"x": [1.0, 3.0, 10.0, 20.0]}, index=idx)
    d = data.daily_local(df)
    assert list(d.index.strftime("%Y-%m-%d")) == ["2024-01-01", "2024-01-02"]
    assert d["x"].tolist() == [1.0, 11.0]


def _rec(start, minutes, value):
    s = pd.Timestamp(start, tz="UTC")
    fmt = "%Y-%m-%dT%H:%M:%S.000Z"
    return {"startTime": s.strftime(fmt), "endTime": (s + pd.Timedelta(minutes=minutes)).strftime(fmt), "value": value}


def test_fingrid_to_hourly_averages_quarter_hours_and_drops_duplicates():
    recs = [_rec("2024-06-26 12:00", 15, 100), _rec("2024-06-26 12:15", 15, 200), _rec("2024-06-26 12:30", 15, 300),
            _rec("2024-06-26 12:45", 15, 400), _rec("2024-06-26 12:45", 15, 400),  # duplicate record
            _rec("2024-06-26 13:00", 15, 10), _rec("2024-06-26 13:15", 15, 20)]  # partial hour
    h = fetch_fingrid.to_hourly(recs)
    t12, t13 = (pd.Timestamp(x, tz="UTC").to_pydatetime() for x in ("2024-06-26 12:00", "2024-06-26 13:00"))
    assert h[t12] == (250.0, 4, 4, 0)
    assert h[t13] == (15.0, 2, 4, 0)


def test_fingrid_to_hourly_handles_hourly_and_five_minute_data():
    hourly = fetch_fingrid.to_hourly([_rec("2020-01-01 00:00", 60, 9000)])
    assert list(hourly.values()) == [(9000.0, 1, 1, 0)]
    five = fetch_fingrid.to_hourly([_rec(f"2024-01-01 00:{m:02d}", 5, m) for m in range(0, 60, 5)])
    assert list(five.values()) == [(27.5, 12, 12, 0)]


def test_fetch_prices_check_hourly():
    ok = [{"date": "2024-01-01T00:00:00.000Z"}, {"date": "2024-01-01T01:00:00.000Z"}]
    fetch_prices.check_hourly(ok)
    with pytest.raises(ValueError, match="not hourly"):
        fetch_prices.check_hourly(ok + [{"date": "2024-01-01T01:15:00.000Z"}])
    with pytest.raises(ValueError, match="duplicate"):
        fetch_prices.check_hourly(ok + ok[-1:])


def test_fingrid_to_hourly_drops_off_grid_hourly_records():
    # Seen in 2016-2020: an hourly record starting at 16:05 next to the 16:00 one.
    recs = [_rec("2016-03-16 16:00", 60, 9935), _rec("2016-03-16 16:05", 60, 10008), _rec("2016-03-16 17:00", 60, 10576)]
    h = fetch_fingrid.to_hourly(recs)
    assert list(h.values()) == [(9935.0, 1, 1, 0), (10576.0, 1, 1, 0)]


def test_fingrid_to_hourly_uses_off_grid_records_when_the_hour_has_nothing_else():
    h = fetch_fingrid.to_hourly([_rec("2016-09-11 10:05", 60, 9000), _rec("2016-09-11 11:00", 60, 9100)])
    assert [h[k] for k in sorted(h)] == [(9000.0, 1, 1, 1), (9100.0, 1, 1, 0)]


def test_fingrid_to_hourly_treats_equal_timestamps_in_other_formats_as_duplicates():
    a = _rec("2024-06-26 12:00", 15, 100)
    b = dict(a, startTime=a["startTime"].replace(".000Z", "Z"), value=120)
    assert list(fetch_fingrid.to_hourly([a, b]).values()) == [(120.0, 1, 4, 0)]


def test_fingrid_get_retries_truncated_json(monkeypatch):
    import io
    calls = []

    def fake_urlopen(req, timeout):
        calls.append(1)
        return io.BytesIO(b'{"data":' if len(calls) == 1 else b'{"data": []}')

    monkeypatch.setattr(fetch_fingrid.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(fetch_fingrid.time, "sleep", lambda s: None)
    assert fetch_fingrid.get("https://example.invalid", "k", tries=3) == {"data": []}
    assert len(calls) == 2


def test_town_mean_averages_towns_and_drops_incomplete_hours():
    from fi_power_weather import fetch_weather_forecast as fw

    def loc(vals):
        return {"hourly": {"time": ["2025-01-01T00:00", "2025-01-01T01:00"],
                           **{src: list(vals) for src in fw.COLS}}}

    rows = fw.town_mean([loc([1.0, 2.0]), loc([3.0, None])])
    assert rows == [["2025-01-01T00:00:00Z", 2.0, 2.0, 2.0]]


def test_fetch_prices_quarters_requests_only_the_asked_range(monkeypatch, tmp_path):
    asked = []

    class Resp:
        def __init__(self, url):
            asked.append(url)
            start = url.split("start=")[1].split("&")[0]
            self.body = ('{"prices": [{"date": "%s", "value": 1.0}]}' % start).encode()

        def read(self, *a):
            return self.body

    monkeypatch.setattr(fetch_prices.urllib.request, "urlopen", lambda req, timeout: Resp(req.full_url))
    fetch_prices.quarters(tmp_path / "q.csv", start="2026-07-01T00:00:00.000Z", last="2026-08-01T00:00:00.000Z")
    assert len(asked) == 1 and "start=2026-07-01T00:00:00.000Z" in asked[0] and "&quarter" in asked[0]
    asked.clear()
    fetch_prices.quarters(tmp_path / "q.csv", start="2026-03-01T00:00:00.000Z", last="2026-05-01T00:00:00.000Z")
    assert [u.split("start=")[1][:10] for u in asked] == ["2026-03-01", "2026-04-01"]


def test_fetch_prices_check_quarters():
    from datetime import datetime, timedelta, timezone
    t0 = datetime(2026, 1, 1, tzinfo=timezone.utc)
    fetch_prices.check_quarters([t0, t0 + timedelta(minutes=15)])
    with pytest.raises(ValueError):
        fetch_prices.check_quarters([t0, t0 + timedelta(minutes=10)])
    with pytest.raises(ValueError):
        fetch_prices.check_quarters([t0, t0])
