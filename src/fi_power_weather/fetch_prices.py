"""Download Finnish day-ahead prices (EUR/MWh, VAT 0) to data/raw/.

Source: sahkotin.fi API, which republishes Nord Pool day-ahead prices for the
Finnish bidding zone. Nord Pool owns the price data, so it is not committed to
this repository; run this script to fetch it. Since 1.10.2025 the day-ahead
market has 15-minute products; the API returns hourly means.
"""
import csv, json, sys, urllib.request

URL = "https://sahkotin.fi/prices?start={start}&end={end}"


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
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ts_utc", "price_eur_mwh"])
        w.writerows([r["date"], r["value"]] for r in rows)


if __name__ == "__main__":
    main()
