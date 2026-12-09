"""Build every figure and number in the README: python -m fi_power_weather.analysis"""
import json
import platform
from importlib.metadata import version
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from fi_power_weather import data, forecast

IMG, RES = Path("docs/images"), Path("results")
INK, MUTED, GRID = "#1f2328", "#6e7781", "#d8dee4"
BLUE, ORANGE, GREEN = "#0969da", "#bc4c00", "#1a7f37"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED,
                     "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "figure.dpi": 150})


def heating_curve(df, out):
    d = data.daily_local(df)
    d = d[(d.index.year >= 2023) & (d.index.year <= 2025)].dropna(subset=["consumption_mw", "temp_south_c"])
    cold = d[d.temp_south_c < 12]
    slope, icpt = np.polyfit(cold.temp_south_c, cold.consumption_mw, 1)
    fig, ax = plt.subplots(figsize=(7, 4.2))
    ax.scatter(d.temp_south_c, d.consumption_mw / 1000, s=6, alpha=0.35, color=BLUE, linewidths=0)
    xs = np.linspace(cold.temp_south_c.min(), 12, 50)
    ax.plot(xs, (slope * xs + icpt) / 1000, color=ORANGE, lw=2, label=f"fit below 12 °C: {abs(slope):.0f} MW per °C colder")
    ax.set_xlabel("Daily mean temperature, southern and central Finland (°C)")
    ax.set_ylabel("Daily mean consumption (GW)")
    ax.set_title("Colder days use more electricity (2023–2025, one dot per day)", loc="left", color=INK)
    ax.legend(frameon=False)
    fig.tight_layout(); fig.savefig(out); plt.close(fig)
    mean = cold.consumption_mw.mean()
    return {"days": int(len(d)), "days_below_12c": int(len(cold)), "mw_per_degree_colder": round(-slope, 1),
            "pct_of_mean_per_degree": round(-slope / mean * 100, 2)}


def price_grid(df, out):
    h = df[df.index >= "2024-01-01"].dropna(subset=["price_eur_mwh", "wind_mw", "temp_south_c"])
    q = h.wind_mw.quantile([0.25, 0.5, 0.75]).round(-1)
    wind_bins = [-np.inf, q[0.25], q[0.5], q[0.75], np.inf]
    wind_lab = [f"< {q[0.25]/1000:.1f} GW", f"{q[0.25]/1000:.1f}–{q[0.5]/1000:.1f}", f"{q[0.5]/1000:.1f}–{q[0.75]/1000:.1f}", f"> {q[0.75]/1000:.1f} GW"]
    temp_bins, temp_lab = [-np.inf, -10, 0, 10, np.inf], ["below −10 °C", "−10 to 0 °C", "0 to 10 °C", "above 10 °C"]
    h = h.assign(w=pd.cut(h.wind_mw, wind_bins, labels=wind_lab), t=pd.cut(h.temp_south_c, temp_bins, labels=temp_lab))
    med = h.pivot_table(index="t", columns="w", values="price_eur_mwh", aggfunc="median", observed=False)
    neg = h.pivot_table(index="t", columns="w", values="price_eur_mwh", aggfunc=lambda s: (s < 0).mean() * 100, observed=False)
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
    fig.tight_layout(); fig.savefig(out); plt.close(fig)
    return {"hours": int(len(h)), "median_eur_mwh": med.round(1).to_dict(orient="index"),
            "negative_price_pct": neg.round(1).to_dict(orient="index")}


