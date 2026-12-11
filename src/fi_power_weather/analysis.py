"""Build every figure and number in the README: python -m fi_power_weather.analysis"""
import json
import platform
from importlib.metadata import version
from pathlib import Path
from zoneinfo import ZoneInfo

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from fi_power_weather import data, forecast, pnl

IMG, RES = Path("docs/images"), Path("results")
INK, MUTED, GRID = "#1f2328", "#6e7781", "#d8dee4"
BLUE, ORANGE, GREEN = "#0969da", "#bc4c00", "#1a7f37"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED,
                     "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "figure.dpi": 150})


SOURCES = "Data: Fingrid (CC BY 4.0), FMI (CC BY 4.0)"
YEAR_COLORS = {2023: "#8ab4f8", 2024: BLUE, 2025: "#0a3069"}


BREAKPOINTS_C = np.arange(5, 20.01, 0.25)


def _hinge_fit(t, y, groups, breakpoints=BREAKPOINTS_C):
    """Least-squares fit of y = level[group] + slope * max(k - t, 0): one breakpoint k (from a
    grid) and one slope, with a separate level per group, so that a group that is higher
    overall does not move the breakpoint. Returns (k, slope, {group: level})."""
    keys = sorted(set(groups))
    dummies = np.c_[[groups == g for g in keys]].T.astype(float)
    best = None
    for k in breakpoints:
        X = np.c_[np.clip(k - t, 0, None), dummies]
        coef = np.linalg.lstsq(X, y, rcond=None)[0]
        sse = float(((X @ coef - y) ** 2).sum())
        if best is None or sse < best[0]:
            best = (sse, float(k), coef)
    _, k, coef = best
    return k, float(coef[0]), {int(g): float(v) for g, v in zip(keys, coef[1:], strict=True)}


def heating_curve(df, out):
    """Daily consumption against temperature, 2023-2025: flat above a breakpoint, linear below it,
    with a level per year. Also the temperature-adjusted level of every year 2017-2025, holding the
    2023-2025 breakpoint and slope fixed."""
    days = data.daily_local(df).dropna(subset=["consumption_mw", "temp_south_c"])
    d = days[(days.index.year >= 2023) & (days.index.year <= 2025)]
    t, y, years = d.temp_south_c.to_numpy(), d.consumption_mw.to_numpy(), d.index.year.to_numpy()
    k, slope, levels = _hinge_fit(t, y, years)
    per_year = {yr: _hinge_fit(t[years == yr], y[years == yr], years[years == yr])[0] for yr in YEAR_COLORS}
    a = days[(days.index.year >= 2017) & (days.index.year <= 2025)]
    adjusted = a.consumption_mw - slope * np.clip(k - a.temp_south_c, 0, None)
    adjusted_by_year = adjusted.groupby(a.index.year).mean()
    fig, ax = plt.subplots(figsize=(7, 4.2))
    xs = np.linspace(t.min(), t.max(), 200)
    for yr, color in YEAR_COLORS.items():
        m = years == yr
        ax.scatter(t[m], y[m] / 1000, s=6, alpha=0.5, color=color, linewidths=0, label=str(yr))
        ax.plot(xs, (levels[yr] + slope * np.clip(k - xs, 0, None)) / 1000, color=color, lw=1.6)
    ax.plot([], [], color=MUTED, lw=1.6, label=f"fit: {slope:.0f} MW per °C colder below {k:g} °C")
    ax.set_xlabel("Daily mean temperature, southern and central Finland (°C)")
    ax.set_ylabel("Daily mean consumption (GW)")
    ax.set_title("Colder days use more electricity (2023–2025, one dot per day)", loc="left", color=INK)
    ax.legend(frameon=False, markerscale=2)
    fig.text(0.01, 0.01, SOURCES, color=MUTED, fontsize=7)
    fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig(out); plt.close(fig)
    below = y[t < k]
    return {"days": int(len(d)), "breakpoint_c": k, "breakpoint_c_each_year_alone": per_year,
            "days_below_breakpoint": int(len(below)), "mw_per_degree_colder": round(slope, 1),
            "pct_of_mean_per_degree": round(slope / float(below.mean()) * 100, 2),
            "level_above_breakpoint_mw_by_year": {yr: round(v, 0) for yr, v in levels.items()},
            "temperature_adjusted_mean_mw_2017_2025": adjusted_by_year.round(0).to_dict()}


