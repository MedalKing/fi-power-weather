"""From a day-ahead plan to realised revenue for a hypothetical wind portfolio.

The portfolio is a fixed share of Finland's wind output. Its day-ahead plan is the same
share of Fingrid's day-ahead wind forecast (published at 12:00 EET on D-1), sold in the
day-ahead auction; its actual output is the same share of measured wind. The difference
is settled at eSett's single imbalance price, the same for short and long.

Per hour (MWh = MW over one hour):
    day-ahead revenue   = plan x day-ahead price
    imbalance           = (actual - plan) x imbalance price
    realised revenue    = day-ahead revenue + imbalance

The "financial forecast" is the plan's value once the auction has cleared: plan x
day-ahead price. It is marked at the cleared price, so day-ahead price risk is not part
of the gap. The gap between realised revenue and that value is
(actual - plan) x imbalance price, split exactly into
    volume effect = (actual - plan) x day-ahead price
    price effect  = (actual - plan) x (imbalance price - day-ahead price)
The price effect is the imbalance-spread effect: what settling the miss at the imbalance
price instead of the day-ahead price did. Per MWh produced it is minus the imbalance cost.

The plan is an illustrative benchmark, not a nomination a producer could have sent:
Fingrid's forecast uses the first hour's day-ahead price, and in summer it may only be
published at gate closure.

Prices are per quarter-hour since the imbalance settlement (2023) and the day-ahead
market (October 2025) moved to 15 minutes; Fingrid's 15-minute wind series are
averaged to hours. Each hour's volume is applied to the mean of its quarter-hour prices,
which is exact if both the plan and the actual output are flat within the hour. Revenue
is in EUR. No curtailment decisions, no intraday trading, no fees.
"""
import numpy as np
import pandas as pd

SHARE = 0.02  # 2 % of Finnish wind, about 50 MW on average in 2025-2026
TZ = "Europe/Helsinki"


def settle(plan, actual, da, imb):
    """Hourly settlement of a day-ahead plan. All inputs aligned Series (MWh, EUR/MWh)."""
    out = pd.DataFrame({"plan_mwh": plan, "actual_mwh": actual, "da_eur_mwh": da, "imb_eur_mwh": imb})
    dev = out.actual_mwh - out.plan_mwh
    out["da_revenue_eur"] = out.plan_mwh * out.da_eur_mwh
    out["imbalance_eur"] = dev * out.imb_eur_mwh
    out["realised_eur"] = out.da_revenue_eur + out.imbalance_eur
    out["volume_effect_eur"] = dev * out.da_eur_mwh
    out["price_effect_eur"] = dev * (out.imb_eur_mwh - out.da_eur_mwh)
    out["actual_at_da_eur"] = out.actual_mwh * out.da_eur_mwh
    return out


def summary(s):
    """Totals and per-MWh figures for a block of settled hours (any period).

    capture price = actual output valued at the day-ahead price / actual output
    baseload      = mean day-ahead price over the same hours
    profile cost  = baseload - capture price (EUR per MWh produced)
    imbalance cost = (actual x day-ahead - realised) / actual: what selling the plan
                     instead of the actual output cost, per MWh produced"""
    actual = float(s.actual_mwh.sum())
    capture = float(s.actual_at_da_eur.sum()) / actual
    baseload = float(s.da_eur_mwh.mean())
    plan_value = float(s.da_revenue_eur.sum())
    realised = float(s.realised_eur.sum())
    return {
        "hours": int(len(s)),
        "actual_mwh": actual,
        "plan_mwh": float(s.plan_mwh.sum()),
        "baseload_eur_mwh": baseload,
        "capture_eur_mwh": capture,
        "capture_rate_pct": 100 * capture / baseload,
        "profile_cost_eur_mwh": baseload - capture,
        "plan_value_eur": plan_value,
        "realised_eur": realised,
        "realised_eur_mwh": realised / actual,
        "gap_eur": realised - plan_value,  # = the imbalance settlement
        "gap_pct_of_plan_value": 100 * (realised - plan_value) / plan_value,
        "volume_effect_eur": float(s.volume_effect_eur.sum()),
        "price_effect_eur": float(s.price_effect_eur.sum()),
        "imbalance_cost_eur_mwh": (float(s.actual_at_da_eur.sum()) - realised) / actual,
        "negative_price_hours": int((s.da_eur_mwh < 0).sum()),
    }


ADDITIVE = ("hours", "actual_mwh", "plan_mwh", "plan_value_eur", "realised_eur", "gap_eur",
            "volume_effect_eur", "price_effect_eur", "negative_price_hours")


def portfolio(df, imb, share=SHARE):
    """Hourly inputs for the portfolio on UTC hours: plan and actual in MWh, the day-ahead price
    and the hour's mean imbalance price. Hours missing any of them are dropped (counted by
    report); an hour needs all four imbalance quarter-hours."""
    q = imb["imbalance_eur_mwh"]
    g = q.groupby(q.index.floor("h")).agg(["mean", "count"])
    imb_h = g["mean"].where(g["count"] == 4)
    out = pd.DataFrame({"plan": share * df["wind_forecast_mw"], "actual": share * df["wind_mw"],
                        "da": df["price_eur_mwh"], "imb": imb_h.reindex(df.index)})
    return out


