# fi-power-weather

[![CI](https://github.com/MedalKing/fi-power-weather/actions/workflows/ci.yml/badge.svg)](https://github.com/MedalKing/fi-power-weather/actions/workflows/ci.yml)

How weather drives Finland's electricity consumption and day-ahead prices, 2016 to November 2026, with a day-ahead forecast of hourly consumption.

The project joins four hourly series (95,688 hours each):
- **Consumption and wind power:** Fingrid open data.
- **Day-ahead prices:** the Finnish bidding zone.
- **Temperature:** from my [FMI weather lakehouse](https://github.com/MedalKing/fmi-weather-lakehouse), a Databricks pipeline over about 200 Finnish Meteorological Institute stations. Only readings that passed its quality checks are used.

Every figure and number below comes from one script, `python -m fi_power_weather.analysis`, and is also saved to [`results/results.json`](results/results.json).

## Findings

### 1. Each degree colder adds about 170 MW of consumption

![Daily consumption against daily mean temperature, 2023–2025](docs/images/heating-curve.png)

- **The slope:** on days below 12 °C (737 of the 1,096 days in 2023–2025), each degree colder adds **173 MW** of average consumption. That is 1.7 % of the average on those days.
- **Above about 12 °C** the curve is flat: heating is off.
- **Temperature measure:** the mean of the stations south of 64° N, where most people and most electricity use are.

### 2. Price depends on temperature and wind together

![Median day-ahead price by temperature band and wind output quartile](docs/images/price-temperature-wind.png)

The figure covers January 2024 to November 2026.
- **Cold and calm:** below −10 °C with little wind, the median price is **€148/MWh**.
- **Cold but windy:** at the same temperatures with the most wind, it is **€81/MWh**.
- **Mild and windy:** above 0 °C with the most wind, the median falls to **€3–5/MWh**.

Both matter at once: in every temperature band the median price falls steadily as wind output rises, and in every wind band it rises as it gets colder.

### 3. More wind brought negative prices

![Mean wind output and share of negative-price hours by year](docs/images/yearly-wind-negative-prices.png)

- **Wind output:** the average grew from 0.33 GW in 2016 to 2.46 GW in 2025.
- **Negative prices:** they were almost unknown before 2023. Then 5.3 % of hours had one in 2023, **8.3 % in 2024** and 5.3 % in 2025.
- **2026 so far:** January to November 2026 has only 0.7 %, although wind output kept growing. This project doesn't explain that.
  - One likely factor: since October 2025 the day-ahead market trades 15-minute products, and the prices used here are hourly means of them. Averaging hides short negative spells.
  - More demand that runs when power is cheap could be another. Neither has been checked here.

### 4. A day-ahead forecast of hourly consumption

**Setup:** the forecast for day D is made at **12:00 Finnish time on day D−1**, an hour before the day-ahead auction closes (12:00 CET), for all 24 hours of D. Only data known by then is used:
- consumption from 48 hours or more before the target hour (a test checks this);
- the calendar, including Finnish public holidays;
- temperature, in two versions:
  - **observed:** the actual temperature of the hour, as a stand-in for a perfect weather forecast, so it is an upper bound;
  - **naive:** the temperature 48 hours earlier, which anyone has at noon on D−1.

  A real weather forecast for the next day lands between the two.

**Training and testing:** the models are trained on 2017–2024 and tested on 2025 and on January–November 2026. They are retrained at the start of every test month, as a model in use would be, on the data known at noon on the day before the month's first day (so up to the end of its D−2; a test checks this).

| Test period | Model | Temperature | MAE (MW) | MAPE | Bias (MW) |
| --- | --- | --- | ---: | ---: | ---: |
| 2025 | same hour last week | – | 556 | 5.6 % | −23 |
| 2025 | linear (ridge) | observed | 367 | 3.8 % | −130 |
| 2025 | gradient boosting | observed | **348** | **3.5 %** | −141 |
| 2025 | gradient boosting | naive | 399 | 4.0 % | −44 |
| 2026 Jan–Nov | same hour last week | – | 681 | 6.6 % | −9 |
| 2026 Jan–Nov | linear (ridge) | observed | 447 | 4.5 % | −176 |
| 2026 Jan–Nov | gradient boosting | observed | **426** | **4.1 %** | −221 |
| 2026 Jan–Nov | gradient boosting | naive | 472 | 4.5 % | −213 |

![Forecasts in the week of the 2026 consumption peak](docs/images/forecast-peak-week.png)

**What the results show:**
- **Temperature is worth having:** the models cut the error of "same hour last week" by more than a third. Even the naive temperature keeps most of that gain.
- **The models under-forecast:** they predict too little, by about 140 MW in 2025 and 220 MW in 2026.
  - **When:** the gap is largest at night (00–06) and in the cold months.
  - **The 2026 peak:** on 9 January 2026 consumption reached a record 15.5 GW at about −16 °C, and the model under-forecast 8–10 January by 1.2–1.5 GW on average (up to 1.8 GW in a single hour).
  - **It isn't a lack of cold days in training:** the training years include colder days, down to −23 °C. One explanation that fits is that consumption at a given temperature has grown faster than the training history; mean consumption rose by 270 MW in 2024 and 320 MW in 2025.
  - **Why:** I haven't found the cause. Load that has to be forecast directly would need a feature for it, for example price-responsive demand such as electric boilers. Fixing this bias is the obvious next step.

## How the data is handled

- **Time:** every series is joined on UTC hours.
  - **Calendar features:** daily figures and features use the Finnish calendar (Europe/Helsinki), so daylight saving is handled.
  - **15-minute data:** Fingrid publishes it from 13 June 2023 on. It is averaged to hourly means. Duplicate records are counted once. For about 500 hours of 2016–2020 the API also returns an hourly record starting five minutes past the hour next to the regular one; it is ignored. About 210 hours have only such a shifted record, which is then used and flagged (`shifted`). Each hour keeps how many values it had and how many a complete hour has. About 370 consumption hours and 365 wind hours are partial (mostly 3 of 4 quarters) and are kept as the mean of what they have; `results.json` lists the counts.
- **Revised data:** the series were downloaded in December 2026, so they are Fingrid's final values, which may differ slightly from what was published by noon on D−1.
- **Gaps stay gaps:** 167 hours of consumption and 191 hours of wind are missing, and nothing is filled in.
  - **Two-day inputs:** the forecast's 24-hour averages ending 48 hours before the target hour need at least 20 of their 24 hours.
  - **Forecast:** a test hour is skipped if any of its inputs is missing.
- **Temperature quality:** only station readings without a quality flag from the lakehouse's checks are used.

## Run it

```bash
py -3.12 -m venv .venv && . .venv/Scripts/activate    # Git Bash; Linux/macOS: python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.lock && pip install --no-deps -e .   # the exact versions results/ was made with
pytest && ruff check src tests
python -m fi_power_weather.fetch_prices                # day-ahead prices -> data/raw/ (not committed, see below)
python -m fi_power_weather.analysis                    # figures -> docs/images/, numbers -> results/
```

The consumption, wind and temperature series are committed under `data/derived/`, so the analysis runs without API keys. It does need the prices, which are not committed, so CI runs the tests and lint but not the analysis. `results.json` records the Python and package versions it was made with. To refresh them:
- **Fingrid:** run `python -m fi_power_weather.fetch_fingrid` with a free key from [data.fingrid.fi](https://data.fingrid.fi) in `FINGRID_API_KEY`.
- **Temperature:** run `python -m fi_power_weather.export_temperature <warehouse-id>` with `DATABRICKS_HOST` and `DATABRICKS_TOKEN` for the lakehouse workspace.

## Data and licences

- **Fingrid**, datasets 124 (electricity consumption in Finland) and 75 (wind power generation): [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Hourly means of them are in `data/derived/`.
- **Finnish Meteorological Institute** station observations: [CC BY 4.0](https://en.ilmatieteenlaitos.fi/open-data-licence). They are processed in [fmi-weather-lakehouse](https://github.com/MedalKing/fmi-weather-lakehouse), and hourly means by region are in `data/derived/`.
- **Day-ahead prices** for the Finnish bidding zone (EUR/MWh, VAT 0): Nord Pool owns this data. It is fetched from the [sahkotin.fi](https://sahkotin.fi) API, which republishes it. It is not stored in this repository.

Code: [MIT](LICENSE).

## How this was built

I built this with AI coding agents under my direction. I chose:
- the questions;
- the forecast setup, including what is known at noon on D−1;
- the checks for leakage;
- what to report, including the bias and the open questions.