def price_grid(df, out):
    h = df[df.index >= "2024-01-01"].dropna(subset=["price_eur_mwh", "wind_mw", "temp_south_c"])
    q = h.wind_mw.quantile([0.25, 0.5, 0.75]).round(-1)
    wind_bins = [-np.inf, q[0.25], q[0.5], q[0.75], np.inf]
    wind_lab = [f"< {q[0.25]/1000:.1f} GW", f"{q[0.25]/1000:.1f}–{q[0.5]/1000:.1f} GW", f"{q[0.5]/1000:.1f}–{q[0.75]/1000:.1f} GW",
                f"> {q[0.75]/1000:.1f} GW"]
    temp_bins, temp_lab = [-np.inf, -10, 0, 10, np.inf], ["below −10 °C", "−10 to 0 °C", "0 to 10 °C", "above 10 °C"]
    h = h.assign(w=pd.cut(h.wind_mw, wind_bins, labels=wind_lab), t=pd.cut(h.temp_south_c, temp_bins, labels=temp_lab))
    med = h.pivot_table(index="t", columns="w", values="price_eur_mwh", aggfunc="median", observed=False)
    neg = h.pivot_table(index="t", columns="w", values="price_eur_mwh", aggfunc=lambda s: (s < 0).mean() * 100, observed=False)
    p90 = h.pivot_table(index="t", columns="w", values="price_eur_mwh", aggfunc=lambda s: s.quantile(0.9), observed=False)
    top = h.pivot_table(index="t", columns="w", values="price_eur_mwh", aggfunc="max", observed=False)
    n = h.pivot_table(index="t", columns="w", values="price_eur_mwh", aggfunc="size", observed=False)
    fig, ax = plt.subplots(figsize=(7, 3.8))
    ax.imshow(med.values, cmap="YlOrBr", aspect="auto", vmin=0, vmax=np.nanmax(med.values))
    for i in range(med.shape[0]):
        for j in range(med.shape[1]):
            v = med.values[i, j]
            ax.text(j, i, f"{v:.0f}\n({n.values[i, j]:,} h)", ha="center", va="center", fontsize=8.5,
                    color="white" if v > 0.6 * np.nanmax(med.values) else INK)
    ax.set_xticks(range(4), wind_lab); ax.set_yticks(range(4), temp_lab); ax.grid(False)
    ax.set_xlabel("Wind power output in Finland (quartiles of hours)")
    ax.set_title("Median day-ahead price, EUR/MWh, by temperature and wind (2024 – Nov 2026)", loc="left", color=INK, fontsize=10)
    fig.text(0.01, 0.01, SOURCES + "; prices: Nord Pool via sahkotin.fi", color=MUTED, fontsize=7)
    fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig(out); plt.close(fig)
    return {"hours": int(len(h)), "first_hour_utc": str(h.index[0]), "median_eur_mwh": med.round(1).to_dict(orient="index"),
            "p90_eur_mwh": p90.round(1).to_dict(orient="index"), "max_eur_mwh": top.round(1).to_dict(orient="index"),
            "negative_price_pct": neg.round(1).to_dict(orient="index")}