def _round(d, nd=2):
    return {k: (round(v, nd) if isinstance(v, float) else v) for k, v in d.items()}


def report(df, imb, periods, share=SHARE):
    """Per period ({name: (first day, last day)}, Finnish calendar): the annual summary, a row
    per Finnish calendar month, and the hours dropped for missing inputs. A period must lie
    within one calendar year, as the months are keyed by number."""
    p = portfolio(df, imb, share)
    local = p.index.tz_convert(TZ)
    day = local.normalize().tz_localize(None)
    out = {"share_of_national_wind": share}
    for name, (first, last) in periods.items():
        if pd.Timestamp(first).year != pd.Timestamp(last).year:
            raise ValueError(f"{name}: a period must lie within one calendar year")
        inp = p[(day >= first) & (day <= last)]
        ok = inp.notna().all(axis=1)
        s = settle(inp.plan[ok], inp.actual[ok], inp.da[ok], inp.imb[ok])
        months = s.index.tz_convert(TZ).month
        out[name] = {
            "hours_dropped_for_missing_inputs": int((~ok).sum()),
            "total": _round(summary(s)),
            "monthly": {int(m): _round(summary(g)) for m, g in s.groupby(months)},
            "diagnostics": _round(diagnostics(s)),
        }
    return out


def diagnostics(s):
    """Why the realised result differs from the plan.

    - how far actual output fell below the plan, as a share of the plan: overall, in
      negative-price hours (where output may have been curtailed) and in the rest;
    - the imbalance settlement (the gap) and realised revenue in negative-price hours, and the
      Finnish calendar day whose negative-price hours moved that gap most;
    - the price effect in hours the portfolio was short (actual below plan) and long;
    - the price effect split into the mean deviation times the mean imbalance-minus-day-ahead
      gap, and the rest, which comes from the deviation lining up with that gap (timing)."""
    dev, gap = s.actual_mwh - s.plan_mwh, s.imb_eur_mwh - s.da_eur_mwh
    neg = s.da_eur_mwh < 0

    def below(m):
        return 100 * float((s.plan_mwh - s.actual_mwh)[m].sum() / s.plan_mwh[m].sum()) if m.any() else float("nan")

    neg_gap = s.imbalance_eur[neg]
    by_day = neg_gap.groupby(neg_gap.index.tz_convert(TZ).date).sum()
    top_day = by_day.abs().idxmax() if len(by_day) else None
    from_means = len(s) * float(dev.mean()) * float(gap.mean())
    return {
        "actual_below_plan_pct": below(pd.Series(True, index=s.index)),
        "actual_below_plan_pct_negative_price_hours": below(neg),
        "actual_below_plan_pct_other_hours": below(~neg),
        "gap_eur_negative_price_hours": float(neg_gap.sum()),
        "negative_price_hours_largest_day": str(top_day),
        "gap_eur_negative_price_hours_largest_day": float(by_day[top_day]) if top_day else 0.0,
        "realised_eur_negative_price_hours": float(s.realised_eur[neg].sum()),
        "price_effect_eur_short_hours": float(s.price_effect_eur[dev < 0].sum()),
        "price_effect_eur_long_hours": float(s.price_effect_eur[dev > 0].sum()),
        "corr_deviation_imbalance_minus_dayahead": float(dev.corr(gap)),
        "price_effect_from_mean_deviation_x_mean_gap_eur": from_means,
        "price_effect_from_timing_eur": float(s.price_effect_eur.sum()) - from_means,
    }


def check_monthly_adds_up(period, tol=0.05):
    """Raise unless the additive monthly figures add up to the period's totals, allowing only for
    rounding to cents (tol per rounded figure, whatever the size of the totals)."""
    for k in ADDITIVE:
        total = period["total"][k]
        months = sum(m[k] for m in period["monthly"].values())
        if not np.isclose(months, total, rtol=0, atol=tol * (1 + len(period["monthly"]))):
            raise ValueError(f"{k}: months add up to {months}, total is {total}")


MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _n(x, d=0):
    return f"{x:,.{d}f}".replace("-", "−")


def monthly_table(period):
    """The Markdown table of one period of report() (or of results.json), one row per month
    and a total row, as docs/plan-to-pnl.md shows it."""
    lines = ["| Month | Output (GWh) | Plan (GWh) | Capture rate | Profile cost (€/MWh) | Plan value (k€) "
             "| Realised (k€) | Gap (k€) | Volume effect (k€) | Price effect (k€) | Imbalance cost (€/MWh) |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    rows = [(MONTHS[int(m) - 1], x) for m, x in period["monthly"].items()] + [("**Total**", period["total"])]
    for name, x in rows:
        cells = [_n(x["actual_mwh"] / 1e3, 1), _n(x["plan_mwh"] / 1e3, 1), f"{x['capture_rate_pct']:.1f} %",
                 _n(x["profile_cost_eur_mwh"], 2), _n(x["plan_value_eur"] / 1e3), _n(x["realised_eur"] / 1e3),
                 _n(x["gap_eur"] / 1e3), _n(x["volume_effect_eur"] / 1e3), _n(x["price_effect_eur"] / 1e3),
                 _n(x["imbalance_cost_eur_mwh"], 2)]
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    return "\n".join(lines)
