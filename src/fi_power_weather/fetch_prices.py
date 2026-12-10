"""Download Finnish day-ahead prices (EUR/MWh, VAT 0) to data/raw/.

Source: sahkotin.fi API, which republishes Nord Pool day-ahead prices for the
Finnish bidding zone. Nord Pool owns the price data, so it is not committed to
this repository; run this script to fetch it. sahkotin.fi allows its free API for
non-commercial use only, and asks that it is not loaded unnecessarily: the script
makes one request per year for hourly prices and two for the 15-minute prices. Since 1.10.2025 the day-ahead
market has 15-minute products; by default the API returns their hourly means, and
quarters() fetches the 15-minute prices themselves.
"""
import csv
import json
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

URL = "https://sahkotin.fi/prices?start={start}&end={end}"
QUARTERS_FROM = "2025-09-30T22:00:00.000Z"  # first 15-minute delivery period, 00:00 CEST on 1.10.2025


def check_hourly(rows):
    """Raise unless the rows are unique and on the hour; report gaps.

    If the API ever switched to 15-minute rows, data.hourly would otherwise keep only
    the :00 price of each hour without notice."""
    ts = [datetime.fromisoformat(r["date"].replace("Z", "+00:00")) for r in rows]
    if any(t.minute or t.second or t.microsecond for t in ts):
        raise ValueError("prices are not hourly: some timestamps are not on the hour")
    if len(set(ts)) != len(ts):
        raise ValueError("prices contain duplicate hours")
    gaps = sum((b - a).total_seconds() != 3600 for a, b in zip(ts, ts[1:], strict=False))
    if gaps:
        print(f"warning: {gaps} gaps between consecutive price hours", file=sys.stderr)


def main(out="data/raw/fi_dayahead_prices.csv", first_year=2016, last="2026-12-01T00:00:00.000Z"):
    rows = []
    for y in range(first_year, int(last[:4]) + 1):
        start = f"{y}-01-01T00:00:00.000Z"
        end = min(f"{y + 1}-01-01T00:00:00.000Z", last)
        if start >= end:
            break
        req = urllib.request.Request(URL.format(start=start, end=end), headers={"User-Agent": "fi-power-weather"})
        prices = json.load(urllib.request.urlopen(req, timeout=120))["prices"]
        rows += prices
        print(y, len(prices), file=sys.stderr)
    check_hourly(rows)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ts_utc", "price_eur_mwh"])
        w.writerows([r["date"], r["value"]] for r in rows)


def check_quarters(ts):
    """Raise unless the timestamps are unique quarter-hours; report gaps."""
    if any(t.minute % 15 or t.second or t.microsecond for t in ts) or len(set(ts)) != len(ts):
        raise ValueError("15-minute prices are not unique quarter-hours")
    gaps = sum((b - a).total_seconds() != 900 for a, b in zip(ts, ts[1:], strict=False))
    if gaps:
        print(f"warning: {gaps} gaps between consecutive quarter-hours", file=sys.stderr)


def quarters(out="data/raw/fi_dayahead_prices_15min.csv", start=QUARTERS_FROM, last="2026-12-01T00:00:00.000Z"):
    """The 15-minute prices since the day-ahead market moved to 15-minute products (two requests)."""
    mid = "2026-04-01T00:00:00.000Z"
    rows = []
    for s, e in ((start, min(mid, last)), (max(start, mid), last)):
        if s >= e:
            continue
        req = urllib.request.Request(URL.format(start=s, end=e) + "&quarter", headers={"User-Agent": "fi-power-weather"})
        rows += json.load(urllib.request.urlopen(req, timeout=120))["prices"]
    ts = [datetime.fromisoformat(r["date"].replace("Z", "+00:00")) for r in rows]
    check_quarters(ts)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ts_utc", "price_eur_mwh"])
        w.writerows([r["date"], r["value"]] for r in rows)


if __name__ == "__main__":
    main()
    quarters()