def yearly(df, out):
    y = df.groupby(df.index.year).agg(wind_gw=("wind_mw", "mean"), price=("price_eur_mwh", "mean"),
                                      median_price=("price_eur_mwh", "median"),
                                      negative_pct=("price_eur_mwh", lambda s: (s < 0).mean() * 100),
                                      consumption_gw=("consumption_mw", "mean"))
    y["wind_gw"] /= 1000; y["consumption_gw"] /= 1000
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(9, 3.4))
    lab = [str(i) if i < 2026 else "2026*" for i in y.index]
    a1.bar(lab, y.wind_gw, color=GREEN); a1.set_title("Mean wind power output (GW)", loc="left", color=INK)
    a2.bar(lab, y.negative_pct, color=ORANGE); a2.set_title("Hours with a negative price (%)", loc="left", color=INK)
    for a in (a1, a2):
        a.tick_params(axis="x", rotation=60)
    fig.text(0.01, 0.01, "* January–November", color=MUTED, fontsize=8)
    fig.tight_layout(); fig.savefig(out); plt.close(fig)
    return y.round(2).to_dict(orient="index")


def forecast_week(preds, out):
    p = preds[("actual", "2026 Jan-Nov")]
    local = p.index.tz_convert("Europe/Helsinki")
    day = pd.Series(p["actual"].values, index=local).resample("D").mean()
    peak = day.idxmax().normalize()
    start = peak - pd.Timedelta(days=3)
    w = p[(local >= start) & (local < start + pd.Timedelta(days=7))]
    wl = w.index.tz_convert("Europe/Helsinki")
    fig, ax = plt.subplots(figsize=(9, 4.3))
    ax.plot(wl, w["actual"] / 1000, color=INK, lw=2, label="actual")
    ax.plot(wl, w["same hour last week"] / 1000, color=MUTED, lw=1.2, ls="--", label="same hour last week")
    ax.plot(wl, w["gradient boosting"] / 1000, color=BLUE, lw=1.5, label="gradient boosting (observed temperature)")
    ax.set_ylabel("Consumption (GW)")
    ax.set_title(f"Day-ahead forecasts in the week around the highest-consumption day of 2026 ({peak:%d.%m.%Y})", loc="left", color=INK, fontsize=10)
    ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.22), fontsize=8.5)
    fig.autofmt_xdate(); fig.tight_layout(); fig.savefig(out); plt.close(fig)
    return {"peak_day": f"{peak:%Y-%m-%d}"}


def bias_profile(preds):
    out = {}
    for period in forecast.TESTS:
        p = preds[("actual", period)]
        err = p["gradient boosting"] - p["actual"]
        loc = p.index.tz_convert("Europe/Helsinki")
        out[period] = {"by_month": err.groupby(loc.month).mean().round(0).to_dict(),
                       "night_00_06": round(float(err[(loc.hour < 6)].mean()), 0),
                       "day_08_20": round(float(err[(loc.hour >= 8) & (loc.hour < 20)].mean()), 0)}
    return out


def main():
    IMG.mkdir(parents=True, exist_ok=True); RES.mkdir(exist_ok=True)
    df = data.hourly()
    scores, preds = forecast.evaluate(df, monthly=True)
    results = {
        "coverage": {"first_hour_utc": str(df.index[0]), "last_hour_utc": str(df.index[-1]),
                     "missing_hours": df.isna().sum().astype(int).to_dict(),
                     "fingrid_quality": data.fingrid_quality()},
        "environment": {"python": platform.python_version(),
                        **{p: version(p) for p in ("pandas", "numpy", "scikit-learn", "matplotlib", "holidays")}},
        "heating_curve": heating_curve(df, IMG / "heating-curve.png"),
        "price_by_temperature_and_wind": price_grid(df, IMG / "price-temperature-wind.png"),
        "yearly": yearly(df, IMG / "yearly-wind-negative-prices.png"),
        "forecast_scores": scores.round(2).to_dict(orient="records"),
        "forecast_week": forecast_week(preds, IMG / "forecast-peak-week.png"),
        "forecast_bias_gbm_actual_temp": bias_profile(preds),
    }
    (RES / "results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    scores.round(2).to_csv(RES / "forecast_scores.csv", index=False)
    print(scores.round(2).to_string())


if __name__ == "__main__":
    main()
