# fi-power-weather

[![CI](https://github.com/MedalKing/fi-power-weather/actions/workflows/ci.yml/badge.svg)](https://github.com/MedalKing/fi-power-weather/actions/workflows/ci.yml)

How weather drives Finland's electricity consumption and day-ahead prices, 2016 to November 2026, with a day-ahead forecast of hourly consumption.

**In short:**
- **Weather sets both demand and price.** Each degree colder adds about 180 MW of consumption. In 2024 to November 2026, cold, calm hours had a median day-ahead price of €148/MWh, and one in ten was above €315/MWh. More wind goes with lower prices: about €21/MWh less per GW on average, €7–11 when other plants have little load left to cover and €22–45 when they have much.
- **Wind is losing value.** Wind earned 93–97 % of the average price in 2016–2019 and 55 % in 2025. It earned 65.5 % in January–November 2026, as negative prices nearly vanished. Averaging 15-minute prices to hours doesn't explain that.
- **The forecast is 4–21 % behind Fingrid's.** A day-ahead consumption forecast with real temperature and wind forecasts has an MAE of 315 MW against Fingrid's 261 MW in 2025, and 339 against 327 MW in 2026. It under-forecasts, and predicting the change from the last known day halves that bias. Next steps: adopt that change, and price the remaining error with imbalance prices.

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
  - **observed:** the actual temperature of the hour, a perfect weather forecast. It is a reference, not a bound: a biased real forecast can score better by chance (see below);
  - **temperature forecast:** an archived ECMWF forecast, averaged over 14 towns south of 64° N, as a deployed model would get. Open-Meteo's archive keeps, for each hour, the value forecast about two days earlier; every run behind it was out before noon on D−1. The towns are not the weather stations, and the gap between them changes with the season (−0.9 °C in January, +0.4 °C in June), so the forecast is corrected by its average miss against the stations at the same hour over the previous 30 days, ending 48 hours before the hour. Only observations known at noon on D−1 are used, and a test checks this. The model is trained on observed temperature and given the forecast only when predicting, because the archive starts in December 2024;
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
| 2025 | temperature forecast | 357 | 459 | 3.6 % | −145 | 432 |
| 2025 | temperature forecast + wind forecast | 315 | 402 | 3.2 % | −90 | 372 |
| 2026 Jan–Nov | same hour last week | 681 | 918 | 6.6 % | −9 | 710 |
| 2026 Jan–Nov | same hour two days earlier | 571 | 755 | 5.7 % | 7 | 630 |
| 2026 Jan–Nov | **Fingrid's forecast** | **327** | **428** | **3.2 %** | −52 | **410** |
| 2026 Jan–Nov | no temperature | 482 | 675 | 4.6 % | −195 | 571 |
| 2026 Jan–Nov | naive temperature | 472 | 652 | 4.5 % | −213 | 574 |
| 2026 Jan–Nov | naive temperature + wind forecast | 446 | 643 | 4.2 % | −177 | 526 |
| 2026 Jan–Nov | observed temperature | 426 | 558 | 4.2 % | −221 | 523 |
| 2026 Jan–Nov | observed temperature + wind forecast | 337 | 445 | 3.3 % | −132 | 407 |
| 2026 Jan–Nov | observed temperature + observed wind | 331 | 436 | 3.2 % | −121 | 400 |
| 2026 Jan–Nov | temperature forecast | 428 | 560 | 4.2 % | −224 | 525 |
| 2026 Jan–Nov | temperature forecast + wind forecast | 339 | 449 | 3.3 % | −134 | 411 |

![Forecasts in the week of the 2026 consumption peak](docs/images/forecast-peak-week.png)

**What the results show:**
- **Fingrid's forecast is clearly better.** With the temperature forecast and the wind forecast, this model is 21 % worse in 2025 (315 against 261 MW) and 4 % worse in 2026 (339 against 327 MW). At the daily peak hour it is level with Fingrid in 2026 (411 against 410 MW).
- **A real temperature forecast costs a little over a perfect one.** Replacing observed temperature with the corrected forecast adds 9 MW of MAE in 2025 and 1 MW in 2026 (with the wind forecast: 8 and 2 MW). After the correction the forecast misses the station mean by 0.63 °C on average, most in January and February (0.87 °C). So the weather forecast explains a small part of the gap to Fingrid in 2025 and almost none in 2026.
- **How the forecast is matched to the stations matters as much as its age.** Uncorrected, the forecast misses the station mean by 0.80 °C and is 0.9 °C too cold in January, yet it scores *better* than observed temperature (305 and 331 MW with the wind forecast). Its cold winter bias happens to offset the model's own under-forecast; that is luck, not skill. A forecast about one day old scores the same as the two-day-old one within noise (313 and 341 MW), even though for most hours of D it comes from runs made after noon on D−1, so it is optimistic. All these rows are in `forecast_scores.csv`.
- **Most of the gain over "same hour last week" comes from the 48-hour lags and the calendar, not from temperature.** The naive temperature adds almost nothing over no temperature (3–10 MW). The value of temperature is in a forecast of it: the temperature forecast cuts MAE by about another 40–45 MW.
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

**Experiments on the bias.** `python -m fi_power_weather.experiments` changes one thing at a time in the model with forecast inputs (temperature forecast and wind forecast), scored on the same hours. Its numbers are in [`results/bias_experiments.csv`](results/bias_experiments.csv), not in `results.json`. The wind forecast may only be published at gate closure in summer, so this model fits a forecast made then, not at noon.

| Experiment | 2025 MAE | 2025 bias | 2025 peak-hour MAE | 2026 MAE | 2026 bias | 2026 peak-hour MAE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| as in the table above (temperature forecast + wind forecast) | 315 | −90 | 372 | 339 | −134 | 411 |
| **predict the change from the last known day** | 308 | −42 | 354 | 343 | −61 | 402 |
| … and no day-of-year inputs | 310 | −29 | 354 | 356 | −62 | 407 |
| … and flags for a holiday 48 h and 168 h earlier | 308 | −42 | 356 | 343 | −59 | 399 |
| flags for a holiday 48 h and 168 h earlier | 313 | −85 | 364 | 339 | −130 | 405 |
| heating degrees from 13 °C instead of 17 °C | 316 | −89 | 371 | 340 | −135 | 412 |
| heating degrees from 5, 13 and 17 °C | 317 | −91 | 374 | 338 | −132 | 407 |
| drop temperature hours with fewer than 80 stations | 311 | −84 | 368 | 339 | −134 | 410 |

- **Noise first:** gradient boosting holds out a random part of the training data to decide when to stop, so the same model with three other random seeds moves MAE by up to 5 MW (bias by up to 5 MW). Differences smaller than that mean nothing.
- **Predicting the change halves the bias:** the model learns consumption minus the mean of the 24 hours ending 48 hours earlier, with the lags relative to that mean too. Over the four seeds the bias is −42 to −45 MW in 2025 (against −86 to −90 MW) and −58 to −62 MW in 2026 (against −134 to −138 MW), and the peak-hour error improves. MAE is 4–6 MW better in 2025 and 2–3 MW worse in 2026, close to the noise. A model that predicts the level is pulled toward the older, lower years; one that predicts the change follows the recent level.
- **Dropping the day-of-year inputs as well** removes a little more bias but costs 13 MW of MAE in 2026.
- **The rest is within the noise:** the holiday flags, other heating-degree bases and the station minimum. Gradient boosting finds its own temperature thresholds, so the heating-degree base hardly matters. Only 33 hours in the whole data have fewer than 80 stations, none in the test periods, so that row only shows how much a small change to the training data moves the result.
- **Not tried:** temperatures as anomalies per station, or weighted by population. Both need a new export from the lakehouse. The station network grew from about 99 to 106 stations south of 64° N in 2016–2020, which could shift the mean slightly.
- **Price:** the error split by price above is diagnosis only, to size the demand that follows price. Prices aren't known at noon on D−1, so they can't be an input.

`results.json` saves the other numbers in this section. A test checks the table against `results/forecast_scores.csv`.

### 5. What wind is worth, and why negative prices nearly vanished in 2026

![Wind capture rate by year, and median price against residual load](docs/images/wind-value-residual-load.png)

- **Capture rate:** the average price wind power earned (each hour's price weighted by wind output) divided by the average price. It was 93–97 % in 2016–2019, 71–72 % in 2022–2023, 65.5 % in 2024 and **55 % in 2025**. In 2025 wind earned €22/MWh against an average of €40/MWh. When much wind blows at once, it pushes down the price it is paid: the more wind is built, the less each MWh is worth.
- **Residual load:** consumption minus wind is the load other plants and imports must cover. The price follows it closely in every year: a few €/MWh or less below about 5 GW, about €20–40/MWh at 7–7.5 GW, and above €100/MWh from about 10–12 GW. The curve gets steeper as residual load rises.
- **Price and wind:** holding consumption, hour of day and month fixed, each GW of wind went with a price €20–22/MWh lower in every year from 2023 to 2026. Because the curve bends, that average hides a range. By residual-load band, the figure is €7–11 per GW at 3–6 GW, €23–27 at 6–9 GW and €22–45 at 9–12 GW. This is an association in each year's data, not a measured effect of adding wind. Finnish wind also moves with Swedish and Nordic wind, which this data doesn't include.
- **2026 is different at low residual load.** Below 6 GW, the median price was €4–18/MWh in 2026, against €2–4/MWh in 2025. Compared month for month (January–November of both years):
  - **Very windy hours:** the 997 hours with more than 5 GW of wind had a median price of €10/MWh and 0.2 % were negative. In 2025 there were 808 such hours, with a median of €3/MWh and 1.9 % negative.
  - **Cheap hours:** hours at or below €5/MWh fell from 34 % to 12 %.
  - **Capture rate:** 54 % → 65.5 %.
- **Averaging to hours doesn't hide the negative prices.** Since October 2025, 1.0 % of quarter-hour prices were negative, against 1.1 % of hourly means, and 1.2 % of hours had at least one negative quarter. That rules out averaging as the reason for the low share. It doesn't rule out that the move to 15-minute products changed how bids and prices form; this data can't test that.
- **What could explain it** (hypotheses, not tested here):
  - **More demand:** consumption in January–November was 0.47 GW higher than a year earlier (9.99 against 9.52 GW), and 0.40 GW higher in the hours with more than 5 GW of wind.
  - **More export capacity:** the [Aurora Line](https://www.fingrid.fi/en/news/news/2025/aurora-line-power-transmission-connection-to-be-commissioned-on-november-13/) between northern Finland and Sweden came into use on 13 November 2025, adding about 800–900 MW of cross-border capacity. [EstLink 2](https://www.fingrid.fi/en/news/news/2025/estlink-2-electricity-transmission-link-returns-to-commercial-use/) to Estonia returned on 18 June 2025, after a cable failure on 25 December 2024. The months with the most negative prices in 2025, May (13 %) and June (18 %), were before both.
  - **More flexible demand:** batteries and electric boilers that buy when power is cheap.
  - **Hydrology:** spring 2025 had many negative hours (13–18 % in May–June), spring 2026 few (1–2 %). That also fits a different snowmelt and hydro situation, but no hydro data is used here.

### What this means for a trader

- **The risk is in cold, calm hours, and in their tail.** In 2024 to November 2026, below −10 °C with little wind, the median price was €148/MWh, one hour in ten was above €315/MWh, and the highest was €1,896/MWh. With the most wind, the same temperatures had a median of €81/MWh and a 90th percentile of €132/MWh. A short position on a cold, calm day is the expensive one.
- **Wind is a candidate input for a price model, not a price forecast by itself.** The price association with wind is strongest when residual load is high. Fingrid's wind forecast misses by 423–438 MW on average (2025–2026), and in summer it may only be published at gate closure. A price model built on it would need its own out-of-sample test, which this project doesn't do.
- **Don't value wind at the baseload price.** In 2025 wind earned 55 % of it: valuing a PPA or portfolio at the average price would overstate wind revenue by about 80 % (€40 against €22/MWh). The capture rate moves a lot from year to year (55 % → 65.5 %).
- **A biased consumption forecast costs money even when its MAE is good.** A forecast that is 134 MW short on average (the model with forecast inputs, 2026) has to buy that energy back later in intraday or imbalance markets. Being short in windy, cheap hours costs little. Being short on the coldest days costs a lot: on 8–10 January 2026 the model with observed temperature was 1,323 MW short on average. Pricing this needs eSett imbalance prices, which aren't used here. Predicting the change from the last known day halves the bias.
- **15-minute prices do differ within the hour.** Since October 2025 the most and least expensive quarters of an hour differ by €7.4/MWh at the median and €41.7/MWh at the 90th percentile, and by more than €10/MWh in 43 % of hours. That spread is what batteries and flexible load can earn by shifting within the hour.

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
- **Temperature forecasts:** run `python -m fi_power_weather.fetch_weather_forecast` (no key needed; Open-Meteo's free API is for non-commercial use).
- **Temperature:** run `python -m fi_power_weather.export_temperature <warehouse-id>` with `DATABRICKS_HOST` and `DATABRICKS_TOKEN` for the lakehouse workspace.

## Data and licences

- **Fingrid**, datasets 124 (electricity consumption in Finland), 75 (wind power generation), 165 (electricity consumption forecast, updated once a day) and 246 (wind power generation forecast, updated once a day): [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Hourly means of them are in `data/derived/`.
- **Finnish Meteorological Institute** station observations: [CC BY 4.0](https://en.ilmatieteenlaitos.fi/open-data-licence). They are processed in [fmi-weather-lakehouse](https://github.com/MedalKing/fmi-weather-lakehouse), and hourly means by region are in `data/derived/`.
- **Open-Meteo** archived forecasts ([Previous Runs API](https://open-meteo.com/en/docs/previous-runs-api), ECMWF IFS 0.25°): [CC BY 4.0](https://open-meteo.com/en/licence), weather data by [Open-Meteo.com](https://open-meteo.com), from ECMWF open data (CC BY 4.0). Open-Meteo's free API is for non-commercial use, which this project is. Hourly means over 14 towns are in `data/derived/`.
- **Day-ahead prices** for the Finnish bidding zone (EUR/MWh, VAT 0): source Nord Pool, which owns this data. They are fetched from the [sahkotin.fi](https://sahkotin.fi) API, which republishes them. The prices themselves are never stored in this repository; only statistics derived from them are in `results/` and the figures: yearly means, medians over bins of at least 50 hours, shares of negative hours and the error splits. What the terms say (checked December 2026, not legal advice):
  - **sahkotin.fi** ([API page](https://sahkotin.fi/api)): the free API is for non-commercial use, Nord Pool owns the spot price data, and normal queries are allowed but unnecessary load is not. Nothing on publishing results. This project is non-commercial.
  - **Nord Pool** (*2026 Euronext Group Data Product Agreement*, Master Terms, and the Nord Pool product terms linked from its [day-ahead data service](https://www.nordpoolgroup.com/en/services/power-market-data-services/day-ahead-market-data/)): a licensee such as sahkotin.fi must limit its users to internal, non-commercial use and forbid them to redistribute the "Content" (clauses 3.2.3 and 3.3.2 of the Full Redistribution product terms). The Master Terms define Content to include *derived data*: data "edited … to the point that it is no longer reversible to Original Data and cannot be used as a substitute". Clause 4.1, which leaves the rights in derived data with its creator, covers the licensee, not its users. Nord Pool also sells [licences for distributing derived data](https://www.nordpoolgroup.com/en/services/power-market-data-services/faq/faq-premium-container/what-kind-of-redistribution-licences-do-you-have/).
  - **So permission to publish the price statistics is not confirmed.** They can't be turned back into prices, and each price figure names Nord Pool as the source, but the terms don't grant an exception for that. Before the repository is public, either get written confirmation from Nord Pool's data sales, or take the price figures and statistics out, or switch to the [ENTSO-E Transparency Platform](https://transparency.entsoe.eu), which needs a free personal API token.

**What each licence covers:**
- **Code** (`src/`, `tests/`): [MIT](LICENSE).
- **Data** in `data/derived/`: CC BY 4.0 from Fingrid, FMI and Open-Meteo, aggregated to hourly means. [`data/derived/README.md`](data/derived/README.md) lists the files and the attribution.
- **Figures and results from Fingrid, FMI and Open-Meteo data only** (`heating-curve.png`, `forecast-peak-week.png`, and the forecast and coverage numbers in `results/`): CC BY 4.0 with the same attribution.
- **Figures and statistics derived from Nord Pool prices** (`price-temperature-wind.png`, `yearly-wind-negative-prices.png`, `wind-value-residual-load.png`, the market statistics, the price statistics and the error split by price in `results/results.json`): not under CC BY 4.0, and permission to publish them is not confirmed (see above). They name Nord Pool as the source.
- Each figure carries a source line.

## How this was built

I built this with AI coding agents under my direction. I chose:
- the questions;
- the forecast setup, including what is known at noon on D−1;
- the checks for leakage;
- what to report, including the bias and the open questions.