def yearly(df, out):
    y = df.groupby(df.index.year).agg(wind_gw=("wind_mw", "mean"), price=("price_eur_mwh", "mean"),
                                      median_price=("price_eur_mwh", "median"),
                                      negative_pct=("price_eur_mwh", lambda s: (s < 0).mean() * 100),
                                      consumption_gw=("consumption_mw", "mean"))
    y["wind_gw"] /= 1000; y["consumption_gw"] /= 1000
    fig, (a1, a2, a3) = plt.subplots(1, 3, figsize=(12, 3.6))
    lab = [str(i) if i < 2026 else "2026*" for i in y.index]
    a1.bar(lab, y.wind_gw, color=GREEN); a1.set_title("Mean wind power output (GW)", loc="left", color=INK)
    a2.bar(lab, y.negative_pct, color=ORANGE); a2.set_title("Hours with a negative price (%)", loc="left", color=INK)
    a3.bar(lab, y.price, color=MUTED); a3.set_title("Mean day-ahead price (EUR/MWh)", loc="left", color=INK)
    for a in (a1, a2, a3):
        a.tick_params(axis="x", rotation=60)
    fig.text(0.01, 0.01, "* January–November.   Data: Fingrid (CC BY 4.0); prices: Nord Pool via sahkotin.fi",
             color=MUTED, fontsize=7)
    fig.tight_layout(rect=(0, 0.04, 1, 1)); fig.savefig(out); plt.close(fig)
    return y.round(2).to_dict(orient="index")


MARKET_YEARS = {2023: "#b6d4fb", 2024: "#5a9bf0", 2025: BLUE, 2026: "#0a3069"}  # one hue, light to dark by year


def _ols(y, X):
    return np.linalg.lstsq(X, y, rcond=None)[0]


RESIDUAL_BANDS_GW = ((3, 6), (6, 9), (9, 12))


def _wind_slope(h, m):
    """Price (EUR/MWh) per GW of wind and per GW of consumption over the hours m, with hour-of-day
    and month dummies. An association in that year's data, not a causal effect."""
    loc = h.index.tz_convert(forecast.TZ)
    X = np.c_[h.wind_mw[m] / 1000, h.consumption_mw[m] / 1000,
              pd.get_dummies(loc.hour[m]).to_numpy(float), pd.get_dummies(loc.month[m]).to_numpy(float)[:, 1:]]
    coef = _ols(h.price_eur_mwh[m].to_numpy(), X)
    return round(float(coef[0]), 1), round(float(coef[1]), 1)


