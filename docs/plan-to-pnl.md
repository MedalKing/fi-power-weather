# From plan to P&L: a hypothetical wind portfolio

The detail behind section 7 of the [README](../README.md): the method, the data handling, the monthly results and the limits. The code is [`src/fi_power_weather/pnl.py`](../src/fi_power_weather/pnl.py), its tests are in [`tests/test_pnl.py`](../tests/test_pnl.py), and every number here is under `plan_to_pnl` in `results/results.json`. A test checks the tables below against it.

## The portfolio

A hypothetical portfolio, not a real company's: **2 % of Finland's wind output**, about 50 MW on average in 2025–2026.
- **Plan:** 2 % of Fingrid's day-ahead wind power forecast (dataset 246), which Fingrid publishes at 12:00 EET on D−1. The portfolio sells it in the day-ahead auction.
- **Actual:** 2 % of the measured wind output (dataset 75).
- **Prices:** the Finnish day-ahead price (Nord Pool, via sahkotin.fi) and eSett's single imbalance price, the same for being short or long.

Because the portfolio is a fixed share of the whole country, every per-MWh figure is the same for any share; the euro amounts scale with it.

## The calculation chain

For each hour, with volumes in MWh (MW over one hour):

| Step | Formula |
| --- | --- |
| Day-ahead revenue | plan × day-ahead price |
| Imbalance settlement | (actual − plan) × imbalance price |
| Realised revenue | day-ahead revenue + imbalance settlement |
| Plan value (the financial forecast once the auction has cleared) | plan × day-ahead price |
| Gap | realised revenue − plan value = (actual − plan) × imbalance price |
| Volume effect | (actual − plan) × day-ahead price |
| Price effect | (actual − plan) × (imbalance price − day-ahead price) |

The volume and price effects add up to the gap exactly. Over a period:
- **capture price:** actual output valued at the day-ahead price, divided by actual output;
- **baseload price:** the mean day-ahead price over the same hours;
- **capture rate:** capture price / baseload price;
- **profile cost:** baseload price − capture price, per MWh produced;
- **imbalance cost:** (actual output valued at the day-ahead price − realised revenue) / actual output, what selling the plan instead of the actual output cost per MWh produced.

The tests work through two hours by hand: one long at a positive price, one short at a negative day-ahead price. They also check that the months add up to each period's totals, both on test data and on `results.json`.

## Data handling

- **Missing hours:** an hour is used only if the plan, the actual output, the day-ahead price and all four imbalance quarter-hours are there. In 2025 and January–November 2026 none is missing.
- **15 minutes and hours:** the imbalance price is per quarter-hour, and so is the day-ahead price since 1 October 2025. The wind series are hourly means. Each hour's volume is applied to the mean of its quarter-hour prices; the hourly day-ahead price used here equals that mean to within €0.0005/MWh. This is exact if output is flat within the hour.
- **Revised data:** the wind series were downloaded in December 2026, so they are Fingrid's final values, which may differ slightly from what was known on the day.
- **Calendar:** periods and months are Finnish calendar days and months.
- **Raw prices aren't stored:** only the sums and ratios here and in `results.json` are.

## Monthly results

The financial forecast (plan value) against the realised revenue, and the gap split into volume and price effects.

### 2025

| Month | Output (GWh) | Plan (GWh) | Capture rate | Profile cost (€/MWh) | Plan value (k€) | Realised (k€) | Gap (k€) | Volume effect (k€) | Price effect (k€) | Imbalance cost (€/MWh) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Jan | 42.7 | 49.7 | 54.4 % | 24.09 | 1,530 | 1,026 | −505 | −303 | −202 | 4.73 |
| Feb | 40.6 | 44.0 | 55.2 % | 21.17 | 1,065 | 946 | −119 | −5 | −114 | 2.80 |
| Mar | 46.4 | 49.6 | 36.7 % | 30.05 | 862 | 639 | −224 | −53 | −171 | 3.68 |
| Apr | 33.9 | 37.7 | 46.9 % | 25.32 | 790 | 188 | −602 | −30 | −572 | 16.86 |
| May | 30.5 | 34.8 | 50.2 % | 9.08 | 296 | 142 | −154 | −16 | −138 | 4.52 |
| Jun | 23.4 | 27.7 | 33.0 % | 12.45 | 166 | 11 | −155 | −23 | −132 | 5.66 |
| Jul | 17.7 | 18.8 | 70.5 % | 7.13 | 310 | 181 | −129 | −9 | −120 | 6.79 |
| Aug | 25.0 | 26.6 | 58.5 % | 22.94 | 813 | 662 | −151 | −7 | −145 | 5.79 |
| Sep | 34.4 | 35.4 | 51.9 % | 20.10 | 774 | 565 | −209 | −28 | −180 | 5.25 |
| Oct | 45.9 | 49.2 | 54.5 % | 22.26 | 1,347 | 966 | −382 | −123 | −259 | 5.63 |
| Nov | 42.4 | 43.7 | 53.6 % | 22.26 | 1,040 | 1,036 | −4 | 50 | −54 | 1.27 |
| Dec | 48.2 | 54.3 | 67.5 % | 11.67 | 1,233 | 1,033 | −200 | −65 | −135 | 2.81 |
| **Total** | 431.1 | 471.5 | 55.1 % | 18.16 | 10,228 | 7,394 | −2,834 | −611 | −2,222 | 5.15 |

