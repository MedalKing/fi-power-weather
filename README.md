# fi-power-weather

[![CI](https://github.com/MedalKing/fi-power-weather/actions/workflows/ci.yml/badge.svg)](https://github.com/MedalKing/fi-power-weather/actions/workflows/ci.yml)

How weather drives Finland's electricity consumption and day-ahead prices, 2016 to November 2026, with a day-ahead forecast of hourly consumption.

**In short:**
- **Weather sets both demand and price.** Each degree colder adds about 180 MW of consumption. Each GW of wind lowers the day-ahead price by about €21/MWh at the same consumption. Cold, calm hours have a median price of €148/MWh.
- **Wind is losing value.** Wind earned 93–97 % of the average price in 2016–2019 and 55 % in 2025. 2026 recovered to 65 % as negative prices nearly vanished, and the 15-minute market isn't the reason.
- **The forecast is 5 % behind Fingrid's.** A day-ahead consumption forecast with real weather and wind forecasts has an MAE of 342 MW against Fingrid's 327 MW in 2026. It under-forecasts, and predicting the change from the last known day halves that bias. Next steps: adopt that change, and price the remaining error with imbalance prices.

The project joins hourly series on one grid of 95,688 UTC hours (a few hours of some series are missing):
- **Consumption and wind power:** Fingrid open data, plus Fingrid's day-ahead forecasts of both.
- **Day-ahead prices:** the Finnish bidding zone.
- **Temperature forecasts:** archived ECMWF forecasts for 2025–2026 from [Open-Meteo](https://open-meteo.com).
- **Temperature:** from my [FMI weather lakehouse](https://github.com/MedalKing/fmi-weather-lakehouse), a Databricks pipeline over about 200 Finnish Meteorological Institute stations. Only readings that passed its quality checks are used.

Every figure and number below comes from one script, `python -m fi_power_weather.analysis`, and is also saved to [`results/results.json`](results/results.json).

## Findings

### 1. Each degree colder adds about 180 MW of consumption

![Daily consumption against daily mean temperature, 2023–2025](docs/images/heating-curve.png)

- **The fit:** flat above a breakpoint and a straight line below it, with one breakpoint and one slope for 2023–2025 and a separate level for each year. The breakpoint is estimated from the data at **13 °C** (12.25–13.5 °C when each year is fitted alone). Below it (773 of the 1,096 days), each degree colder adds **183 MW** of average consumption, 1.8 % of the average on those days.
- **The whole curve moved up:** the flat part sits at 7.49 GW in 2023, 7.84 GW in 2024 and 8.35 GW in 2025.
- **Compared with the training years:** holding that breakpoint and slope fixed, the temperature-adjusted mean consumption was 7.7–8.2 GW in every year 2017–2021, fell to 7.5 GW in 2022–2023 (the energy crisis) and rose to 8.35 GW in 2025, above every year from 2017 on. This assumes the slope stayed the same over the years.
- **Temperature measure:** the mean of the stations south of 64° N, where most people and most electricity use are.

### 2. Price depends on temperature and wind together

![Median day-ahead price by temperature band and wind output quartile](docs/images/price-temperature-wind.png)

The figure covers January 2024 to November 2026.
- **Cold and calm:** below −10 °C with little wind, the median price is **€148/MWh**.
- **Cold but windy:** at the same temperatures with the most wind, it is **€81/MWh**.
- **Mild and windy:** above 0 °C with the most wind, the median falls to **€3–5/MWh**.

Both matter at once: in every temperature band the median price falls steadily as wind output rises, and in every wind band it rises as it gets colder.

### 3. More wind brought negative prices

![Mean wind output, share of negative-price hours and mean day-ahead price by year](docs/images/yearly-wind-negative-prices.png)

- **Wind output:** the average grew from 0.33 GW in 2016 to 2.46 GW in 2025.
- **Mean price:** €32–47/MWh in 2016–2019, a peak of €154/MWh in the 2022 energy crisis, €40/MWh in 2025 and €60/MWh in January–November 2026.
- **Negative prices:** they were almost unknown before 2023. Then 5.3 % of hours had one in 2023, **8.3 % in 2024** and 5.3 % in 2025.
- **2026 so far:** January to November 2026 has only 0.7 %, although wind output kept growing. Section 5 looks at why.

### 4. A day-ahead forecast of hourly consumption

**Setup:** the forecast for day D is made at **12:00 Finnish time on day D−1**, an hour before the day-ahead auction closes (12:00 CET = 13:00 Finnish time), for all 24 hours of D. Only data known by then is used:
- consumption from 48 hours or more before the target hour (a test checks this);
- the calendar, including Finnish public holidays;
- temperature, in four versions:
  - **observed:** the actual temperature of the hour, as a stand-in for a perfect weather forecast, so it is an upper bound;
  - **temperature forecast:** an archived ECMWF forecast, as a deployed model would get. The model is trained on observed temperature and given the forecast only when predicting. Open-Meteo's archive has forecasts made about one day and about two days before each hour; a forecast made at noon on D−1 is between one and two days old for the hours of D. The table shows the two-day-old one, the more pessimistic of the two. To keep the temperature measure the same, the forecast's error (older forecast minus the newest one, averaged over 14 towns south of 64° N) is added to the observed station mean;
  - **naive:** the temperature 48 hours earlier, which anyone has at noon on D−1;
  - **none:** no temperature input.
- optionally wind, in two versions:
  - **wind forecast:** Fingrid's day-ahead wind power forecast. Fingrid says it is made at 12:00 EET on D−1. That is 12:00 Finnish time in winter; if EET is meant literally, it is 13:00 in summer, at the auction close and an hour after this forecast's stated time. So in summer it is usable for a forecast made at gate closure, not for one made at noon;
  - **observed wind:** the measured output of the hour, the perfect-wind upper bound.

**Training and testing:** the models are trained on 2017–2024 and tested on 2025 and on January–November 2026. They are retrained at the start of every test month, as a model in use would be, on the data known at noon on the day before the month's first day (a test checks this). Every row below is scored on the same hours. 2025 is a full year and 2026 lacks December, so the two periods aren't directly comparable.

**The benchmark** is Fingrid's own day-ahead consumption forecast, published on the same schedule as its wind forecast and made with real weather forecasts.

Gradient boosting. On MAE the linear model is worse in every version except one; on RMSE it is better in some. All rows are in [`results/forecast_scores.csv`](results/forecast_scores.csv).

| Test period | Model and inputs | MAE (MW) | RMSE (MW) | MAPE | Bias (MW) | Peak-hour MAE (MW) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 2025 | same hour last week | 556 | 737 | 5.6 % | −23 | 585 |
| 2025 | same hour two days earlier | 521 | 670 | 5.4 % | −10 | 581 |
| 2025 | **Fingrid's forecast** | **261** | **331** | **2.7 %** | −49 | **332** |
| 2025 | no temperature | 403 | 532 | 4.1 % | −44 | 448 |
| 2025 | naive temperature | 399 | 524 | 4.0 % | −44 | 437 |
| 2025 | naive temperature + wind forecast | 381 | 499 | 3.9 % | −39 | 415 |
| 2025 | observed temperature | 348 | 447 | 3.5 % | −141 | 417 |
| 2025 | observed temperature + wind forecast | 307 | 389 | 3.1 % | −87 | 360 |
| 2025 | observed temperature + observed wind | 307 | 389 | 3.1 % | −89 | 351 |
| 2025 | temperature forecast, 2 days old | 350 | 452 | 3.6 % | −139 | 425 |
| 2025 | temperature forecast, 2 days old + wind forecast | 309 | 395 | 3.2 % | −84 | 367 |
| 2026 Jan–Nov | same hour last week | 681 | 918 | 6.6 % | −9 | 710 |
| 2026 Jan–Nov | same hour two days earlier | 571 | 755 | 5.7 % | 7 | 630 |
| 2026 Jan–Nov | **Fingrid's forecast** | **327** | **428** | **3.2 %** | −52 | **410** |
| 2026 Jan–Nov | no temperature | 482 | 675 | 4.6 % | −195 | 571 |
| 2026 Jan–Nov | naive temperature | 472 | 652 | 4.5 % | −213 | 574 |
| 2026 Jan–Nov | naive temperature + wind forecast | 446 | 643 | 4.2 % | −177 | 526 |
| 2026 Jan–Nov | observed temperature | 426 | 558 | 4.2 % | −221 | 523 |
| 2026 Jan–Nov | observed temperature + wind forecast | 337 | 445 | 3.3 % | −132 | 407 |
| 2026 Jan–Nov | observed temperature + observed wind | 331 | 436 | 3.2 % | −121 | 400 |
| 2026 Jan–Nov | temperature forecast, 2 days old | 432 | 566 | 4.2 % | −229 | 529 |
| 2026 Jan–Nov | temperature forecast, 2 days old + wind forecast | 342 | 453 | 3.3 % | −138 | 415 |

![Forecasts in the week of the 2026 consumption peak](docs/images/forecast-peak-week.png)

**What the results show:**
- **Fingrid's forecast is clearly better.** With a real temperature forecast and the wind forecast, this model is 18 % worse in 2025 (309 against 261 MW) and 5 % worse in 2026 (342 against 327 MW). At the daily peak hour it is close to Fingrid in 2026 (415 against 410 MW).
- **A real temperature forecast costs almost nothing over a perfect one.** Replacing observed temperature with the two-day-old forecast adds 2 MW of MAE in 2025 and 6 MW in 2026 (with the wind forecast: 2 and 5 MW); the one-day-old forecast gives almost the same (349 and 433 MW). The forecast of a regional mean temperature is good: its error against the newest forecast is 0.55 °C on average two days ahead (0.43 °C one day ahead). That leaves out the newest forecast's own error, so this understates the real error a little, but not enough to change the conclusion: the gap to Fingrid is not about the weather forecast.
- **Most of the gain over "same hour last week" comes from the 48-hour lags and the calendar, not from temperature.** The naive temperature adds almost nothing over no temperature (3–10 MW). The value of temperature is in a forecast of it: the temperature forecast cuts MAE by about another 40–50 MW.
- **Wind matters as much as temperature, and Fingrid's wind forecast is nearly as good as knowing the wind.** With observed temperature, the wind forecast cuts MAE by 42 MW in 2025 and 90 MW in 2026. Observed wind would cut it to 307 and 331 MW, almost the same.
- **The models under-forecast, and the error follows wind and low prices.** Gradient boosting with observed temperature predicts 141 MW too little in 2025 and 221 MW in 2026. Split by the wind and price of the hour (known only afterwards, so this is diagnosis, not an input):

  | Mean error (MW), observed temperature | 2025 | 2026 Jan–Nov |
  | --- | ---: | ---: |
  | calmest quarter of hours → windiest quarter | +202 → −484 | +126 → −688 |
  | price 0–10 €/MWh | −355 | −490 |
  | price above 100 €/MWh | +304 | +105 |

  - Windy, cheap hours have more consumption than the model expects. One explanation that fits is demand that runs when power is cheap: electric boilers in district heating, flexible industry and batteries. Another, smaller one is that wind makes buildings lose heat faster. Fingrid's consumption is production plus net imports, so all of it counts. Neither has been verified.
  - The wind forecast removes part of this (2026 windiest quarter: −688 → −393 MW; bias −221 → −132 MW), and observed wind removes no more (−121 MW). The rest follows price, which the model can't know at noon on D−1.
  - The split by hour of day is small (2026: −249 MW at night, −217 MW in the day). The worst months are December, November and April in 2025, and March, November and January in 2026. In 2025 the model over-forecasts the hours below −10 °C (+152 MW); in 2026 it under-forecasts them (−336 MW).
- **The 2026 peak:** the highest hour in this data, which starts in 2016, was 8 January 2026 at 17:00 Finnish time: 15,459 MW at −14.5 °C (the previous highest was 15,105 MW). The highest day was 9 January. On 8–10 January the model with observed temperature under-forecast by 1,323 MW on average (1,814 MW in the worst hour).
  - **It isn't a lack of cold days in training:** 2017–2024 includes hours down to −23.9 °C, colder than any hour in 2026 (−22.0 °C).
  - **It isn't a cap on the model either:** its highest forecast for 2026 was 14,130 MW, well below the highest hour it was trained on (14,996 MW). It simply expected less consumption at those temperatures than there was.
  - **Consumption at a given temperature had grown:** section 1 shows the temperature-adjusted level of 2025 above every training year. A model trained mostly on lower years expects too little at the same temperature, which fits the under-forecast in 2026.

**Experiments on the bias.** `python -m fi_power_weather.experiments` changes one thing at a time in the realistic model (two-day-old temperature forecast and wind forecast), scored on the same hours ([`results/bias_experiments.csv`](results/bias_experiments.csv)):

| Experiment | 2025 MAE | 2025 bias | 2025 peak-hour MAE | 2026 MAE | 2026 bias | 2026 peak-hour MAE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| as in the table above | 309 | −84 | 367 | 342 | −138 | 415 |
| **predict the change from the last known day** | 307 | **−38** | **354** | 342 | **−64** | **399** |
| … and no day-of-year inputs | 312 | −24 | 356 | 358 | −62 | 410 |
| flags for a holiday 48 h and 168 h earlier | 308 | −78 | 360 | 342 | −135 | 411 |
| heating degrees from 13 °C instead of 17 °C | 310 | −83 | 365 | 343 | −139 | 414 |
| heating degrees from 5, 13 and 17 °C | 311 | −85 | 369 | 341 | −137 | 411 |
| drop temperature hours with fewer than 80 stations | 306 | −78 | 364 | 342 | −138 | 415 |

- **Predicting the change helps:** the model learns consumption minus the mean of the 24 hours ending 48 hours earlier, with the lags relative to that mean too. This halves the bias in both years and improves the peak hour by 13–16 MW, with the same MAE. It held with three other random seeds (bias −39 to −41 MW in 2025 and −61 to −66 MW in 2026). A model that predicts the level is pulled toward the older, lower years; one that predicts the change follows the recent level.
- **Dropping the day-of-year inputs as well** removes a little more bias but costs 16 MW of MAE in 2026.
- **The rest is noise:** rerunning the same model with other random seeds moves MAE by up to 3 MW, and the other experiments change it by less than that. Gradient boosting finds its own temperature thresholds, so the heating-degree base hardly matters. Only 33 hours in the whole data have fewer than 80 stations, and none in the test periods.
- **Not tried:** temperatures as anomalies per station, or weighted by population. Both need a new export from the lakehouse. The station network grew from about 99 to 106 stations south of 64° N in 2016–2020, which could shift the mean slightly.
- **Price:** the error split by price above is diagnosis only, to size the demand that follows price. Prices aren't known at noon on D−1, so they can't be an input.

`results.json` saves the numbers in this section. A test checks the table against `results/forecast_scores.csv`.

### 5. What wind is worth, and why negative prices nearly vanished in 2026

![Wind capture rate by year, and median price against residual load](docs/images/wind-value-residual-load.png)

- **Capture rate:** the average price wind power earned (each hour's price weighted by wind output) divided by the average price. It was 93–97 % in 2016–2019, 71–72 % in 2022–2023, 65 % in 2024 and **55 % in 2025**. In 2025 wind earned €22/MWh against an average of €40/MWh. When much wind blows at once, it pushes down the price it is paid: the more wind is built, the less each MWh is worth.
- **Residual load:** consumption minus wind is the load other plants and imports must cover. The price follows it closely in every year: a few €/MWh or less below about 5 GW, about €20–40/MWh at 7–7.5 GW, and above €100/MWh from about 10–12 GW.
- **Price effect of wind:** holding consumption, hour of day and month fixed, each GW of wind lowered the price by €20–22/MWh in every year from 2023 to 2026. That is a description of each year's market from a simple regression, not a causal estimate.
- **2026 is different at low residual load.** Below 6 GW, the median price was €4–18/MWh in 2026, against €2–4/MWh in 2025. In the 997 hours with more than 5 GW of wind, the median price was €10/MWh and 0.2 % were negative (2025: €3/MWh and 1.7 %). Hours at or below €5/MWh fell from 33 % in 2025 to 12 %. That is why the capture rate rose again.
- **It isn't the 15-minute products.** Since October 2025, 1.0 % of quarter-hour prices were negative, against 1.1 % of hourly means, and 1.2 % of hours had at least one negative quarter. Averaging to hours hides almost nothing.
- **What could explain it** (hypotheses, not checked here):
  - **More demand:** consumption was 0.34 GW higher on average than in 2025, and 0.32 GW higher in the windiest hours.
  - **More export capacity:** the Aurora Line between northern Finland and Sweden was due in late 2025, and EstLink 2 to Estonia returned in 2025 after the cable damage of December 2024.
  - **More flexible demand:** batteries and electric boilers that buy when power is cheap.
  - **Hydrology:** spring 2025 had many negative hours (13–18 % in May–June), and spring 2026 few (1–2 %). That fits a different snowmelt and hydro situation, but no hydro data is used here.

### What this means for a trader

- **The risk is in cold, calm hours.** Below −10 °C with little wind the median price is €148/MWh, against €81/MWh with the most wind. A short position on such a day is the expensive one.
- **A wind forecast is a price forecast.** Each GW of wind moves the price by about €21/MWh. Fingrid's wind forecast is nearly as good as observed wind for the consumption forecast (section 4), so it is a usable price input at gate closure.
- **Don't value wind at the baseload price.** In 2025 wind earned 55 % of it. A PPA or portfolio valued at the average price would overstate wind revenue by about 80 % (€40 against €22/MWh). The capture rate moves a lot from year to year (55 % → 65 %).
- **A biased consumption forecast costs money even when its MAE is good.** A forecast that is 140 MW short on average (the model in section 4, 2026) has to buy that energy back later in intraday or imbalance markets. Its errors are largest in windy, cheap hours and on the coldest days. Pricing this needs eSett imbalance prices, which aren't used here. Predicting the change from the last known day halves the bias at no cost in MAE.
- **15-minute products didn't create hidden negative prices.** Their value is in shaping within the hour, for batteries and flexible load. This data doesn't show it.

## How the data is handled

- **Time:** every series is joined on UTC hours.
  - **Calendar features:** daily figures and features use the Finnish calendar (Europe/Helsinki), so daylight saving is handled.
  - **15-minute data:** Fingrid publishes it from 13 June 2023 on. It is averaged to hourly means. Duplicate records are counted once. For about 500 hours of 2016–2020 the API also returns an hourly record starting five minutes past the hour next to the regular one; it is ignored. About 210 hours have only such a shifted record, which is then used and flagged (`shifted`). Each hour keeps how many values it had and how many a complete hour has. About 370 consumption hours and 365 wind hours are partial (mostly 3 of 4 quarters) and are kept as the mean of what they have; `results.json` lists the counts.
- **Revised data:** the series were downloaded in December 2026, so they are Fingrid's final values, which may differ slightly from what was published by noon on D−1.
- **Gaps stay gaps:** 167 hours of consumption and 191 hours of wind are missing, and nothing is filled in. Fingrid's wind forecast starts in December 2016 and misses about 290 more hours in 2017–2022, so the wind-forecast models train on 0.4 % fewer hours; no test hour is missing.
  - **Two-day inputs:** the forecast's 24-hour averages ending 48 hours before the target hour need at least 20 of their 24 hours.
  - **Forecast:** a test hour is skipped if any of its inputs is missing.
- **Temperature quality:** only station readings without a quality flag from the lakehouse's checks are used.

## Run it

```bash
py -3.12 -m venv .venv && . .venv/Scripts/activate    # Git Bash; Linux/macOS: python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.lock && pip install --no-deps -e .   # the exact versions results/ was made with
pytest && ruff check src tests
python -m fi_power_weather.fetch_prices                # hourly and 15-minute day-ahead prices -> data/raw/ (not committed, see below)
python -m fi_power_weather.analysis                    # figures -> docs/images/, numbers -> results/
```

The consumption, wind and temperature series are committed under `data/derived/`, so the analysis runs without API keys. It does need the prices, which are not committed, so CI runs the tests and lint but not the analysis. `results.json` records the Python and package versions it was made with. To refresh them:
- **Fingrid:** run `python -m fi_power_weather.fetch_fingrid` with a free key from [data.fingrid.fi](https://data.fingrid.fi) in `FINGRID_API_KEY`.
- **Temperature forecasts:** run `python -m fi_power_weather.fetch_weather_forecast` (no key needed).
- **Temperature:** run `python -m fi_power_weather.export_temperature <warehouse-id>` with `DATABRICKS_HOST` and `DATABRICKS_TOKEN` for the lakehouse workspace.

## Data and licences

- **Fingrid**, datasets 124 (electricity consumption in Finland), 75 (wind power generation), 165 (electricity consumption forecast, updated once a day) and 246 (wind power generation forecast, updated once a day): [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Hourly means of them are in `data/derived/`.
- **Finnish Meteorological Institute** station observations: [CC BY 4.0](https://en.ilmatieteenlaitos.fi/open-data-licence). They are processed in [fmi-weather-lakehouse](https://github.com/MedalKing/fmi-weather-lakehouse), and hourly means by region are in `data/derived/`.
- **Open-Meteo** archived forecasts ([Previous Runs API](https://open-meteo.com/en/docs/previous-runs-api), ECMWF IFS 0.25°): [CC BY 4.0](https://open-meteo.com/en/licence), weather data by [Open-Meteo.com](https://open-meteo.com), from ECMWF open data (CC BY 4.0). Hourly means over 14 towns are in `data/derived/`.
- **Day-ahead prices** for the Finnish bidding zone (EUR/MWh, VAT 0): source Nord Pool, which owns this data. They are fetched from the [sahkotin.fi](https://sahkotin.fi) API, which republishes them. The prices themselves are never stored in this repository; only statistics derived from them (yearly means, medians, shares of negative hours and the error splits) are in `results/` and the figures. What the terms say (checked December 2026, not legal advice):
  - **sahkotin.fi** ([API page](https://sahkotin.fi/api)): the free API is for non-commercial use, Nord Pool owns the spot price data, and normal queries are allowed but unnecessary load is not. Nothing on publishing results. This project is non-commercial.
  - **Nord Pool** ([day-ahead data service](https://www.nordpoolgroup.com/en/services/power-market-data-services/day-ahead-market-data/), *2026 Euronext Group Data Agreement* and its Nord Pool product terms): a licensee that redistributes the data must bind its users to internal, non-commercial use and forbid them to redistribute it. So the prices themselves must not be published here. The terms separate *derived data*, "edited … to the point that it is no longer reversible to Original Data and cannot be used as a substitute", and leave the rights in it with whoever created it. The statistics here are of that kind: a yearly mean or a median over thousands of hours can't be turned back into hourly prices. Nord Pool also asks to be named as the source, which every price figure does.
  - **If in doubt:** ask Nord Pool's data sales for written confirmation, or switch to the [ENTSO-E Transparency Platform](https://transparency.entsoe.eu), which needs a free personal API token.

**What each licence covers:**
- **Code** (`src/`, `tests/`): [MIT](LICENSE).
- **Data** in `data/derived/`: CC BY 4.0 from Fingrid, FMI and Open-Meteo, aggregated to hourly means. [`data/derived/README.md`](data/derived/README.md) lists the files and the attribution.
- **Figures and results from Fingrid and FMI data only** (`heating-curve.png`, `forecast-peak-week.png`, and the forecast and coverage numbers in `results/`): CC BY 4.0 with the same attribution.
- **Figures and statistics derived from Nord Pool prices** (`price-temperature-wind.png`, `yearly-wind-negative-prices.png`, `wind-value-residual-load.png`, the market statistics, the price statistics and the error split by price in `results/results.json`): not under CC BY 4.0. They are aggregates that can't be turned back into prices (see above), published with Nord Pool named as the source.
- Each figure carries a source line.

## How this was built

I built this with AI coding agents under my direction. I chose:
- the questions;
- the forecast setup, including what is known at noon on D−1;
- the checks for leakage;
- what to report, including the bias and the open questions.
