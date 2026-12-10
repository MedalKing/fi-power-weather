# The day-ahead consumption forecast in detail

This page holds the detail behind sections 5 and 6 of the [README](../README.md): the full setup, every model variant, the error diagnostics, the 2026 peak, the imbalance-cost breakdowns and the experiments. Tests check its tables against [`results/forecast_scores.csv`](../results/forecast_scores.csv) and [`results/bias_experiments.csv`](../results/bias_experiments.csv). `results/results.json` saves the other numbers.

## Setup

The forecast for day D is made at **12:00 Finnish time on day D−1**, an hour before the day-ahead auction closes (12:00 CET = 13:00 Finnish time), for all 24 hours of D. It uses only what is known by then:
- **consumption** from 48 hours or more before the target hour (a test checks this);
- **the calendar**, including Finnish public holidays;
- **a temperature forecast:** an archived ECMWF forecast from [Open-Meteo](https://open-meteo.com), averaged over 14 towns south of 64° N. For each hour it is the value forecast about two days earlier, so every model run behind it was out before noon on D−1. The towns aren't the weather stations, and the gap between them changes with the season (−0.9 °C in January, +0.4 °C in June). So the forecast is corrected by its average miss against the stations at the same hour over the previous 30 days, ending 48 hours before the hour (a test checks that no later observation is used). The forecast archive starts in December 2024, so the model is trained on observed temperature and given the forecast only when predicting;
- **Fingrid's day-ahead wind power forecast.** Fingrid says it is made at 12:00 EET on D−1: 12:00 Finnish time in winter, but, if EET is meant literally, 13:00 in summer. In summer it is then available at gate closure but not at noon.

**The model:** gradient boosting that predicts the *change* from the last known level, the mean of the 24 hours ending 48 hours before the hour, rather than consumption itself. A model that predicts the level is pulled toward the older, lower years and under-forecasts about twice as much (see the [experiments](#experiments-on-the-model)). The models are trained on 2017–2024 and tested on 2025 and January–November 2026. They are retrained at the start of every test month on the data known at noon on the day before the month's first day (a test checks this).

**For comparison**, the same model with less or more information:
- no temperature, or a **naive** one (the temperature 48 hours earlier);
- **observed** temperature and observed wind: what a perfect weather forecast would give. This is a reference, not a bound: a biased forecast can score better by chance.

**The benchmark** is Fingrid's own day-ahead consumption forecast, published on the same schedule as its wind forecast. Every row is scored on the same hours. 2025 is a full year and 2026 lacks December, so the two periods aren't directly comparable. A linear model does worse on MAE in every version but one; its rows are in the CSV. Bold marks the best value among the forecasts that could be made at noon on D−1; the rows with observed weather are references.

## All variants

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

## What the results show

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

## The 2026 peak

![Forecasts in the week of the 2026 consumption peak](images/forecast-peak-week.png)

The highest hour in this data, which starts in 2016, was 8 January 2026 at 17:00 Finnish time: 15,459 MW at −14.5 °C (the previous highest was 15,105 MW). The highest day was 9 January. On 8–10 January the forecast was 969 MW short on average (1,862 MW in the worst hour); Fingrid's forecast also stayed below it (its highest forecast for 2026 was 14,376 MW).
- **It isn't a lack of cold days in training:** 2017–2024 includes hours down to −23.9 °C, colder than any hour in 2026 (−22.0 °C).
- **It isn't a ceiling in the model either:** it predicts the change from the last known day, so it isn't held to the highest level it was trained on, and its highest forecast for 2026 (14,838 MW) stayed below that level (14,996 MW) anyway. It expected less consumption at those temperatures than there was.
- **Consumption at a given temperature had grown:** section 1 of the README shows the temperature-adjusted level of 2025 above every training year.

## Imbalance cost: the breakdowns

The method and the table are in section 6 of the [README](../README.md). The numbers behind these bullets are under `imbalance_cost` in `results/results.json`.

- **Months:** this project's forecast paid in 10 of 12 months of 2025 and in 1 of 11 months of 2026.
- **Where each year was decided:** the forecast's shortfall hardly moves with the gap between imbalance and day-ahead price (correlations of −0.09 to 0.03). What decided each year is where the gap fell relative to the forecast's own pattern: short in windy hours, long in calm, expensive ones.
  - In 2025 the imbalance price averaged €25/MWh below the day-ahead price in hours above €100/MWh, so the forecast's errors in those hours, mostly surplus, cost €12.5M.
  - In 2026 it averaged €12.5/MWh below the day-ahead price in the windiest quarter of hours, so its errors there, mostly shortfalls, earned €9.1M.
- **Extreme prices matter, but they don't decide it.** The gap was beyond ±€1,000/MWh in 91 quarter-hours of 2025 and 27 of 2026. At 02:00 Finnish time on 16 June 2025 the imbalance price was −€10,000/MWh, and the forecast's 310 MW surplus cost €3.1M in that one hour. Capping each quarter-hour's gap at ±€500/MWh moves the totals by up to €5.2M but changes no sign.
- **Day-to-day swings:** the standard deviation of the daily result is €735k, €610k and €557k in 2025 for the naive forecast, this project's and Fingrid's, and €672k, €471k and €377k in 2026. Gross isn't guaranteed to follow accuracy: it weighs each error by the size of the gap, and in 2025 the earlier model has slightly less at stake (€178M against €179M) despite a higher MAE (315 against 308 MW).
- **Being short was cheap in these two years.** The imbalance price averaged €1.8/MWh (2025) and €3.7/MWh (2026) below the day-ahead price, so a forecast that is short on average gains a little: up to €3.9M a year from the average shortfall alone. On 8–10 January 2026 the gap averaged −€72/MWh: the market had bought more than it used, so the forecast's 969 MW shortfall earned €4.9M. When the system is short instead, a shortfall costs.
- **Change against level:** predicting the change instead of the level barely changed the 2025 bill (€19.7M against €20.5M) and gave up part of the 2026 gain (−€18.0M against −€28.1M). Only €2.1M of that difference comes from the smaller average shortfall; most comes from hours above €100/MWh, where the imbalance price averaged €12.7/MWh below the day-ahead price and the earlier model's lower forecasts paid off (−€9.9M against +€0.7M).

## Experiments on the model

`python -m fi_power_weather.experiments` changes one thing at a time in this project's forecast and scores it on the same hours. Its numbers are in [`results/bias_experiments.csv`](../results/bias_experiments.csv), and a test checks this table against it.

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
