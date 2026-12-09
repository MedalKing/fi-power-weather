# fi-power-weather

[![CI](https://github.com/MedalKing/fi-power-weather/actions/workflows/ci.yml/badge.svg)](https://github.com/MedalKing/fi-power-weather/actions/workflows/ci.yml)

How weather drives Finland's electricity consumption and day-ahead prices, 2016 to November 2026, with a day-ahead forecast of hourly consumption.

The project joins hourly series on one grid of 95,688 UTC hours (a few hours of some series are missing):
- **Consumption and wind power:** Fingrid open data, plus Fingrid's day-ahead forecasts of both.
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
- optionally **Fingrid's day-ahead wind power forecast**, which Fingrid publishes at 12:00 on D−1, so it is a real input;
- temperature, in three versions:
  - **observed:** the actual temperature of the hour, as a stand-in for a perfect weather forecast, so it is an upper bound;
  - **naive:** the temperature 48 hours earlier, which anyone has at noon on D−1;
  - **none:** no temperature input.

  A real weather forecast for the next day lands between naive and observed.

**Training and testing:** the models are trained on 2017–2024 and tested on 2025 and on January–November 2026. They are retrained at the start of every test month, as a model in use would be, on the data known at noon on the day before the month's first day (a test checks this). Every row below is scored on the same hours. 2025 is a full year and 2026 lacks December, so the two periods aren't directly comparable.

**The benchmark** is Fingrid's own day-ahead consumption forecast, published at the same time (12:00 on D−1) and made with real weather forecasts.

Gradient boosting (the linear model is worse in every version except one; all rows are in [`results/forecast_scores.csv`](results/forecast_scores.csv)):

| Test period | Model and inputs | MAE (MW) | RMSE (MW) | MAPE | Bias (MW) | Peak-hour MAE (MW) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 2025 | same hour last week | 556 | 737 | 5.6 % | −23 | 585 |
| 2025 | same hour two days earlier | 521 | 670 | 5.4 % | −10 | 581 |
| 2025 | **Fingrid's forecast** | **261** | **331** | **2.7 %** | −49 | **332** |
| 2025 | no temperature | 400 | 530 | 4.0 % | −47 | 443 |
| 2025 | naive temperature | 398 | 524 | 4.0 % | −42 | 436 |
| 2025 | naive temperature + wind forecast | 377 | 496 | 3.8 % | −33 | 409 |
| 2025 | observed temperature | 349 | 447 | 3.5 % | −143 | 418 |
| 2025 | observed temperature + wind forecast | 305 | 385 | 3.1 % | −88 | 356 |
| 2026 Jan–Nov | same hour last week | 681 | 918 | 6.6 % | −9 | 710 |
| 2026 Jan–Nov | same hour two days earlier | 571 | 755 | 5.7 % | 7 | 630 |
| 2026 Jan–Nov | **Fingrid's forecast** | **327** | **428** | **3.2 %** | −52 | **410** |
| 2026 Jan–Nov | no temperature | 482 | 673 | 4.6 % | −196 | 570 |
| 2026 Jan–Nov | naive temperature | 471 | 650 | 4.5 % | −211 | 571 |
| 2026 Jan–Nov | naive temperature + wind forecast | 451 | 656 | 4.2 % | −179 | 531 |
| 2026 Jan–Nov | observed temperature | 424 | 556 | 4.1 % | −220 | 522 |
| 2026 Jan–Nov | observed temperature + wind forecast | 337 | 446 | 3.3 % | −134 | 408 |

![Forecasts in the week of the 2026 consumption peak](docs/images/forecast-peak-week.png)

**What the results show:**
- **Fingrid's forecast is clearly better.** Even with a perfect temperature forecast and the wind forecast, this model only roughly matches it (305 against 261 MW in 2025, 337 against 327 MW in 2026). With a realistic temperature input it would be further behind.
- **Most of the gain over "same hour last week" comes from the 48-hour lags and the calendar, not from temperature.** The naive temperature adds almost nothing over no temperature (2–11 MW). The value of temperature is in a forecast of it: observed temperature cuts MAE by about another 50 MW.
- **Wind matters as much as temperature.** Adding Fingrid's wind forecast cuts MAE by 44 MW in 2025 and 87 MW in 2026 with observed temperature, and by about 20 MW with naive temperature.
- **The models under-forecast, and the error follows wind and low prices.** Gradient boosting with observed temperature predicts 143 MW too little in 2025 and 220 MW in 2026. Split by the wind and price of the hour (known only afterwards, so this is diagnosis, not an input):

  | Mean error (MW), observed temperature | 2025 | 2026 Jan–Nov |
  | --- | ---: | ---: |
  | calmest quarter of hours → windiest quarter | +202 → −487 | +124 → −688 |
  | price 0–10 €/MWh | −359 | −491 |
  | price above 100 €/MWh | +307 | +109 |

  - Windy, cheap hours have more consumption than the model expects. One explanation that fits is demand that runs when power is cheap: electric boilers in district heating, flexible industry and batteries. Fingrid's consumption is production plus net imports, so all of it counts. This hasn't been verified.
  - The wind forecast removes part of this (2026 windiest quarter: −688 → −395 MW; bias −220 → −134 MW), but not all of it. The model can't know the price at noon on D−1.
  - The split by hour of day is small (2026: −246 MW at night, −216 MW in the day). In 2025 the model over-forecasts the hours below −10 °C (+145 MW), and the months with the most under-forecast (March, November and December) are windy months.
- **The 2026 peak:** the highest hour since 2016 in this data was 8 January 2026 at 17:00 Finnish time, 15,459 MW at −14.5 °C, and the highest day was 9 January. On 8–10 January the model with observed temperature under-forecast by 1,351 MW on average (1,778 MW in the worst hour).
  - **It isn't a lack of cold days in training:** 2017–2024 includes hours down to −23.9 °C, colder than any hour in 2026 (−22.0 °C).
  - **Gradient boosting can't forecast above what it has seen:** the highest hour in 2017–2024 was 14,996 MW, and the model's highest forecast for 2026 was 14,108 MW. Fingrid's highest was 14,376 MW.
  - **Consumption has grown:** the yearly mean rose from 9.07 GW in 2023 to 9.33 GW in 2024 and 9.65 GW in 2025, so consumption at a given temperature is higher than in most of the training years.

`results.json` saves every number in this section; a test checks the table against it.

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

- **Fingrid**, datasets 124 (electricity consumption in Finland), 75 (wind power generation), 165 (electricity consumption forecast, updated once a day) and 246 (wind power generation forecast, updated once a day): [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Hourly means of them are in `data/derived/`.
- **Finnish Meteorological Institute** station observations: [CC BY 4.0](https://en.ilmatieteenlaitos.fi/open-data-licence). They are processed in [fmi-weather-lakehouse](https://github.com/MedalKing/fmi-weather-lakehouse), and hourly means by region are in `data/derived/`.
- **Day-ahead prices** for the Finnish bidding zone (EUR/MWh, VAT 0): Nord Pool owns this data. It is fetched from the [sahkotin.fi](https://sahkotin.fi) API, which republishes it. It is not stored in this repository.

Code: [MIT](LICENSE).

## How this was built

I built this with AI coding agents under my direction. I chose:
- the questions;
- the forecast setup, including what is known at noon on D−1;
- the checks for leakage;
- what to report, including the bias and the open questions.