def market(df, quarters, out):
    """Wind capture rate by year, price against residual load (consumption - wind), the price
    association with wind (overall and by residual-load band), and negative prices and
    within-hour spreads in the 15-minute prices. Years are UTC years, as in yearly();
    comparisons with 2026 use January-November of both years."""
    h = df.dropna(subset=["price_eur_mwh", "wind_mw", "consumption_mw"])
    yr = h.index.year
    capture = (h.wind_mw * h.price_eur_mwh).groupby(yr).sum() / h.wind_mw.groupby(yr).sum()
    mean = h.price_eur_mwh.groupby(yr).mean()
    rate = (capture / mean * 100)
    resid_all = (h.consumption_mw - h.wind_mw) / 1000
    per_gw, by_band = {}, {}
    for y in MARKET_YEARS:
        m = yr == y
        w, c = _wind_slope(h, m)
        per_gw[y] = {"wind": w, "consumption": c}
        by_band[y] = {f"{lo}-{hi} GW": _wind_slope(h, m & (resid_all >= lo) & (resid_all < hi))[0] for lo, hi in RESIDUAL_BANDS_GW}
    jan_nov = h[h.index.month <= 11]
    jy = jan_nov.index.year
    windy_jn = jan_nov[jan_nov.wind_mw > 5000]
    jan_nov_stats = {
        "mean_consumption_mw": jan_nov.consumption_mw.groupby(jy).mean().round(0).to_dict(),
        "wind_capture_rate_pct": ((jan_nov.wind_mw * jan_nov.price_eur_mwh).groupby(jy).sum() / jan_nov.wind_mw.groupby(jy).sum()
                                  / jan_nov.price_eur_mwh.groupby(jy).mean() * 100).round(1).to_dict(),
        "hours_wind_above_5gw": windy_jn.groupby(windy_jn.index.year).size().to_dict(),
        "mean_consumption_wind_above_5gw_mw": windy_jn.consumption_mw.groupby(windy_jn.index.year).mean().round(0).to_dict(),
        "median_price_wind_above_5gw_eur_mwh": windy_jn.price_eur_mwh.groupby(windy_jn.index.year).median().round(1).to_dict(),
        "negative_pct_wind_above_5gw": windy_jn.price_eur_mwh.groupby(windy_jn.index.year).apply(lambda s: (s < 0).mean() * 100).round(1).to_dict(),
        "price_at_most_5_eur_mwh_pct": jan_nov.price_eur_mwh.groupby(jy).apply(lambda s: (s <= 5).mean() * 100).round(1).to_dict(),
        "negative_pct": jan_nov.price_eur_mwh.groupby(jy).apply(lambda s: (s < 0).mean() * 100).round(1).to_dict()}
    neg_by_month = (h.price_eur_mwh < 0).groupby([yr, h.index.month]).mean() * 100
    resid = (h.consumption_mw - h.wind_mw) / 1000
    bins = np.arange(2, 15.01, 0.5)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 4.2), gridspec_kw={"width_ratios": [1, 1.4]})
    lab = [str(i) if i < 2026 else "2026*" for i in rate.index]
    a1.bar(lab, rate, color=GREEN)
    a1.axhline(100, color=MUTED, lw=0.8)
    a1.set_ylim(0, 110)
    a1.set_title("Wind capture rate: price wind earns ÷ mean price (%)", loc="left", color=INK, fontsize=10)
    a1.tick_params(axis="x", rotation=60)
    a1.grid(axis="x", visible=False)
    curves = {}
    for y, color in MARKET_YEARS.items():
        m = yr == y
        med = h.price_eur_mwh[m].groupby(pd.cut(resid[m], bins), observed=True).agg(["median", "size"])
        med = med[med["size"] >= 50]
        x = [iv.mid for iv in med.index]
        curves[y] = {f"{xi:.2f}": round(float(v), 1) for xi, v in zip(x, med["median"], strict=True)}
        a2.plot(x, med["median"], color=color, lw=2, label="2026*" if y == 2026 else str(y))
    a2.legend(frameon=False, loc="upper left")
    a2.set_xlabel("Residual load: consumption − wind power (GW)")
    a2.set_ylabel("Median day-ahead price (EUR/MWh)")
    a2.set_title("Price rises with the load that wind leaves for other plants", loc="left", color=INK, fontsize=10)
    fig.text(0.01, 0.01, "* January–November. Bins of 0.5 GW with at least 50 hours.   Data: Fingrid (CC BY 4.0); "
             "prices: Nord Pool via sahkotin.fi", color=MUTED, fontsize=7)
    fig.tight_layout(rect=(0, 0.04, 1, 1)); fig.savefig(out); plt.close(fig)
    windy = h[h.wind_mw > 5000]
    wy = windy.index.year
    res = {"wind_capture_price_eur_mwh": capture.round(2).to_dict(), "wind_capture_rate_pct": rate.round(1).to_dict(),
           "mean_price_eur_mwh": mean.round(2).to_dict(),
           "price_per_gw_eur_mwh": per_gw, "price_per_gw_wind_by_residual_load_eur_mwh": by_band,
           "january_to_november": jan_nov_stats,
           "negative_price_pct_by_month": {int(y): {int(mo): round(float(v), 1) for (yy, mo), v in neg_by_month.items() if yy == y}
                                           for y in (2025, 2026)},
           "wind_forecast_error_mw": {
               y: {"mae": round(float((df.wind_forecast_mw - df.wind_mw)[df.index.year == y].abs().mean()), 0),
                   "bias": round(float((df.wind_forecast_mw - df.wind_mw)[df.index.year == y].mean()), 0)}
               for y in (2025, 2026)} if "wind_forecast_mw" in df else None,
           "median_price_by_residual_load_gw": curves,
           "hours_wind_above_5gw": {
               "hours": windy.groupby(wy).size().to_dict(),
               "median_price_eur_mwh": windy.price_eur_mwh.groupby(wy).median().round(1).to_dict(),
               "negative_pct": windy.price_eur_mwh.groupby(wy).apply(lambda s: (s < 0).mean() * 100).round(1).to_dict(),
               "mean_consumption_mw": windy.consumption_mw.groupby(wy).mean().round(0).to_dict()},
           "price_at_most_5_eur_mwh_pct": h.price_eur_mwh.groupby(yr).apply(lambda s: (s <= 5).mean() * 100).round(1).to_dict()}
    q = None if quarters is None else quarters[quarters.index <= h.index[-1] + pd.Timedelta(minutes=45)].dropna()
    if q is not None and len(q):
        hourly = df.price_eur_mwh[(df.index >= q.index[0]) & (df.index <= q.index[-1])].dropna()
        spread = q.groupby(q.index.floor("h")).agg(lambda s: s.max() - s.min())
        res["since_15_minute_products"] = {
            "within_hour_spread_eur_mwh": {"mean": round(float(spread.mean()), 1), "median": round(float(spread.median()), 1),
                                           "p90": round(float(spread.quantile(0.9)), 1),
                                           "hours_above_10_pct": round(float((spread > 10).mean() * 100), 1)},
            "first_quarter_utc": str(q.index[0]), "quarters": int(len(q)),
            "negative_quarters_pct": round(float((q < 0).mean() * 100), 2),
            "negative_hourly_means_pct": round(float((hourly < 0).mean() * 100), 2),
            "hours_with_a_negative_quarter_pct": round(float((q < 0).groupby(q.index.floor("h")).max().mean() * 100), 2)}
    return res


