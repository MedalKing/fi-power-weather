"""Load the four hourly series and join them into one frame (UTC index)."""
from pathlib import Path

import pandas as pd

RAW = Path("data/raw")
DERIVED = Path("data/derived")
START, END = "2016-01-01 00:00", "2026-11-30 23:00"


def _read(path, cols):
    df = pd.read_csv(path, parse_dates=["ts_utc"])
    df["ts_utc"] = pd.to_datetime(df["ts_utc"], utc=True)
    return df.set_index("ts_utc")[cols]


def hourly(raw=RAW, derived=DERIVED):
    """One row per UTC hour, START..END; missing hours stay NaN."""
    parts = [
        _read(Path(derived) / "fingrid_124_consumption_mw.csv.gz", ["consumption_mw"]),
        _read(Path(derived) / "fingrid_75_wind_mw.csv.gz", ["wind_mw"]),
        _read(Path(raw) / "fi_dayahead_prices.csv", ["price_eur_mwh"]),
        _read(Path(derived) / "fmi_hourly_temperature.csv.gz", ["temp_south_c", "temp_all_c"]),
    ]
    idx = pd.date_range(START, END, freq="h", tz="UTC")
    df = pd.concat([p[~p.index.duplicated()].reindex(idx) for p in parts], axis=1)
    df.index.name = "ts_utc"
    return df


def daily_local(df):
    """Daily means by Finnish calendar day (Europe/Helsinki)."""
    day = df.index.tz_convert("Europe/Helsinki").tz_localize(None).normalize()
    return df.groupby(day).mean(numeric_only=True)
