"""Download Fingrid open data datasets (hourly means) to data/derived/ (CC BY 4.0, committed).

Needs FINGRID_API_KEY in the environment (free key: data.fingrid.fi).

Datasets:
- 124 electricity consumption in Finland (measured)
- 75 wind power generation (measured)
- 165 Fingrid's electricity consumption forecast, published once a day at 12:00
  Finnish time for the next day
- 246 Fingrid's wind power generation forecast, published once a day at 12:00
  Finnish time for the next day

Fingrid publishes hourly, 5-minute or 15-minute values depending on the dataset
and the period. All are averaged to hourly means (UTC, labelled by the hour's
start). Each hour keeps ``n_values``, the number of distinct values it had,
``n_expected``, the number a complete hour has at that resolution, and
``shifted`` (see ``to_hourly``), so partial
hours can be found. Duplicate and off-grid records are
dropped (see ``to_hourly``).

Usage: python -m fi_power_weather.fetch_fingrid [dataset ...]   (default: all)
"""
import csv
import gzip
import http.client
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import datetime

DATASETS = {124: "consumption_mw", 75: "wind_mw", 165: "consumption_forecast_mw", 246: "wind_forecast_mw"}
API = "https://data.fingrid.fi/api/datasets/{id}/data"


def get(url, key, tries=8):
    """GET a JSON page, retrying rate limits, server errors, dropped connections and truncated bodies."""
    for i in range(tries):
        wait = 3 * (i + 1)
        try:
            req = urllib.request.Request(url, headers={"x-api-key": key, "User-Agent": "fi-power-weather"})
            with urllib.request.urlopen(req, timeout=120) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504):
                raise
            retry_after = e.headers.get("Retry-After") if e.headers else None
            if retry_after and retry_after.isdigit():
                wait = max(wait, int(retry_after))
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, ConnectionError, json.JSONDecodeError):
            pass  # dropped connection, or a response cut off inside the JSON body
        time.sleep(wait)
    raise RuntimeError(f"giving up on {url}")


def _ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def to_hourly(records):
    """Hourly means of Fingrid records: {hour: (mean, n_values, n_expected, shifted)}.

    - Duplicates (records with the same start time, compared as timestamps) are
      counted once; the last one is kept.
    - Off-grid records start at a time that is not a whole multiple of their own
      length, such as the hourly records starting at hh:05 that the API returns for
      some hours of 2016-2020. They are ignored when the hour has on-grid records.
      When it has none (about 210 hours), the off-grid records are used and the
      hour is marked ``shifted`` = 1.

    n_expected is 3600 s divided by the record length (1 for hourly data, 4 for
    15-minute data, 12 for 5-minute data)."""
    on, off = {}, {}
    for r in records:
        if r.get("value") is None:
            continue
        start = _ts(r["startTime"])
        seconds = (_ts(r["endTime"]) - start).total_seconds() if r.get("endTime") else 3600
        if seconds <= 0:
            continue
        (off if start.timestamp() % seconds else on)[start] = (r["value"], seconds)
    hours_on = {s.replace(minute=0, second=0, microsecond=0) for s in on}
    sums, counts, expected, shifted = defaultdict(float), defaultdict(int), {}, {}
    for source, is_off in ((on, 0), (off, 1)):
        for start, (value, seconds) in source.items():
            h = start.replace(minute=0, second=0, microsecond=0)
            if is_off and h in hours_on:
                continue
            sums[h] += value; counts[h] += 1; shifted[h] = is_off
            expected[h] = max(expected.get(h, 1), max(1, round(3600 / seconds)))
    return {h: (sums[h] / counts[h], counts[h], expected[h], shifted[h]) for h in sums}


def fetch(dataset, start, end, key):
    records, page = [], 1
    while True:
        q = urllib.parse.urlencode({"startTime": start, "endTime": end, "format": "json",
                                    "pageSize": 20000, "page": page, "sortOrder": "asc"})
        d = get(API.format(id=dataset) + "?" + q, key)
        records += d["data"]
        pag = d.get("pagination", {})
        print(dataset, start[:7], "page", page, "of", pag.get("lastPage"), file=sys.stderr)
        if not pag.get("nextPage"):
            break
        page += 1
        time.sleep(2.5)
    return records


def main(datasets=None, out_dir="data/derived", first_year=2016, last=None):
    key = os.environ["FINGRID_API_KEY"]
    last = last or "2026-12-01T00:00:00Z"
    for dataset in datasets or DATASETS:
        name = DATASETS[dataset]
        records = []
        # One request per month: for a whole year of 5-minute data the API stops
        # after two pages (40,000 records) without saying so.
        for y in range(first_year, int(last[:4]) + 1):
            for m in range(1, 13):
                s = f"{y}-{m:02d}-01T00:00:00Z"
                e = min(f"{y + m // 12}-{m % 12 + 1:02d}-01T00:00:00Z", last)
                if s >= e:
                    break
                records += fetch(dataset, s, e, key)
                time.sleep(2.5)
        rows = to_hourly(records)
        path = os.path.join(out_dir, f"fingrid_{dataset}_{name}.csv.gz")
        with gzip.open(path, "wt", newline="") as f:
            w = csv.writer(f)
            w.writerow(["ts_utc", name, "n_values", "n_expected", "shifted"])
            for h in sorted(rows):
                w.writerow([h.strftime("%Y-%m-%dT%H:%M:%SZ"), round(rows[h][0], 2), *rows[h][1:]])
        print(path, len(rows), file=sys.stderr)


if __name__ == "__main__":
    main([int(a) for a in sys.argv[1:]] or None)