# The diagnostics use the models with real forecast inputs; observed wind is the perfect-wind reference.
GBM_FC = "gradient boosting, temperature forecast"
GBM_FC_WIND = "gradient boosting, temperature forecast + wind forecast"
GBM_OBS_OBS = "gradient boosting, observed temperature + observed wind"


def forecast_week(df, preds, out):
    """Forecasts in the week around the highest-consumption day of 2026, and the record hour."""
    p = preds["2026 Jan-Nov"]
    local = p.index.tz_convert(forecast.TZ)
    day = pd.Series(p["actual"].values, index=local).resample("D").mean()
    peak = day.idxmax().normalize()
    start = peak - pd.Timedelta(days=3)
    w = p[(local >= start) & (local < start + pd.Timedelta(days=7))]
    wl = w.index.tz_convert(forecast.TZ)
    fig, ax = plt.subplots(figsize=(9, 4.3))
    ax.plot(wl, w["actual"] / 1000, color=INK, lw=2, label="actual")
    ax.plot(wl, w["Fingrid's forecast"] / 1000, color=GREEN, lw=1.2, ls="--", label="Fingrid's day-ahead forecast")
    ax.plot(wl, w[GBM_FC] / 1000, color=MUTED, lw=1.2, label="this model, temperature forecast")
    ax.plot(wl, w[GBM_FC_WIND] / 1000, color=BLUE, lw=1.5, label="… + Fingrid's wind forecast")
    ax.set_ylabel("Consumption (GW)")
    ax.xaxis.set_major_locator(mdates.DayLocator(tz=ZoneInfo(forecast.TZ)))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%a %d.%m.", tz=ZoneInfo(forecast.TZ)))
    ax.set_xlabel("Finnish time (midnight ticks)")
    ax.set_title(f"Day-ahead forecasts in the week around the highest-consumption day of 2026 ({peak:%d.%m.%Y})",
                 loc="left", color=INK, fontsize=10)
    ax.legend(frameon=False, ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.16), fontsize=8.5)
    fig.text(0.01, 0.01, SOURCES + ", Open-Meteo.com (CC BY 4.0)", color=MUTED, fontsize=7)
    fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig(out); plt.close(fig)
    rec = p["actual"].idxmax()
    tl = df.index.tz_convert(forecast.TZ)
    train = df.loc[(tl >= pd.Timestamp(forecast.TRAIN[0], tz=forecast.TZ))
                   & (tl < pd.Timestamp(forecast.TRAIN[1], tz=forecast.TZ) + pd.Timedelta(days=1)), "consumption_mw"]
    miss = (w[GBM_FC_WIND] - w["actual"])[(wl >= peak - pd.Timedelta(days=1)) & (wl < peak + pd.Timedelta(days=2))]
    return {"peak_day": f"{peak:%Y-%m-%d}",
            "record_hour_local": f"{rec.tz_convert(forecast.TZ):%Y-%m-%d %H:%M}",
            "record_mw": round(float(p["actual"].max()), 0),
            "record_hour_temp_south_c": round(float(df.loc[rec, "temp_south_c"]), 1),
            "coldest_hour_2026_temp_south_c": round(float(df.loc[p.index, "temp_south_c"].min()), 1),
            "coldest_hour_2017_2024_temp_south_c": round(float(df.loc[train.index, "temp_south_c"].min()), 1),
            "max_consumption_2017_2024_mw": round(float(train.max()), 0),
            "max_consumption_before_2026_mw": round(float(df.loc[tl < pd.Timestamp("2026-01-01", tz=forecast.TZ), "consumption_mw"].max()), 0),
            "max_prediction_2026_mw": {m: round(float(p[m].max()), 0) for m in (GBM_FC, GBM_FC_WIND, "Fingrid's forecast")},
            "main_model_error_peak_day_and_neighbours_mw": {
                "mean": round(float(miss.mean()), 0), "worst_hour": round(float(miss.min()), 0)}}


