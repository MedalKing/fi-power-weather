# fi-power-weather

[![CI](https://github.com/MedalKing/fi-power-weather/actions/workflows/ci.yml/badge.svg)](https://github.com/MedalKing/fi-power-weather/actions/workflows/ci.yml)

How weather drives Finland's electricity consumption and day-ahead prices, 2016 to November 2026, with a day-ahead forecast of hourly consumption.

**In short:**
- **Weather sets both demand and price.** Each degree colder adds about 180 MW of consumption. In 2024 to November 2026, cold, calm hours had a median day-ahead price of €148/MWh, and one in ten was above €315/MWh. More wind goes with lower prices: about €21/MWh less per GW on average, €7–11 when other plants have little load left to cover and €22–45 when they have much.
- **Wind is losing value.** Wind earned 93–97 % of the average price in 2016–2019 and 55 % in 2025. It earned 65.5 % in January–November 2026, as negative prices nearly vanished. Averaging 15-minute prices to hours doesn't explain that.
- **The consumption forecast is 5–18 % behind Fingrid's on average, and close to it at the peak hour.** Made at noon on D−1 from real temperature and wind forecasts, it has an MAE of 308 MW against Fingrid's 261 MW in 2025, and 343 against 327 MW in 2026; at each day's peak hour in 2026 it is slightly better (402 against 410 MW). Predicting the change from the last known day instead of the level halves its under-forecast, to Fingrid's level.
- **At imbalance prices, a forecast error's cost is set by the system, not the forecast.** Priced at eSett's imbalance prices, this forecast's errors cost €19.7M in 2025 and earned €18.0M in January–November 2026 (Fingrid's: €16.5M and €17.0M). With one imbalance price for short and long, the sign depends on where the errors fall relative to the whole system's imbalance; in these comparisons more accuracy meant less money at stake, not a lower bill.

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

**Setup:** the forecast for day D is made at **12:00 Finnish time on day D−1**, an hour before the day-ahead auction closes (12:00 CET = 13:00 Finnish time), for all 24 hours of D. It uses only what is known by then:
- **consumption** from 48 hours or more before the target hour (a test checks this);
- **the calendar**, including Finnish public holidays;
- **a temperature forecast:** an archived ECMWF forecast from [Open-Meteo](https://open-meteo.com), averaged over 14 towns south of 64° N. For each hour it is the value forecast about two days earlier, so every model run behind it was out before noon on D−1. The towns aren't the weather stations, and the gap between them changes with the season (−0.9 °C in January, +0.4 °C in June). So the forecast is corrected by its average miss against the stations at the same hour over the previous 30 days, ending 48 hours before the hour (a test checks that no later observation is used). The forecast archive starts in December 2024, so the model is trained on observed temperature and given the forecast only when predicting;
- **Fingrid's day-ahead wind power forecast.** Fingrid says it is made at 12:00 EET on D−1: 12:00 Finnish time in winter, but, if EET is meant literally, 13:00 in summer. In summer it is then available at gate closure but not at noon.

**The model:** gradient boosting that predicts the *change* from the last known level, the mean of the 24 hours ending 48 hours before the hour, rather than consumption itself. A model that predicts the level is pulled toward the older, lower years and under-forecasts about twice as much (see the experiments below). The models are trained on 2017–2024 and tested on 2025 and January–November 2026. They are retrained at the start of every test month on the data known at noon on the day before the month's first day (a test checks this).

**For comparison**, the same model with less or more information:
- no temperature, or a **naive** one (the temperature 48 hours earlier);
- **observed** temperature and observed wind: what a perfect weather forecast would give. This is a reference, not a bound: a biased forecast can score better by chance.

**The benchmark** is Fingrid's own day-ahead consumption forecast, published on the same schedule as its wind forecast. Every row is scored on the same hours. 2025 is a full year and 2026 lacks December, so the two periods aren't directly comparable. A linear model does worse on MAE in every version but one. All rows, including the linear model, are in [`results/forecast_scores.csv`](results/forecast_scores.csv), and a test checks this table against it. Bold marks the best value among the forecasts that could be made at noon on D−1; the rows with observed weather are references.

| Test period | Model and inputs | MAE (MW) | RMSE (MW) | MAPE | Bias (MW) | Peak-hour MAE (MW) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 2025 | same hour last week | 556 | 737 | 5.6 % | −23 | 585 |
| 2025 | same hour two days earlier | 521 | 670 | 5.4 % | −10 | 581 |
| 2025 | **Fingrid's forecast** | **261** | **331** | **2.7 %** | −49 | **332** |
| 2025 | no temperature | 410 | 540 | 4.2 % | −41 | 459 |
| 2025 | naive temperature | 401 | 525 | 4.1 % | −28 | 436 |
| 2025 | temperature forecast | 351 | 452 | 3.6 % | −111 | 429 |
| 2025 | **temperature forecast + wind forecast** (this project's forecast) | 308 | 394 | 3.2 % | −42 | 354 |
| 2025 | observed temperature | 345 | 443 | 3.5 % | −110 | 418 |
| 2025 | observed temperature + wind forecast | 302 | 384 | 3.1 % | −42 | 342 |
| 2025 | observed temperature + observed wind | 302 | 384 | 3.1 % | −46 | 337 |
| 2026 Jan–Nov | same hour last week | 681 | 918 | 6.6 % | −9 | 710 |
| 2026 Jan–Nov | same hour two days earlier | 571 | 755 | 5.7 % | 7 | 630 |
| 2026 Jan–Nov | **Fingrid's forecast** | **327** | **428** | **3.2 %** | −52 | 410 |
| 2026 Jan–Nov | no temperature | 480 | 671 | 4.6 % | −180 | 572 |
| 2026 Jan–Nov | naive temperature | 463 | 646 | 4.4 % | −163 | 550 |
| 2026 Jan–Nov | temperature forecast | 416 | 550 | 4.1 % | −146 | 495 |
| 2026 Jan–Nov | **temperature forecast + wind forecast** (this project's forecast) | 343 | 457 | 3.4 % | −61 | **402** |
| 2026 Jan–Nov | observed temperature | 415 | 547 | 4.0 % | −146 | 492 |
| 2026 Jan–Nov | observed temperature + wind forecast | 342 | 453 | 3.4 % | −62 | 400 |
| 2026 Jan–Nov | observed temperature + observed wind | 333 | 441 | 3.3 % | −47 | 387 |

![Forecasts in the week of the 2026 consumption peak](docs/images/forecast-peak-week.png)

**What the results show:**
- **Fingrid's forecast is better on average, and at the peak hour in 2025.** This project's forecast is 18 % worse in 2025 (308 against 261 MW) and 5 % worse in 2026 (343 against 327 MW). At each day's peak hour it is behind in 2025 (354 against 332 MW) and slightly ahead in 2026 (402 against 410 MW). Its bias is about the same as Fingrid's (2026: −61 against −52 MW).
- **The lags and the calendar do most of the work.** They take MAE from 521–571 MW ("same hour two days earlier") to 410–480 MW. The naive temperature adds 9–18 MW, and the temperature forecast another 46–51 MW.
- **A real temperature forecast is nearly as good as a perfect one.** With the wind forecast, replacing observed temperature with the forecast costs 7 MW of MAE in 2025 and nothing in 2026. After the correction, the forecast misses the station mean by 0.63 °C on average, most in January and February (0.87 °C). Uncorrected it misses by 0.80 °C and runs 0.9 °C cold in January, yet scores as well (305 and 341 MW): its cold bias pushes winter forecasts up, offsetting the model's remaining under-forecast. A forecast about one day old scores the same (306 and 344 MW), although for most hours of D it comes from runs made after noon on D−1. Both rows are in the CSV.
- **Wind matters as much as temperature, and Fingrid's wind forecast is almost as good as knowing the wind.** The wind forecast cuts MAE by 42 MW in 2025 and 73 MW in 2026. With observed temperature, knowing the actual wind would save nothing more in 2025 and 9 MW in 2026.
- **What's left of the error follows wind and price.** Split by the wind and price of the hour, which are known only afterwards (diagnosis, not inputs):

  | Mean error (MW), this project's forecast | 2025 | 2026 Jan–Nov |
  | --- | ---: | ---: |
  | calmest quarter of hours → windiest quarter | +215 → −253 | +158 → −336 |
  | price 0–10 €/MWh | −200 | −238 |
  | price above 100 €/MWh | +326 | +230 |

  - Windy, cheap hours have more consumption than the model expects, and calm, expensive ones less. One explanation that fits is demand that runs when power is cheap: electric boilers in district heating, flexible industry and batteries. Fingrid's consumption is production plus net imports, so all of it counts. This hasn't been verified.
  - Without the wind forecast, the windiest quarter is off by −456 and −598 MW. Observed wind would leave −241 and −270 MW, so the rest follows price, which the model can't know at noon on D−1.
  - The worst months are December, February and November in 2025, and March, November and January in 2026.
- **The 2026 peak:** the highest hour in this data, which starts in 2016, was 8 January 2026 at 17:00 Finnish time: 15,459 MW at −14.5 °C (the previous highest was 15,105 MW). The highest day was 9 January. On 8–10 January the forecast was 969 MW short on average (1,862 MW in the worst hour); Fingrid's forecast also stayed below it (its highest forecast for 2026 was 14,376 MW).
  - **It isn't a lack of cold days in training:** 2017–2024 includes hours down to −23.9 °C, colder than any hour in 2026 (−22.0 °C).
  - **It isn't a ceiling in the model either:** it predicts the change from the last known day, so it isn't held to the highest level it was trained on, and its highest forecast for 2026 (14,838 MW) stayed below that level (14,996 MW) anyway. It expected less consumption at those temperatures than there was.
  - **Consumption at a given temperature had grown:** section 1 shows the temperature-adjusted level of 2025 above every training year.

**What the error would have cost.** A party that buys its forecast in the day-ahead market settles the rest at the imbalance price. Since November 2021 that price is the same whether the party is short or long. So against a perfect forecast it pays *(actual − forecast) × (imbalance price − day-ahead price)* more, and gains when that product is negative. This uses [eSett](https://opendata.esett.com)'s 15-minute imbalance prices for Finland, applies each hour's error to its four quarter-hours at their own prices, and leaves out eSett's fees. The forecast covers all of Finland, so these are the sums for a party with the whole country's consumption, taking prices as given. Per MWh consumed they would carry over to a smaller portfolio only if its errors behaved the same way. *Net* adds up the quarter-hour amounts with their sign. *Gross* adds them up without it: the money at stake. A test checks this table against `results.json`.

| Forecast | 2025 net (M€) | 2025 net (€ per MWh consumed) | 2025 gross (M€) | 2026 Jan–Nov net (M€) | 2026 net (€ per MWh consumed) | 2026 gross (M€) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| this project's forecast | 19.7 | 0.23 | 179 | −18.0 | −0.23 | 132 |
| the earlier model (predicts the level) | 20.5 | 0.24 | 178 | −28.1 | −0.35 | 129 |
| Fingrid's forecast | 16.5 | 0.19 | 150 | −17.0 | −0.21 | 120 |
| same hour two days earlier | 33.4 | 0.40 | 277 | −13.9 | −0.17 | 212 |
| observed temperature + observed wind | 19.8 | 0.23 | 173 | −12.7 | −0.16 | 132 |

- **The net result flips sign between the years, for every forecast.** All of them paid in 2025 and all gained in January–November 2026. This project's forecast paid in 10 of 12 months of 2025 and in 1 of 11 months of 2026. Either way it is about €0.2 per MWh consumed.
- **The sign depends on where the errors fall, not on how large they are.** The gap is set by the whole system's imbalance, and the forecast's shortfall hardly moves with it (correlations of −0.09 to 0.03). What decided each year is where the gap fell relative to the forecast's own pattern: short in windy hours, long in calm, expensive ones.
  - In 2025 the imbalance price averaged €25/MWh below the day-ahead price in hours above €100/MWh, so the forecast's errors in those hours, mostly surplus, cost €12.5M.
  - In 2026 it averaged €12.5/MWh below the day-ahead price in the windiest quarter of hours, so its errors there, mostly shortfalls, earned €9.1M.
- **Extreme prices matter, but they don't decide it.** The gap was beyond ±€1,000/MWh in 91 quarter-hours of 2025 and 27 of 2026. At 02:00 Finnish time on 16 June 2025 the imbalance price was −€10,000/MWh, and the forecast's 310 MW surplus cost €3.1M in that one hour. Capping each quarter-hour's gap at ±€500/MWh moves the totals by up to €5.2M but changes no sign.
- **Here, more accuracy meant less money at stake, not a lower bill.** From the naive forecast to this project's to Fingrid's, the gross falls from €277M to €179M to €150M in 2025, and from €212M to €132M to €120M in 2026. The day-to-day spread falls too: the standard deviation of the daily result is €735k, €610k and €557k in 2025, and €672k, €471k and €377k in 2026. It isn't guaranteed: gross weighs each error by the size of the gap, and in 2025 the earlier model has slightly less at stake (€178M against €179M) despite a higher MAE (315 against 308 MW). The net doesn't follow accuracy.
- **Being short was cheap in these two years, the cold peak included.** The imbalance price averaged €1.8/MWh (2025) and €3.7/MWh (2026) below the day-ahead price, so a forecast that is short on average gains a little: up to €3.9M a year from the average shortfall alone. On 8–10 January 2026 the gap averaged −€72/MWh: the market had bought more than it used, so the forecast's 969 MW shortfall earned €4.9M. Predicting the change instead of the level barely changed the 2025 bill (€19.7M against €20.5M) and gave up part of the 2026 gain (−€18.0M against −€28.1M). Only €2.1M of that difference comes from the smaller average shortfall; most comes from hours above €100/MWh, where the imbalance price averaged €12.7/MWh below the day-ahead price and the earlier model's lower forecasts paid off (−€9.9M against +€0.7M). When the system is short instead, a shortfall costs.
- **Limits:** a party this large would move the imbalance price, and a real portfolio's errors aren't the national ones. Fees and intraday trading are left out, and consumption is known only per hour.

**Experiments on the model.** `python -m fi_power_weather.experiments` changes one thing at a time in this project's forecast and scores it on the same hours. Its numbers are in [`results/bias_experiments.csv`](results/bias_experiments.csv), and a test checks this table against it.

| Experiment | 2025 MAE | 2025 bias | 2025 peak-hour MAE | 2026 MAE | 2026 bias | 2026 peak-hour MAE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| the model in the table above (temperature forecast + wind forecast) | 308 | −42 | 354 | 343 | −61 | 402 |
| **predict the level instead of the change** (the earlier model) | 315 | −90 | 372 | 339 | −134 | 411 |
| no day-of-year inputs | 310 | −29 | 354 | 356 | −62 | 407 |
| flags for a holiday 48 h and 168 h earlier | 308 | −42 | 356 | 343 | −59 | 399 |
| heating degrees from 13 °C instead of 17 °C | 309 | −43 | 357 | 343 | −62 | 401 |
| heating degrees from 5, 13 and 17 °C | 307 | −41 | 355 | 343 | −60 | 402 |
| drop temperature hours with fewer than 80 stations | 307 | −43 | 356 | 342 | −63 | 394 |

- **Noise first:** gradient boosting holds out a random part of the training data to decide when to stop. With three other random seeds the same model moves MAE by up to 4 MW, bias by up to 8 MW and peak-hour MAE by up to 8 MW. Smaller differences mean nothing.
- **Predicting the level doubles the bias.** Over four seeds the bias is −86 to −90 MW in 2025 (against −42 to −45 MW) and −134 to −138 MW in 2026 (against −58 to −62 MW), and the peak-hour error is 7–18 MW worse. MAE is a few MW worse in 2025 and a few MW better in 2026. That is why the main model predicts the change.
- **Dropping the day-of-year inputs** removes a little more bias in 2025 but costs 13 MW of MAE in 2026.
- **The rest is within the noise:** holiday flags for the lagged hours, other heating-degree bases and a minimum station count. Gradient boosting finds its own temperature thresholds, so the heating-degree base hardly matters. Only 33 hours in the whole data have fewer than 80 stations, none in the test periods.
- **Not tried:** temperatures as anomalies per station, or weighted by population. Both need a new export from the lakehouse.

`results.json` saves the other numbers in this section.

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
- **A smaller forecast error means less money at stake, not a lower imbalance bill.** With one imbalance price for short and long, what an error costs depends on which way the whole system is out of balance. Priced at eSett's prices, every forecast here paid in 2025 and gained in 2026. The 969 MW shortfall on the cold days of January 2026 even earned money, because the market had bought more than it used. In these comparisons, more accuracy shrank the gross amounts and the day-to-day swings (section 4). Reducing the bill itself would take a view on the system's imbalance direction, which this project doesn't forecast.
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
python -m fi_power_weather.fetch_imbalance             # 15-minute imbalance prices -> data/raw/ (optional, not committed)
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
- **Day-ahead prices** for the Finnish bidding zone (EUR/MWh, VAT 0): Nord Pool owns this data. They are fetched from the [sahkotin.fi](https://sahkotin.fi) API, which republishes them and allows its free API for non-commercial use; this project is non-commercial and makes about a dozen requests per run. The prices themselves are never stored in this repository. Only aggregated statistics derived from them are in `results/` and the figures: yearly means, medians over bins of at least 50 hours, shares of negative hours and the error splits. They can't be turned back into hourly prices.
- **Imbalance prices** for Finland (EUR/MWh, 15 minutes, from 2025) and their difference from the day-ahead price: [eSett Open Data](https://opendata.esett.com), EXP14 single balance prices. eSett's terms say the data is public for everyone and needs no authorization, and name no licence. The downloaded file isn't stored here: its two columns together would give back Nord Pool's day-ahead prices. Only the sums and means in `results.json` and section 4 are, plus the one extreme hour quoted there. An hour is used only if all four of its quarter-hours are present; in the test periods they all are.

**What each licence covers:**
- **Code** (`src/`, `tests/`): [MIT](LICENSE).
- **Data** in `data/derived/`: CC BY 4.0 from Fingrid, FMI and Open-Meteo, aggregated to hourly means. [`data/derived/README.md`](data/derived/README.md) lists the files and the attribution.
- **Figures and results from Fingrid, FMI and Open-Meteo data only** (`heating-curve.png`, `forecast-peak-week.png`, and the forecast and coverage numbers in `results/`): CC BY 4.0 with the same attribution.
- **Figures and statistics derived from Nord Pool prices** (`price-temperature-wind.png`, `yearly-wind-negative-prices.png`, `wind-value-residual-load.png`, the market statistics, the price statistics, the error split by price and the imbalance costs in `results/results.json`): not under CC BY 4.0; the underlying prices belong to Nord Pool, which each figure names as the source. The imbalance costs also use eSett's imbalance prices.
- Each figure carries a source line.

## How this was built

I built this with AI coding agents under my direction. I chose:
- the questions;
- the forecast setup, including what is known at noon on D−1;
- the checks for leakage;
- what to report, including the bias and the open questions.
