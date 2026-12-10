"""Download Finnish imbalance prices (EUR/MWh, 15 minutes) to data/raw/.

Source: eSett Open Data (https://opendata.esett.com), EXP14 single balance prices for
the Finnish market balance area. eSett's terms say the data "is public for everyone and
does not require any authorization", and name no licence. The file is not committed
to this repository: its two columns together give back Nord Pool's day-ahead prices.
Run this script to fetch it; it makes one request per month, from Finnish midnight. Since November 2021 the Nordic imbalance settlement uses a single price: a
balance responsible party that is short buys at the same price that one that is long
sells at. eSett also publishes the difference between that price and the day-ahead price.
"""
import csv
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

URL = "https://api.opendata.esett.com/EXP14/Prices?start={start}&end={end}&mba=10YFI_1________U"
FIRST, LAST = "2025-01", "2026-12"  # the forecast's test periods, 2025 and January-November 2026
TZ = "Europe/Helsinki"


def months(first=FIRST, last=LAST):
    """Month starts from first up to and including last, as 'YYYY-MM'."""
    y, m = map(int, first.split("-"))
    out = []
    while f"{y:04d}-{m:02d}" <= last:
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def to_rows(records):
    """(ts_utc, imbalance price, imbalance minus day-ahead price) per quarter-hour.

    Raises if the sale and purchase prices differ, which would mean the data is not
    single-price, or if the timestamps are not unique quarter-hours."""
    rows = []
    for r in records:
        if r["imblSalesPrice"] != r["imblPurchasePrice"]:
            raise ValueError(f"{r['timestampUTC']}: sale and purchase prices differ")
        rows.append((r["timestampUTC"], r["imblPurchasePrice"], r["imblSpotDifferencePrice"]))
    ts = [datetime.fromisoformat(t.replace("Z", "+00:00")) for t, _, _ in rows]
    if any(t.minute % 15 or t.second for t in ts) or len(set(ts)) != len(ts):
        raise ValueError("imbalance prices are not unique quarter-hours")
    return rows


def utc_start(month):
    """The UTC instant of midnight Finnish time at the start of month 'YYYY-MM', in eSett's format.

    The test periods are Finnish calendar days, so a month in UTC would miss their first
    two or three hours."""
    t = datetime(*map(int, month.split("-")), 1, tzinfo=ZoneInfo(TZ)).astimezone(timezone.utc)
    return t.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def main(out="data/raw/fi_imbalance_prices_15min.csv", first=FIRST, last=LAST):
    ms = months(first, last)
    rows = []
    for a, b in zip(ms, ms[1:], strict=False):
        req = urllib.request.Request(URL.format(start=utc_start(a), end=utc_start(b)),
                                     headers={"User-Agent": "fi-power-weather"})
        with urllib.request.urlopen(req, timeout=120) as resp:
            got = json.load(resp) if resp.status == 200 else []
        rows += to_rows(got)
        print(a, len(got), file=sys.stderr)
    rows = to_rows([{"timestampUTC": t, "imblSalesPrice": p, "imblPurchasePrice": p, "imblSpotDifferencePrice": d}
                    for t, p, d in rows])  # checks uniqueness across months too
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ts_utc", "imbalance_eur_mwh", "imbalance_minus_dayahead_eur_mwh"])
        w.writerows(rows)


if __name__ == "__main__":
    main()
