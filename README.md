# fi-power-weather

[![CI](https://github.com/MedalKing/fi-power-weather/actions/workflows/ci.yml/badge.svg)](https://github.com/MedalKing/fi-power-weather/actions/workflows/ci.yml)

How weather drives Finland's electricity consumption and day-ahead prices, 2016 to November 2026, with a day-ahead forecast of hourly consumption, what its errors would have cost, and the step from a wind portfolio's day-ahead plan to its realised revenue.

**In short:**
- **Weather sets both demand and price.** Each degree colder adds about 180 MW of consumption. In 2024 to November 2026, cold, calm hours had a median day-ahead price of €148/MWh, and one in ten was above €315/MWh. Each GW of wind went with a price about €21/MWh lower.
- **Wind is losing value.** Wind earned 93–97 % of the average price in 2016–2019 and 55 % in 2025. It earned 65.5 % in January–November 2026, as negative prices nearly vanished.
- **The consumption forecast is 5–18 % behind Fingrid's on average, and close to it at the peak hour.** Made at noon on D−1 from real temperature and wind forecasts, it has an MAE of 308 MW against Fingrid's 261 MW in 2025, and 343 against 327 MW in 2026. At each day's peak hour it is behind in 2025 (354 against 332 MW) and slightly ahead in 2026 (402 against 410 MW).
- **At imbalance prices, accuracy shrank the money at stake, not the bill.** Priced at eSett's imbalance prices, this forecast's errors cost €19.7M in 2025 and earned €18.0M in January–November 2026 (Fingrid's: €16.5M and €17.0M). With one imbalance price for short and long, the sign depends on where the errors fall relative to the whole system's imbalance.

## Findings

### 1. Each degree colder adds about 180 MW of consumption

![Daily consumption against daily mean temperature, 2023–2025](docs/images/heating-curve.png)

- **The fit:** flat above a breakpoint and a straight line below it, with one breakpoint and one slope for 2023–2025 and a separate level for each year. The breakpoint is estimated from the data at **13 °C** (12.25–13.5 °C when each year is fitted alone). Below it (773 of the 1,096 days), each degree colder adds **183 MW** of average consumption, 1.8 % of the average on those days.
- **The whole curve moved up:** the flat part sits at 7.49 GW in 2023, 7.84 GW in 2024 and 8.35 GW in 2025. Holding the slope fixed, the temperature-adjusted level of 2025 is above every year from 2017 on.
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
- **2026 so far:** January to November 2026 has only 0.7 %, although wind output kept growing. Section 4 looks at why.

### 4. What wind is worth, and why negative prices nearly vanished in 2026

![Wind capture rate by year, and median price against residual load](docs/images/wind-value-residual-load.png)

- **Capture rate:** the average price wind power earned (each hour's price weighted by wind output) divided by the average price. It was 93–97 % in 2016–2019, 71–72 % in 2022–2023, 65.5 % in 2024 and **55 % in 2025**, when wind earned €22/MWh against an average of €40/MWh. The more wind is built, the more it pushes down the price it is paid.
- **Residual load:** consumption minus wind, the load other plants and imports must cover. The price follows it closely: a few €/MWh or less below about 5 GW, €20–40/MWh at 7–7.5 GW, and above €100/MWh from about 10–12 GW.
- **Price and wind:** holding consumption, hour of day and month fixed, each GW of wind went with a price €20–22/MWh lower in every year from 2023 to 2026: €7–11 per GW at 3–6 GW of residual load, up to €22–45 at 9–12 GW. This is an association, not a measured effect of adding wind; Swedish and Nordic wind, which moves with Finnish wind, isn't in this data.
- **2026 is different at low residual load.** Comparing January–November of both years, the 997 hours with more than 5 GW of wind had a median price of €10/MWh and 0.2 % were negative, against €3/MWh and 1.9 % in 2025's 808 such hours. Hours at or below €5/MWh fell from 34 % to 12 %.
- **Averaging to hours doesn't hide the negative prices.** Since October 2025, 1.0 % of quarter-hour prices were negative, against 1.1 % of hourly means. Whether 15-minute products changed how prices form, this data can't test.
- **What could explain it** (hypotheses, not tested here): consumption 0.47 GW higher than a year earlier (9.99 against 9.52 GW); more export capacity, with the [Aurora Line](https://www.fingrid.fi/en/news/news/2025/aurora-line-power-transmission-connection-to-be-commissioned-on-november-13/) to Sweden from 13 November 2025 and [EstLink 2](https://www.fingrid.fi/en/news/news/2025/estlink-2-electricity-transmission-link-returns-to-commercial-use/) back from 18 June 2025; more batteries and electric boilers; and a different hydro year (no hydro data is used here). [`docs/market.md`](docs/market.md) has the full comparison.

### 5. A day-ahead forecast of hourly consumption

**Setup:** the forecast for day D is made at **12:00 Finnish time on D−1**, an hour before the day-ahead auction closes, for all 24 hours of D. It uses only what is known by then: consumption from 48 hours or more before the hour, the calendar with Finnish holidays, an archived ECMWF temperature forecast from [Open-Meteo](https://open-meteo.com) corrected against the weather stations with past data only, and Fingrid's day-ahead wind forecast. Fingrid publishes that at 12:00 EET, which in summer may mean 13:00 Finnish time. Tests check that no later data is used. The model is gradient boosting that predicts the *change* from the last known daily level, trained on 2017–2024, retrained every month and tested on 2025 and January–November 2026. The benchmark is Fingrid's own day-ahead forecast.

Bold marks the best forecast that could be made at noon on D−1; the last row, with observed weather, is a reference. All values are in MW. [`docs/forecast.md`](docs/forecast.md) has the full setup, all 20 variants, the error diagnostics and the experiments; a test checks both tables against [`results/forecast_scores.csv`](results/forecast_scores.csv).

| Forecast | 2025 MAE | 2025 peak-hour MAE | 2025 bias | 2026 Jan–Nov MAE | 2026 peak-hour MAE | 2026 bias |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| same hour two days earlier | 521 | 581 | −10 | 571 | 630 | 7 |
| no temperature | 410 | 459 | −41 | 480 | 572 | −180 |
| temperature forecast | 351 | 429 | −111 | 416 | 495 | −146 |
| **this project's forecast** (temperature forecast + wind forecast) | 308 | 354 | −42 | 343 | **402** | −61 |
| **Fingrid's forecast** | **261** | **332** | −49 | **327** | 410 | −52 |
| observed temperature + observed wind (reference) | 302 | 337 | −46 | 333 | 387 | −47 |

![Forecasts in the week of the 2026 consumption peak](docs/images/forecast-peak-week.png)

- **Fingrid's forecast is better on average** (18 % lower MAE in 2025, 5 % in 2026) and at the peak hour in 2025; this project's is slightly ahead at the peak hour in 2026. Their bias is about the same.
- **The lags and the calendar do most of the work, and wind matters as much as temperature.** The temperature forecast cuts MAE by another 60–64 MW and Fingrid's wind forecast by 42–73 MW. Real weather forecasts come within 6–10 MW of observed weather.
- **Predicting the change halves the under-forecast.** A model that predicts the level is pulled toward the older, lower years: its bias is −90 and −134 MW against −42 and −61 MW. Of the other variants tried, only dropping the day-of-year inputs mattered (13 MW worse MAE in 2026); the rest fall within the random-seed noise.
- **What's left of the error follows wind and price** (a diagnosis after the fact, not inputs): the forecast is short in windy, cheap hours and long in calm, expensive ones, for example +215 MW in the calmest quarter of 2025 and −253 MW in the windiest.
- **Everyone missed the record peak:** 15,459 MW on 8 January 2026 at 17:00 Finnish time. On 8–10 January this forecast was 969 MW short on average, and Fingrid's highest forecast for 2026 was 14,376 MW. Consumption at a given temperature had grown (section 1).

### 6. What the forecast errors would have cost

A party that buys its forecast in the day-ahead market settles the rest at the imbalance price, which since November 2021 is the same whether it is short or long. Against a perfect forecast it pays *(actual − forecast) × (imbalance price − day-ahead price)* more, and gains when that product is negative. This uses [eSett](https://opendata.esett.com)'s 15-minute imbalance prices, applies each hour's error to its four quarter-hours at their own prices, and leaves out fees. These are the sums for a party with the whole country's consumption, taking prices as given. *Net* adds up the quarter-hour amounts with their sign; *gross* adds them up without it, the money at stake. A test checks this table against `results/results.json`.

| Forecast | 2025 net (M€) | 2025 net (€ per MWh consumed) | 2025 gross (M€) | 2026 Jan–Nov net (M€) | 2026 net (€ per MWh consumed) | 2026 gross (M€) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| this project's forecast | 19.7 | 0.23 | 179 | −18.0 | −0.23 | 132 |
| the earlier model (predicts the level) | 20.5 | 0.24 | 178 | −28.1 | −0.35 | 129 |
| Fingrid's forecast | 16.5 | 0.19 | 150 | −17.0 | −0.21 | 120 |
| same hour two days earlier | 33.4 | 0.40 | 277 | −13.9 | −0.17 | 212 |
| observed temperature + observed wind | 19.8 | 0.23 | 173 | −12.7 | −0.16 | 132 |

- **The net result flips sign between the years, for every forecast:** all paid in 2025 and all gained in 2026, about €0.2 per MWh consumed either way. The gap between imbalance and day-ahead price follows the whole system's imbalance, and the forecast's errors hardly move with it (correlations of −0.09 to 0.03).
- **Even the cold peak earned money.** On 8–10 January 2026 the imbalance price averaged €72/MWh below the day-ahead price, because the market had bought more than it used, so the 969 MW shortfall earned €4.9M. When the system is short, the same shortfall costs.
- **Here, more accuracy meant less money at stake, not a lower bill.** From the naive forecast to this project's to Fingrid's, the gross falls from €277M to €179M to €150M in 2025, and from €212M to €132M to €120M in 2026. It isn't guaranteed: in 2025 the earlier model has slightly less at stake despite a higher MAE.
- **Limits:** a party this large would move the imbalance price, a real portfolio's errors aren't the national ones, and intraday trading is left out. [`docs/forecast.md`](docs/forecast.md#imbalance-cost-the-breakdowns) has the breakdowns, the extreme hours and a check with capped prices.

### 7. From plan to P&L: a hypothetical wind portfolio

The calculation chain from an operational plan to money, for a hypothetical portfolio of **2 % of Finland's wind output** (about 50 MW on average). It sells 2 % of Fingrid's day-ahead wind forecast in the day-ahead auction (an illustrative benchmark: Fingrid's forecast uses the first hour's day-ahead price, so a producer couldn't have sent exactly this), and the difference from its measured output is settled at eSett's imbalance price:
- realised revenue = plan × day-ahead price + (actual − plan) × imbalance price;
- the plan's value once the auction has cleared, plan × day-ahead price, is the financial forecast;
- the gap between them splits exactly into a volume effect, (actual − plan) × day-ahead price, and a price effect, (actual − plan) × (imbalance price − day-ahead price): the imbalance spread, as the plan is valued at the cleared day-ahead price.

The code is small, pure functions with hand-calculated tests. [`docs/plan-to-pnl.md`](docs/plan-to-pnl.md) has the monthly tables, the data handling and the limits, and a test checks this table against `results/results.json`.

| Hypothetical portfolio | 2025 | 2026 Jan–Nov |
| --- | ---: | ---: |
| Output (GWh) | 431 | 408 |
| Baseload price (€/MWh) | 40.47 | 59.69 |
| Capture price (€/MWh) | 22.30 | 39.08 |
| Capture rate | 55.1 % | 65.5 % |
| Profile cost (€ per MWh produced) | 18.16 | 20.62 |
| Imbalance cost (€ per MWh produced) | 5.15 | 3.94 |
| Realised revenue (€ per MWh produced) | 17.15 | 35.13 |
| Plan value, the financial forecast (M€) | 10.23 | 17.02 |
| Realised revenue (M€) | 7.39 | 14.33 |
| Gap (M€) | −2.83 | −2.69 |
| of which volume effect (M€) | −0.61 | −1.08 |
| of which price effect (M€) | −2.22 | −1.61 |

- **Wind loses value twice.** Producing most when prices are low costs €18–21/MWh against baseload (the profile cost). Selling the forecast and settling the misses at imbalance prices costs another €3.9–5.2/MWh.
- **Realised revenue fell 28 % short of the financial forecast in 2025 and 16 % in 2026.** Measured output ran 5–9 % below Fingrid's forecast, which is the volume effect (22 % and 40 % of the gap). The rest is the price effect, and it comes from timing: when wind falls short of its forecast, the imbalance price tends to be above the day-ahead price, so the shortfall is bought back dear, and when it beats the forecast the surplus tends to sell cheap. National wind misses are a large part of the system's imbalance, unlike the consumption forecast's in section 6.
- **Limits:** a hypothetical portfolio, not a real company's. National forecast errors are smoother than a single farm's, and its plan is Fingrid's forecast, not its own. 2026 has 11 months; over January–November 2025 the capture rate was 54.0 % and the imbalance cost €5.45/MWh. Volumes are hourly means of 15-minute data. No intraday trading or curtailment decisions are modelled; the measured output includes whatever curtailment producers did. One imbalance price for short and long, no fees, and spot prices only: no forward or price-curve valuation.

### What this means for a trader

- **The risk is in cold, calm hours, and in their tail.** In 2024 to November 2026, below −10 °C with little wind, the median price was €148/MWh, one hour in ten was above €315/MWh and the highest was €1,896/MWh; with the most wind, the median was €81/MWh and the 90th percentile €132/MWh. A short position on a cold, calm day is the expensive one.
- **Don't value wind at the baseload price.** In 2025 wind earned 55 % of it, so valuing a PPA or portfolio at the average price would overstate wind revenue by about 80 % (€40 against €22/MWh). The capture rate moves a lot from year to year (55 % → 65.5 %).
- **Value wind after imbalance too, not only after its profile.** In the hypothetical portfolio of section 7, settling forecast misses at imbalance prices cost another €3.9–5.2/MWh produced on top of the profile cost, 10–23 % of the capture price, because the imbalance price tends to move against the miss. With the over-forecast volume as well, realised revenue fell 16–28 % short of the plan's value at the day-ahead price.
- **Wind is a candidate input for a price model, not a price forecast by itself.** The association is strongest at high residual load, Fingrid's wind forecast misses by 423–438 MW on average, and in summer it may only be published at gate closure. A price model built on it would need its own out-of-sample test, which this project doesn't do.
- **A better consumption forecast lowers the money at stake, not the expected imbalance bill.** What the error costs depends on which way the whole system is out of balance (section 6). Lowering the bill itself would take a view on that direction, which this project doesn't forecast.
- **15-minute prices do differ within the hour.** Since October 2025 the most and least expensive quarters of an hour differ by €7.4/MWh at the median and €41.7/MWh at the 90th percentile, and by more than €10/MWh in 43 % of hours. That is what batteries and flexible load can earn by shifting within the hour.

## How the data is handled

- **Time:** every series is joined on UTC hours; daily figures and calendar features use Finnish time, so daylight saving is handled. Fingrid's 15-minute data is averaged to hours.
- **Revised data:** the series were downloaded in December 2026, so they are Fingrid's final values, which may differ slightly from what was published by noon on D−1.
- **Gaps stay gaps:** nothing is filled in, and a test hour is skipped if any of its inputs is missing.
- **Temperature quality:** only station readings without a quality flag from the lakehouse's checks are used.

[`docs/methods.md`](docs/methods.md) has the counts and the edge cases.

## Run it

```bash
py -3.12 -m venv .venv && . .venv/Scripts/activate    # Git Bash; Linux/macOS: python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.lock && pip install --no-deps -e .   # the exact versions results/ was made with
pytest && ruff check src tests
python -m fi_power_weather.fetch_prices                # hourly and 15-minute day-ahead prices -> data/raw/ (not committed, see below)
python -m fi_power_weather.fetch_imbalance             # 15-minute imbalance prices -> data/raw/ (optional, not committed)
python -m fi_power_weather.analysis                    # figures -> docs/images/, numbers -> results/
python -m fi_power_weather.experiments                 # the model experiments -> results/bias_experiments.csv
```

The consumption, wind and temperature series are committed under `data/derived/`, so the analysis runs without API keys. It does need the prices, which are not committed, so CI runs the tests and lint but not the analysis. `results.json` records the Python and package versions it was made with. To refresh the committed series:
- **Fingrid:** run `python -m fi_power_weather.fetch_fingrid` with a free key from [data.fingrid.fi](https://data.fingrid.fi) in `FINGRID_API_KEY`.
- **Temperature forecasts:** run `python -m fi_power_weather.fetch_weather_forecast` (no key needed; Open-Meteo's free API is for non-commercial use).
- **Temperature:** run `python -m fi_power_weather.export_temperature <warehouse-id>` with `DATABRICKS_HOST` and `DATABRICKS_TOKEN` for the lakehouse workspace.

## Data and licences

- **Fingrid**, datasets 124 (electricity consumption in Finland), 75 (wind power generation), 165 (electricity consumption forecast, updated once a day) and 246 (wind power generation forecast, updated once a day): [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Hourly means of them are in `data/derived/`.
- **Finnish Meteorological Institute** station observations: [CC BY 4.0](https://en.ilmatieteenlaitos.fi/open-data-licence). They are processed in [fmi-weather-lakehouse](https://github.com/MedalKing/fmi-weather-lakehouse), and hourly means by region are in `data/derived/`.
- **Open-Meteo** archived forecasts ([Previous Runs API](https://open-meteo.com/en/docs/previous-runs-api), ECMWF IFS 0.25°): [CC BY 4.0](https://open-meteo.com/en/licence), weather data by [Open-Meteo.com](https://open-meteo.com), from ECMWF open data (CC BY 4.0). Open-Meteo's free API is for non-commercial use, which this project is. Hourly means over 14 towns are in `data/derived/`.
- **Day-ahead prices** for the Finnish bidding zone (EUR/MWh, VAT 0): Nord Pool owns this data. They are fetched from the [sahkotin.fi](https://sahkotin.fi) API, which republishes them and allows its free API for non-commercial use; this project is non-commercial and makes about a dozen requests per run. The prices themselves are never stored in this repository. Only aggregated statistics derived from them are in `results/` and the figures: yearly means, medians over bins of at least 50 hours, shares of negative hours and the error splits. They can't be turned back into hourly prices.
- **Imbalance prices** for Finland (EUR/MWh, 15 minutes, from 2025) and their difference from the day-ahead price: [eSett Open Data](https://opendata.esett.com), EXP14 single balance prices. eSett's terms say the data is public for everyone and needs no authorization, and name no licence. The downloaded file isn't stored here: its two columns together would give back Nord Pool's day-ahead prices. Only the sums and means in `results.json`, sections 6 and 7, `docs/forecast.md` and `docs/plan-to-pnl.md` are, plus the one extreme hour quoted there.

**What each licence covers:**
- **Code** (`src/`, `tests/`): [MIT](LICENSE).
- **Data** in `data/derived/`: CC BY 4.0 from Fingrid, FMI and Open-Meteo, aggregated to hourly means. [`data/derived/README.md`](data/derived/README.md) lists the files and the attribution.
- **Figures and results from Fingrid, FMI and Open-Meteo data only** (`heating-curve.png`, `forecast-peak-week.png`, and the forecast and coverage numbers in `results/`): CC BY 4.0 with the same attribution.
- **Figures and statistics derived from Nord Pool prices** (`price-temperature-wind.png`, `yearly-wind-negative-prices.png`, `wind-value-residual-load.png`, the market statistics, the price statistics, the error split by price, the imbalance costs and the plan-to-P&L figures in `results/results.json`): not under CC BY 4.0; the underlying prices belong to Nord Pool, which each figure names as the source. The imbalance costs and the plan-to-P&L figures also use eSett's imbalance prices.
- Each figure carries a source line.

## How this was built

I built this with AI coding agents under my direction. I chose:
- the questions;
- the forecast setup, including what is known at noon on D−1;
- the checks for leakage;
- what to report, including the bias and the open questions.