### 2026 January–November

| Month | Output (GWh) | Plan (GWh) | Capture rate | Profile cost (€/MWh) | Plan value (k€) | Realised (k€) | Gap (k€) | Volume effect (k€) | Price effect (k€) | Imbalance cost (€/MWh) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Jan | 32.0 | 35.7 | 74.0 % | 30.55 | 3,148 | 2,426 | −721 | −372 | −349 | 10.89 |
| Feb | 24.3 | 28.3 | 73.3 % | 36.68 | 2,927 | 2,162 | −765 | −486 | −279 | 11.49 |
| Mar | 58.7 | 62.8 | 61.9 % | 10.60 | 1,143 | 941 | −201 | −133 | −69 | 1.17 |
| Apr | 31.9 | 34.6 | 62.6 % | 18.51 | 1,076 | 832 | −244 | −87 | −156 | 4.90 |
| May | 31.9 | 33.7 | 73.8 % | 13.86 | 1,290 | 1,101 | −189 | −44 | −145 | 4.54 |
| Jun | 26.1 | 29.4 | 63.2 % | 16.67 | 812 | 680 | −133 | −64 | −68 | 2.61 |
| Jul | 21.2 | 24.6 | 68.3 % | 4.89 | 260 | 209 | −51 | −37 | −14 | 0.65 |
| Aug | 30.3 | 32.4 | 56.0 % | 18.15 | 790 | 610 | −180 | −89 | −91 | 3.01 |
| Sep | 34.1 | 34.0 | 56.1 % | 25.00 | 1,111 | 979 | −132 | −21 | −112 | 3.28 |
| Oct | 56.7 | 56.4 | 63.1 % | 14.04 | 1,304 | 1,264 | −40 | 55 | −95 | 1.67 |
| Nov | 60.6 | 58.6 | 67.2 % | 27.02 | 3,162 | 3,124 | −38 | 193 | −231 | 3.81 |
| **Total** | 407.8 | 430.4 | 65.5 % | 20.62 | 17,022 | 14,328 | −2,693 | −1,085 | −1,609 | 3.94 |

## Why the realised revenue falls short of the plan

- **The plan is long.** Fingrid's forecast is 8.57 % above measured output in 2025 and 5.25 % in 2026, so the volume effect is negative in most months.
- **Most of the gap is the price effect, and it comes from timing.** The deviation lines up with the gap between imbalance and day-ahead price (correlation −0.12 in 2025 and −0.23 in 2026): when wind falls short of its forecast, the imbalance price tends to be above the day-ahead price, so the shortfall is bought back dear; when wind beats its forecast the surplus sells cheap. The average deviation times the average price gap accounts for only €73k and €83k; the rest, €2.30M and €1.69M lost, is timing. National wind misses are a large part of the system's imbalance; the consumption forecast's misses in section 6 of the README barely move with the price gap.
- **Curtailment shows in the data but isn't the cost.** In hours with a negative day-ahead price, output was 28 % (2025) and 37 % (2026) below plan, against 6.8 % and 4.8 % in other hours. That fits producers turning turbines down when prices are negative, which the measured output includes and the forecast doesn't; it hasn't been verified. Those hours made a small net gain (€123k and €2k), so they don't explain the gap.
- **Single months can dominate.** April 2025 has the highest imbalance cost per MWh (€16.86), and January and February 2026 the largest gaps (−€721k and −€765k).

## Limits

- **Hypothetical portfolio:** a share of national wind, not a real company's portfolio.
- **Smoother than a single farm:** national forecast errors are smoother than one farm's. A single farm's misses would be larger relative to its output but less tied to the system's imbalance, so its imbalance cost per MWh could be higher or lower.
- **Its plan is Fingrid's forecast,** not the portfolio's own, which an operator would calibrate, for example for its own curtailment.
- **Not modelled:** intraday trading, curtailment decisions, eSett's fees and balancing-service income.
- **One imbalance price** for short and long, as the Nordic settlement has used since November 2021; prices are taken as given.
- **Spot prices only:** the repository has hourly and 15-minute spot prices, so there is no forward-curve or price-curve valuation here.
