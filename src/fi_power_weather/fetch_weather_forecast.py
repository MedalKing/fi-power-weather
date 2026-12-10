"""Download archived day-ahead temperature forecasts for southern Finland from Open-Meteo.

The consumption forecast is made at 12:00 on D-1, so a deployed model gets a weather
forecast, not the observed temperature. This fetches, for 14 towns south of 64 N, the
ECMWF IFS (0.25 deg) 2 m temperature from Open-Meteo's Previous Runs API:

- ``temperature_2m``: stitched from the newest runs, lead time 0-6 h (close to the analysis);
- ``temperature_2m_previous_day1``: from runs about 24 h before the hour (lead about 24-30 h);
- ``temperature_2m_previous_day2``: from runs about 48 h before the hour (lead about 48-54 h).

A forecast for D made at 12:00 on D-1 comes from the 00 UTC run of D-1, with lead times of
about 22-46 h. Day 2 uses runs that were all out before then, so it is usable (if a little
old). Day 1 uses, for most hours of D, runs made after noon on D-1, so it is optimistic.

The towns are not the FMI stations behind ``temp_south_c``; forecast.station_correction
corrects the forecast toward the station mean using past observations only. The result is
committed as
data/derived/openmeteo_temp_south.csv.gz (Open-Meteo, CC BY 4.0; ECMWF open data, CC BY 4.0).
"""
import csv
import gzip
import json
import sys
import urllib.request
from pathlib import Path

URL = ("https://previous-runs-api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
       "&hourly=temperature_2m,temperature_2m_previous_day1,temperature_2m_previous_day2"
       "&start_date={start}&end_date={end}&timezone=GMT&models=ecmwf_ifs025")
TOWNS = {  # name: (latitude, longitude), all south of 64 N like temp_south_c
    "Helsinki": (60.17, 24.94), "Turku": (60.45, 22.27), "Tampere": (61.50, 23.76), "Lahti": (60.98, 25.66),
    "Pori": (61.48, 21.80), "Jyväskylä": (62.24, 25.75), "Kuopio": (62.89, 27.68), "Joensuu": (62.60, 29.76),
    "Lappeenranta": (61.06, 28.19), "Vaasa": (63.10, 21.62), "Seinäjoki": (62.79, 22.84), "Mikkeli": (61.69, 27.27),
    "Kokkola": (63.84, 23.13), "Hämeenlinna": (61.00, 24.46)}
COLS = {"temperature_2m": "om_temp_c", "temperature_2m_previous_day1": "om_temp_day1_c",
        "temperature_2m_previous_day2": "om_temp_day2_c"}


def town_mean(locations):
    """Mean over towns of each forecast, per UTC hour; an hour missing in any town is dropped."""
    times = locations[0]["hourly"]["time"]
    rows = []
    for i, t in enumerate(times):
        vals = {out: [loc["hourly"][src][i] for loc in locations] for src, out in COLS.items()}
        if any(v is None for vs in vals.values() for v in vs):
            print(f"warning: {t} incomplete in some town, dropped", file=sys.stderr)
            continue
        rows.append([t + ":00Z"] + [round(sum(vs) / len(vs), 3) for vs in vals.values()])
    return rows


def main(start="2024-12-01", end="2026-11-30", out="data/derived/openmeteo_temp_south.csv.gz"):
    lat = ",".join(f"{v[0]}" for v in TOWNS.values())
    lon = ",".join(f"{v[1]}" for v in TOWNS.values())
    req = urllib.request.Request(URL.format(lat=lat, lon=lon, start=start, end=end), headers={"User-Agent": "fi-power-weather"})
    locations = json.load(urllib.request.urlopen(req, timeout=300))
    if len(locations) != len(TOWNS) or any(loc["hourly"]["time"] != locations[0]["hourly"]["time"] for loc in locations):
        raise ValueError("unexpected response: towns or hours do not line up")
    rows = town_mean(locations)
    print(f"{len(rows)} hours of {len(locations[0]['hourly']['time'])}", file=sys.stderr)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(out, "wt", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ts_utc", *COLS.values()])
        w.writerows(rows)


if __name__ == "__main__":
    main()
