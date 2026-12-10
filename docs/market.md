# What wind is worth, and why negative prices nearly vanished in 2026: the detail

The full version of section 4 of the [README](../README.md). Its numbers come from `results/results.json`.

![Wind capture rate by year, and median price against residual load](images/wind-value-residual-load.png)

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