def bias_profile(df, preds):
    """Mean error (forecast - actual) of three gradient-boosting variants, split several ways.

    The wind and price splits use the observed wind and price of the hour, which are not
    known when the forecast is made: they diagnose the error, they are not inputs."""
    out = {}
    for period in forecast.TESTS:
        p = preds[period]
        loc = p.index.tz_convert(forecast.TZ)
        wind, price, temp = df.loc[p.index, "wind_mw"], df.loc[p.index, "price_eur_mwh"], df.loc[p.index, "temp_south_c"]
        wind_q = pd.qcut(wind, 4, labels=["calmest quarter", "2nd", "3rd", "windiest quarter"])
        price_b = pd.cut(price, [-np.inf, 0, 10, 50, 100, np.inf], labels=["below 0", "0-10", "10-50", "50-100", "above 100"])
        temp_b = pd.cut(temp, [-np.inf, -10, 0, 10, np.inf], labels=["below -10", "-10 to 0", "0 to 10", "above 10"])
        out[period] = {}
        for m in (GBM_FC, GBM_FC_WIND, GBM_OBS_OBS):
            err = p[m] - p["actual"]
            out[period][m] = {
                "by_month": err.groupby(loc.month).mean().round(0).to_dict(),
                "night_00_06": round(float(err[loc.hour < 6].mean()), 0),
                "day_08_20": round(float(err[(loc.hour >= 8) & (loc.hour < 20)].mean()), 0),
                "by_observed_wind_quartile": err.groupby(wind_q, observed=False).mean().round(0).to_dict(),
                "by_observed_price_eur_mwh": err.groupby(price_b, observed=False).mean().round(0).to_dict(),
                "by_temperature_c": err.groupby(temp_b, observed=False).mean().round(0).to_dict()}
    return out


def level_model(df, preds):
    """Test-period predictions of the earlier model, which predicts the level instead of the
    change (temperature forecast + wind forecast, gradient boosting), on the hours of preds."""
    test, observed = forecast.features(df, "forecast"), forecast.features(df, "actual")
    num = forecast.numeric("forecast", "forecast")
    return {period: forecast._fit_predict(observed, forecast.TRAIN[1], test.loc[p.index], True, num,
                                          predict_change=False)["gradient boosting"]
            for period, p in preds.items()}


