"""Lever C6: water value of reservoir hydro as a price-responsive supply curve.

Observed reservoir output R(t) of a country (Energy-Charts public net generation 2025,
column "Hydro water reservoir") is described as a monthly floor plus K steps that switch
on when the zone price exceeds a multiple q_k of the daily CCGT short-run cost G(d):

    R(t) = base_m + sum_k cap_k,s * 1[price(t) >= q_k * G(d)]
    G(d) = (TTF_d + 0.202 * EUA_d) / 0.55 + 5.744     [EUR/MWh_el]

TTF, EUA: fuel_prices_by_delivery_day.csv (known before the auction). base_m = 10 %
quantile of R in month m + fitted intercept c0; cap_k,s >= 0 by non-negative least
squares, separately for winter (Oct-Mar) and summer (Apr-Aug). All of September is
excluded; September rows are the mean of August and October. Leave-one-month-out
(LOMO) validation of the hourly fit.

Output: data/backcast/inputs/hydro_water_value.csv (one row per country and month).
Usage: pixi run python -I analysis/fits/fit_hydro_water_value.py
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import nnls

ROOT = Path(__file__).resolve().parents[2]
EC = ROOT / "analysis/data/external/energy_charts"
FUEL = ROOT / "analysis/data/external/fuel/fuel_prices_by_delivery_day.csv"
OUT = ROOT / "data/backcast/inputs/hydro_water_value.csv"

Q = [0.9, 1.1, 1.25, 1.45, 1.75]  # water value steps, multiples of G(d)
ZONES = {"AT": "AT", "CH": "CH", "FR": "FR", "CZ": "CZ", "PL": "PL", "DE": "DE-LU"}
WINTER = [1, 2, 3, 10, 11, 12]


def gas_cost(index_utc: pd.DatetimeIndex) -> np.ndarray:
    fp = pd.read_csv(FUEL, index_col="delivery_day", parse_dates=True)
    loc = index_utc.tz_localize("UTC").tz_convert("Europe/Berlin").normalize().tz_localize(None)
    f = fp.reindex(loc, method="ffill")
    return ((f.ttf_eur_mwh + 0.202 * f.eua_eur_t) / 0.55 + 5.744).values


def load(cc: str, zone: str) -> pd.DataFrame:
    g = pd.read_csv(EC / f"public_power_{cc.lower()}.csv", index_col=0, parse_dates=True)
    p = pd.read_csv(EC / f"price_{zone}.csv", index_col=0, parse_dates=True).price_eur_mwh
    d = pd.DataFrame({"res": g["Hydro water reservoir"].resample("h").mean(),
                      "price": p.resample("h").mean()}).dropna()
    d = d[d.index.month != 9]  # September excluded from every fit
    d["r"] = d.price / gas_cost(d.index)
    d["month"] = d.index.month
    return d


def fit(d: pd.DataFrame):
    q10 = d.groupby("month").res.quantile(0.10)
    e = d.res - d.month.map(q10)
    caps, c0 = {}, {}
    for s, months in (("winter", WINTER), ("summer", [4, 5, 6, 7, 8])):
        m = d.month.isin(months)
        X = np.column_stack([np.ones(m.sum())] + [(d.r[m] >= q).astype(float) for q in Q])
        coef, _ = nnls(X, e[m].values)
        c0[s], caps[s] = coef[0], coef[1:]
    return q10, c0, caps


def predict(d, q10, c0, caps):
    out = np.zeros(len(d))
    for i, (mo, r) in enumerate(zip(d.month.values, d.r.values)):
        s = "winter" if mo in WINTER else "summer"
        out[i] = q10.get(mo, q10.mean()) + c0[s] + sum(c for c, q in zip(caps[s], Q) if r >= q)
    return out


rows, val = [], []
for cc, zone in ZONES.items():
    d = load(cc, zone)
    q10, c0, caps = fit(d)
    # LOMO: refit without month m, predict month m
    pred = pd.Series(np.nan, index=d.index)
    for mo in sorted(d.month.unique()):
        tr, te = d[d.month != mo], d[d.month == mo]
        q, c, k = fit(tr)
        q = q.copy()
        nb = [m for m in ((mo - 2) % 12 + 1, mo % 12 + 1) if m in q.index]
        q[mo] = q[nb].mean()  # floor of month m interpolated from its neighbours
        pred[te.index] = predict(te, q, c, k)
    flat = d.groupby("month").res.transform("mean")
    val.append({"country": cc, "lomo_mae_mw": (pred - d.res).abs().mean(),
                "flat_mae_mw": (flat - d.res).abs().mean(),
                "lomo_corr": pred.corr(d.res), "obs_mean_mw": d.res.mean()})
    for mo in range(1, 13):
        if mo == 9:
            continue
        s = "winter" if mo in WINTER else "summer"
        row = {"country": cc, "month": mo, "base_mw": q10[mo] + c0[s],
               "obs_mean_mw": d.res[d.month == mo].mean()}
        row.update({f"cap{k + 1}_mw": caps[s][k] for k in range(len(Q))})
        rows.append(row)

df = pd.DataFrame(rows)
# September = mean of August and October (rule: no fit on September)
sep = df[df.month.isin([8, 10])].groupby("country").mean(numeric_only=True).reset_index()
sep["month"] = 9
df = pd.concat([df, sep]).sort_values(["country", "month"])
df.insert(2, "q", " ".join(map(str, Q)))
df.round(1).to_csv(OUT, index=False)
pd.set_option("display.width", 200)
print(df.round(0).to_string(index=False))
print(pd.DataFrame(val).round(2).to_string(index=False))
