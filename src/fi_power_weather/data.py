"""Load the hourly series and join them into one frame (UTC index)."""
import warnings
from pathlib import Path

import pandas as pd

RAW = Path("data/raw")
DERIVED = Path("data/derived")
START, END = "2016-01-01 00:00", "2026-11-30 23:00"
FINGRID = {"consumption_mw": "fingrid_124_consumption_mw.csv.gz", "wind_mw": "fingrid_75_wind_mw.csv.gz",
           # Fingrid's day-ahead forecasts, published at 12:00 EET on D-1 (optional)
           "consumption_forecast_mw": "fingrid_165_consumption_forecast_mw.csv.gz",
           "wind_forecast_mw": "fingrid_246_wind_forecast_mw.csv.gz"}
OPTIONAL = {"consumption_forecast_mw", "wind_forecast_mw"}
OPENMETEO = "openmeteo_temp_south.csv.gz"


def _read(path, cols):
    df = pd.read_csv(path)
    df["ts_utc"] = pd.to_datetime(df["ts_utc"], utc=True)
    df = df.set_index("ts_utc")
    off_hour = df.index != df.index.floor("h")
    if off_hour.any():
        raise ValueError(f"{path}: {off_hour.sum()} timestamps are not on the hour; expected hourly data")
    dup = df.index.duplicated()
    if dup.any():
        warnings.warn(f"{path}: {dup.sum()} duplicate hours, keeping the first of each", stacklevel=3)
    return df.loc[~dup, cols]


def hourly(raw=RAW, derived=DERIVED):
    """One row per UTC hour, START..END; missing hours stay NaN."""
    # The measured series are required; the forecasts are skipped if their file is absent.
    parts = [_read(Path(derived) / name, [col]) for col, name in FINGRID.items()
             if col not in OPTIONAL or (Path(derived) / name).exists()]
    parts += [
        _read(Path(raw) / "fi_dayahead_prices.csv", ["price_eur_mwh"]),
        _read(Path(derived) / "fmi_hourly_temperature.csv.gz", ["temp_south_c", "temp_all_c"]),
    ]
    if (Path(derived) / OPENMETEO).exists():  # archived temperature forecasts, 2024-12 on (optional)
        parts.append(_read(Path(derived) / OPENMETEO, ["om_temp_c", "om_temp_day1_c", "om_temp_day2_c"]))
    idx = pd.date_range(START, END, freq="h", tz="UTC")
    df = pd.concat([p.reindex(idx) for p in parts], axis=1)
    df.index.name = "ts_utc"
    return df


def quarter_prices(raw=RAW):
    """15-minute day-ahead prices from October 2025 (a Series on UTC), or None if not fetched."""
    path = Path(raw) / "fi_dayahead_prices_15min.csv"
    if not path.exists():
        return None
    q = pd.read_csv(path)
    return q.set_index(pd.to_datetime(q.ts_utc, utc=True)).price_eur_mwh


def imbalance_quarters(raw=RAW):
    """eSett's 15-minute imbalance prices and their difference from the day-ahead price
    (a DataFrame on UTC), or None if not fetched."""
    path = Path(raw) / "fi_imbalance_prices_15min.csv"
    if not path.exists():
        return None
    q = pd.read_csv(path)
    q = q.set_index(pd.to_datetime(q.pop("ts_utc"), utc=True))
    if q.index.duplicated().any() or (q.index != q.index.floor("15min")).any():
        raise ValueError(f"{path}: timestamps are not unique quarter-hours")
    return q


def fingrid_quality(derived=DERIVED):
    """Per Fingrid series in START..END: hours present, hours with fewer values than a
    complete hour (partial, kept as the mean of what they have), and hours with more
    (excess, which should not happen after fetch_fingrid.to_hourly)."""
    out = {}
    lo, hi = pd.Timestamp(START, tz="UTC"), pd.Timestamp(END, tz="UTC")
    for col, name in FINGRID.items():
        if not (Path(derived) / name).exists():
            continue
        d = pd.read_csv(Path(derived) / name)
        d["ts_utc"] = pd.to_datetime(d["ts_utc"], utc=True)
        d = d[(d.ts_utc >= lo) & (d.ts_utc <= hi)]
        partial = d[d.n_values < d.n_expected]
        out[col] = {"hours": int(len(d)), "partial_hours": int(len(partial)),
                    "excess_hours": int((d.n_values > d.n_expected).sum()),
                    "shifted_hours": int(d["shifted"].sum()) if "shifted" in d else 0,
                    "partial_hours_by_n_values": {int(k): int(v) for k, v in partial.n_values.value_counts().sort_index().items()}}
    return out


def daily_local(df):
    """Daily means by Finnish calendar day (Europe/Helsinki)."""
    day = df.index.tz_convert("Europe/Helsinki").tz_localize(None).normalize()
    return df.groupby(day).mean(numeric_only=True)
