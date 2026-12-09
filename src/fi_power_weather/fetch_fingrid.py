"""Download Fingrid open data datasets (hourly means) to data/derived/ (CC BY 4.0, committed).

Needs FINGRID_API_KEY in the environment (free key: data.fingrid.fi).
Datasets: 124 electricity consumption in Finland, 75 wind power generation.
Before 13.6.2023 Fingrid publishes hourly values, after that 15-minute values;
both are averaged to hourly means (UTC, labelled by the hour's start).
"""
import csv, gzip, json, os, sys, time, urllib.parse, urllib.request
from collections import defaultdict
from datetime import datetime, timedelta, timezone

DATASETS = {124: "consumption_mw", 75: "wind_mw"}
API = "https://data.fingrid.fi/api/datasets/{id}/data"


def get(url, key, tries=8):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"x-api-key": key, "User-Agent": "fi-power-weather"})
            return json.load(urllib.request.urlopen(req, timeout=120))
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(3 * (i + 1)); continue
            raise
    raise RuntimeError(f"giving up on {url}")


def fetch(dataset, start, end, key):
    sums, counts = defaultdict(float), defaultdict(int)
    page = 1
    while True:
        q = urllib.parse.urlencode({"startTime": start, "endTime": end, "format": "json",
                                    "pageSize": 20000, "page": page, "sortOrder": "asc"})
        d = get(API.format(id=dataset) + "?" + q, key)
        for r in d["data"]:
            t = datetime.fromisoformat(r["startTime"].replace("Z", "+00:00"))
            h = t.replace(minute=0, second=0, microsecond=0)
            sums[h] += r["value"]; counts[h] += 1
        pag = d.get("pagination", {})
        print(dataset, start[:7], "page", page, "of", pag.get("lastPage"), file=sys.stderr)
        if not pag.get("nextPage"):
            break
        page += 1
        time.sleep(2.5)
    return {h: (sums[h] / counts[h], counts[h]) for h in sums}


def main(out_dir="data/derived", first_year=2016, last=None):
    key = os.environ["FINGRID_API_KEY"]
    last = last or "2026-12-01T00:00:00Z"
    for dataset, name in DATASETS.items():
        rows = {}
        for y in range(first_year, int(last[:4]) + 1):
            s = f"{y}-01-01T00:00:00Z"
            e = min(f"{y + 1}-01-01T00:00:00Z", last)
            if s >= e:
                break
            rows.update(fetch(dataset, s, e, key))
            time.sleep(2.5)
        path = os.path.join(out_dir, f"fingrid_{dataset}_{name}.csv.gz")
        with gzip.open(path, "wt", newline="") as f:
            w = csv.writer(f)
            w.writerow(["ts_utc", name, "n_values"])
            for h in sorted(rows):
                w.writerow([h.strftime("%Y-%m-%dT%H:%M:%SZ"), round(rows[h][0], 2), rows[h][1]])
        print(path, len(rows), file=sys.stderr)


if __name__ == "__main__":
    main()