IMBALANCE_MODELS = {  # README name: column in preds
    "this project's forecast": GBM_FC_WIND,
    "the earlier model (predicts the level)": "level",
    "Fingrid's forecast": "Fingrid's forecast",
    "same hour two days earlier": "same hour two days earlier",
    "observed temperature + observed wind": GBM_OBS_OBS,
}
PEAK_DAYS = ("2026-01-08", "2026-01-10")  # Finnish calendar days, inclusive


def _meur(x):
    return round(float(x) / 1e6, 2)


def imbalance_cost(df, preds, imb, level=None):
    """What each forecast's error would have cost in the imbalance settlement.

    A party that buys its forecast F in the day-ahead market and consumes A settles A - F
    at the imbalance price, so against a perfect forecast it pays (A - F) x (imbalance price
    - day-ahead price) more: the spread. Since November 2021 the price is the same for being
    short or long. Each hour's error is applied to its four quarter-hours, whose own prices
    are used; consumption is only known per hour here. Positive is a cost, negative a gain.
    eSett's fees are left out, and prices are taken as given: a party this large would move
    them. "gross" sums the quarter-hour amounts without sign, the money at stake."""
    spread = imb["imbalance_minus_dayahead_eur_mwh"]
    hour_of = spread.index.floor("h")
    hourly = spread.groupby(hour_of).agg(["mean", "count"])
    capped = spread.clip(-500, 500).groupby(hour_of).mean()  # each quarter capped before averaging
    abs_q = spread.abs().groupby(hour_of).mean()  # |error x spread| summed over quarters = |error| x this
    out = {}
    for period, p in preds.items():
        p = p.assign(level=level[period]) if level is not None else p
        h = hourly.reindex(p.index)
        ok = h["count"] == 4
        p, s = p[ok], h.loc[ok, "mean"]
        loc = p.index.tz_convert(forecast.TZ)
        day, month = loc.normalize().tz_localize(None), loc.month
        peak = (day >= PEAK_DAYS[0]) & (day <= PEAK_DAYS[1])
        wind_q = pd.qcut(df.loc[p.index, "wind_mw"], 4, labels=["calmest quarter", "2nd", "3rd", "windiest quarter"])
        price_b = pd.cut(df.loc[p.index, "price_eur_mwh"], [-np.inf, 0, 10, 50, 100, np.inf],
                         labels=["below 0", "0-10", "10-50", "50-100", "above 100"])
        res = {"hours": int(ok.sum()), "hours_without_four_quarters": int((~ok).sum()),
               "spread_mean_eur_mwh": round(float(s.mean()), 2),
               "spread_mean_abs_eur_mwh": round(float(abs_q.reindex(p.index).mean()), 1),
               "spread_mean_by_observed_wind_quartile": s.groupby(wind_q, observed=False).mean().round(1).to_dict(),
               "spread_mean_by_observed_price_eur_mwh": s.groupby(price_b, observed=False).mean().round(1).to_dict(),
               "quarters_with_abs_spread_above_1000": int((spread[hour_of.isin(p.index)].abs() > 1000).sum()),
               "models": {}}
        if peak.any():
            res["spread_mean_8_10_january_eur_mwh"] = round(float(s[peak].mean()), 1)
        for name, col in IMBALANCE_MODELS.items():
            if col not in p:
                continue
            short = p["actual"] - p[col]  # MW short, which is MWh in an hour
            cost = short * s
            daily, monthly = cost.groupby(day).sum(), cost.groupby(month).sum()
            worst = cost.idxmax()
            res["models"][name] = {
                "net_meur": _meur(cost.sum()),
                "net_eur_per_mwh_consumed": round(float(cost.sum() / p["actual"].sum()), 2),
                "gross_meur": _meur((short.abs() * abs_q.reindex(p.index)).sum()),
                "months_with_net_cost": f"{int((monthly > 0).sum())} of {len(monthly)}",
                "daily_sd_keur": round(float(daily.std()) / 1e3, 0),
                "net_when_short_meur": _meur(cost[short > 0].sum()),
                "net_when_long_meur": _meur(cost[short < 0].sum()),
                "net_with_spread_clipped_to_500_meur": _meur((short * capped.reindex(p.index)).sum()),
                "net_from_mean_shortfall_x_mean_spread_meur": _meur(len(s) * short.mean() * s.mean()),
                "net_by_observed_wind_quartile_meur": (cost.groupby(wind_q, observed=False).sum() / 1e6).round(2).to_dict(),
                "net_by_observed_price_eur_mwh_meur": (cost.groupby(price_b, observed=False).sum() / 1e6).round(2).to_dict(),
                "corr_shortfall_spread": round(float(short.corr(s)), 2),
                "worst_hour": {"ts_utc": str(worst), "meur": _meur(cost[worst]), "short_mw": round(float(short[worst]), 0),
                               "spread_eur_mwh": round(float(s[worst]), 0)},
                **({"net_8_10_january_meur": _meur(cost[peak].sum())} if peak.any() else {}),
            }
        out[period] = res
    return out


