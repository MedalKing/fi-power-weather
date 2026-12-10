# data/derived

Hourly series used by the analysis. All timestamps are UTC, labelled by the start of the hour.

| File | Source | Content |
| --- | --- | --- |
| `fingrid_124_consumption_mw.csv.gz` | Fingrid open data, dataset 124 | Electricity consumption in Finland (MW) |
| `fingrid_75_wind_mw.csv.gz` | Fingrid open data, dataset 75 | Wind power generation (MW) |
| `fingrid_165_consumption_forecast_mw.csv.gz` | Fingrid open data, dataset 165 | Fingrid's consumption forecast, published once a day at 12:00 EET (Fingrid's wording) for the next day (MW) |
| `fingrid_246_wind_forecast_mw.csv.gz` | Fingrid open data, dataset 246 | Fingrid's wind power forecast, made once a day at 12:00 EET for the next day (MW) |
| `openmeteo_temp_south.csv.gz` | [Open-Meteo](https://open-meteo.com) Previous Runs API, ECMWF IFS 0.25° | 2 m temperature forecast, mean over 14 towns south of 64° N (°C), 2024-12 to 2026-11: from the newest runs (`om_temp_c`) and from runs about one (`om_temp_day1_c`) and two days (`om_temp_day2_c`) before the hour |
| `fmi_hourly_temperature.csv.gz` | Finnish Meteorological Institute station observations, through [fmi-weather-lakehouse](https://github.com/MedalKing/fmi-weather-lakehouse) | Mean temperature over stations south of 64° N and over all stations (°C), station counts, mean wind speed (m/s) |

**Processing:**
- **Fingrid:** hourly means of the published 5-minute, 15-minute or hourly values. `n_values` is the number of values in the hour and `n_expected` the number in a complete hour, so an hour with `n_values < n_expected` is partial. Duplicate records are counted once, and hourly records starting at hh:05 (2016–2020) are ignored unless the hour has nothing else, in which case `shifted` is 1. `src/fi_power_weather/fetch_fingrid.py` makes these files.
- **Open-Meteo:** the forecasts of 14 towns averaged per hour. `src/fi_power_weather/fetch_weather_forecast.py` makes this file and lists the towns.
- **FMI:** hourly readings without quality flags, averaged over stations. `n_south` and `n_all` are the station counts. `src/fi_power_weather/export_temperature.py` makes this file.

**Licence and attribution:**
- **Fingrid files:** contain data from Fingrid's open data service, [data.fingrid.fi](https://data.fingrid.fi), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changed: aggregated to hourly means.
- **Temperature file:** contains data from the Finnish Meteorological Institute's open data, under [CC BY 4.0](https://en.ilmatieteenlaitos.fi/open-data-licence). Changed: quality-filtered and averaged by region and hour.

- **Temperature forecast file:** weather data by [Open-Meteo.com](https://open-meteo.com), under [CC BY 4.0](https://open-meteo.com/en/licence), based on ECMWF open data (CC BY 4.0). Changed: averaged over 14 towns.

These files are not covered by the repository's MIT licence, which applies to the code only.