def temperature_forecast_error(df):
    """Error of each temperature-forecast input against the observed station mean over the test
    periods (mean absolute error and mean, °C), and per month for the input the table uses."""
    lo = pd.Timestamp(forecast.TESTS["2025"][0], tz=forecast.TZ)
    hi = (pd.Timestamp(forecast.TESTS["2026 Jan-Nov"][1]) + pd.Timedelta(days=1)).tz_localize(forecast.TZ)
    out = {}
    for k in forecast.TEMP_FORECASTS:
        e = (forecast.features(df, k)["temp"] - df.temp_south_c)[(df.index >= lo) & (df.index < hi)].dropna()
        out[k] = {"hours": int(len(e)), "mae_c": round(float(e.abs().mean()), 2), "mean_c": round(float(e.mean()), 2)}
        if k == "forecast":
            out[k]["mae_c_by_month"] = e.abs().groupby(e.index.tz_convert(forecast.TZ).month).mean().round(2).to_dict()
    return out


def main():
    IMG.mkdir(parents=True, exist_ok=True); RES.mkdir(exist_ok=True)
    df = data.hourly()
    scores, preds = forecast.evaluate(df, monthly=True)
    imb = data.imbalance_quarters()
    results = {
        "coverage": {"first_hour_utc": str(df.index[0]), "last_hour_utc": str(df.index[-1]),
                     "missing_hours": df.isna().sum().astype(int).to_dict(),
                     "fingrid_quality": data.fingrid_quality()},
        "environment": {"python": platform.python_version(),
                        **{p: version(p) for p in ("pandas", "numpy", "scikit-learn", "matplotlib", "holidays")}},
        "heating_curve": heating_curve(df, IMG / "heating-curve.png"),
        "price_by_temperature_and_wind": price_grid(df, IMG / "price-temperature-wind.png"),
        "yearly": yearly(df, IMG / "yearly-wind-negative-prices.png"),
        "market": market(df, data.quarter_prices(), IMG / "wind-value-residual-load.png"),
        "temperature_forecast_error": temperature_forecast_error(df) if "om_temp_c" in df else None,
        "forecast_scores": scores.round(2).to_dict(orient="records"),
        "forecast_week": forecast_week(df, preds, IMG / "forecast-peak-week.png"),
        "forecast_bias": bias_profile(df, preds),
        "imbalance_cost": imbalance_cost(df, preds, imb, level_model(df, preds)) if imb is not None else None,
        "plan_to_pnl": (pnl.report(df, imb, {**forecast.TESTS, "2025 Jan-Nov": ("2025-01-01", "2025-11-30")})
                        if imb is not None and "wind_forecast_mw" in df else None),
    }
    for period in (results["plan_to_pnl"] or {}).values():
        if isinstance(period, dict):
            pnl.check_monthly_adds_up(period)
    (RES / "results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    scores.round(2).to_csv(RES / "forecast_scores.csv", index=False)
    print(scores.round(2).to_string())


if __name__ == "__main__":
    main()
