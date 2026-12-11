"""
A1 follow-up: the solar gap is a pure scale (measured/model flat across CF
bins, an inverter cap never binds) but it is strongly seasonal. Fit a smooth
seasonal scale  s(doy) = a + b*cos(2*pi*(doy-172)/365.25)  (2 parameters, one
physical shape: low-sun-angle losses and the larger self-consumption share in
winter), with and without a per-generator cap. 2025 without September.
Also: same against Energy-Charts total solar (incl. self-consumption) to see
how much of the seasonality is self-consumption.
Appends to analysis/fits/cache/fit_report.txt and rewrites solar_mapping.csv.
"""
import os
os.environ.setdefault("OMP_NUM_THREADS", "1")
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

EC = Path("analysis/data/external/energy_charts")
CACHE = Path("analysis/fits/cache")
INP = Path("data/backcast/inputs")
out = []


def log(s):
    print(s, flush=True)
    out.append(s)


mdl = pd.read_csv(CACHE / "model_res_de.csv", index_col=0, parse_dates=True)
idx = mdl.index
rd = pd.read_csv(CACHE / "redispatch_res_hourly.csv", index_col=0, parse_dates=True).reindex(idx).fillna(0)
price = pd.read_csv(EC / "price_DE-LU.csv", index_col=0, parse_dates=True).iloc[:, 0].reindex(idx)
pub = pd.read_csv(EC / "public_power_de.csv", index_col=0, parse_dates=True, usecols=["time_utc", "Solar"]).Solar.reindex(idx)
tot = pd.read_csv(EC / "total_power_de.csv", index_col=0, parse_dates=True, usecols=["time_utc", "Solar"]).Solar.reindex(idx)
inst = pd.read_csv(EC / "installed_power_de_monthly.csv", index_col="month")
inst.index = pd.to_datetime(inst.index + "-01") + pd.offsets.MonthBegin(1)
inst = inst.loc["2024-11":"2026-02"]
cap = inst.reindex(inst.index.union(idx)).interpolate(method="time").reindex(idx)["Solar DC"] * 1e3  # MW
z = np.load(CACHE / "solar_gens_de.npz")
P, w = z["p"], (z["p_nom"] / z["p_nom"].sum()).astype("float32")
cfm = pd.Series(P @ w, index=idx)
month = pd.Series(idx.month, index=idx)
valid = (month != 9) & pub.notna() & price.notna() & tot.notna()
sel = valid & (price > 0) & (rd.rd_total < 200) & (cfm > 0.005) & (pub > 0.002 * cap)
seas = np.cos(2 * np.pi * (idx.dayofyear.to_numpy() - 172) / 365.25)
log(f"\n== SOLAR, seasonal scale (fit_solar_season.py) ==\nfit hours: {sel.sum()}")

for tname, target in [("public", pub), ("total incl. self-consumption", tot)]:
    r = (target[sel] / cap[sel]).groupby(month[sel]).mean() / cfm[sel].groupby(month[sel]).mean()
    log(f"  measured {tname} / model, by month: " + " ".join(f"{k}:{v:.3f}" for k, v in r.items()))


def scale(a, b, rows):
    return a + b * seas[rows]


def pred(params, rows, use_cap):
    a, b = params[:2]
    s = scale(a, b, rows).astype("float32")[:, None]
    p = P[rows] * s
    if use_cap:
        p = np.minimum(p, np.float32(params[2]))
    return p @ w


def fit(rows, y, use_cap):
    f = lambda v: float(((pred(v, rows, use_cap) - y) ** 2).sum())
    x0s = [[0.6, 0.1, 0.6], [0.6, 0.1, 0.9]] if use_cap else [[0.6, 0.1]]
    return min((minimize(f, x0, method="Nelder-Mead", options=dict(xatol=1e-4, fatol=1e-7, maxiter=600))
                for x0 in x0s), key=lambda r: r.fun).x


rows = np.flatnonzero(sel.to_numpy())
y = (pub / cap).to_numpy()[rows]
cgw = cap.to_numpy()[rows] / 1e3


def stats(p, yy, cg):
    e = p - yy
    return f"MAE {np.mean(np.abs(e) * cg):.2f} GW bias {np.mean(e * cg):+.2f} GW r={np.corrcoef(p, yy)[0, 1]:.3f}"


res = {}
for name, use_cap in [("seasonal scale", False), ("seasonal scale + cap", True)]:
    v = fit(rows, y, use_cap)
    res[name] = v
    log(f"  {name:22s} params {np.round(v, 4)}  fit set: {stats(pred(v, rows, use_cap), y, cgw)}")
a, b = res["seasonal scale"]
log(f"  scale: winter solstice {a - b:.3f}, equinox {a:.3f}, summer solstice {a + b:.3f}; "
    f"mid-Sep (doy 260) {a + b * np.cos(2 * np.pi * (260 - 172) / 365.25):.3f}")
vt = fit(rows, (tot / cap).to_numpy()[rows], False)
log(f"  same fit against TOTAL solar: a={vt[0]:.3f} b={vt[1]:.3f} -> winter {vt[0]-vt[1]:.3f} summer {vt[0]+vt[1]:.3f}")

log("  leave-one-month-out (seasonal scale, no cap):")
mon = month.to_numpy()[rows]
acc = {"const": 0.0, "seasonal": 0.0, "raw": 0.0}
n_ = 0
for m_ in [1, 2, 3, 4, 5, 6, 7, 8, 10, 11, 12]:
    tr, te = rows[mon != m_], rows[mon == m_]
    ytr, yte = (pub / cap).to_numpy()[tr], (pub / cap).to_numpy()[te]
    cte = cap.to_numpy()[te] / 1e3
    vs = fit(tr, ytr, False)
    a_c = float((P[tr] @ w) @ ytr / ((P[tr] @ w) @ (P[tr] @ w)))  # constant scale, LS
    p_s, p_c, p_r = pred(vs, te, False), a_c * (P[te] @ w), P[te] @ w
    mae = lambda p: np.mean(np.abs(p - yte) * cte)
    acc["const"] += mae(p_c) * len(te); acc["seasonal"] += mae(p_s) * len(te); acc["raw"] += mae(p_r) * len(te); n_ += len(te)
    log(f"    m={m_:2d} n={len(te):4d} a={vs[0]:.3f} b={vs[1]:.3f} | const-scale {stats(p_c, yte, cte)} | seasonal {stats(p_s, yte, cte)}")
log(f"    pooled LOO MAE: raw {acc['raw']/n_:.2f} GW, constant scale {acc['const']/n_:.2f} GW, seasonal scale {acc['seasonal']/n_:.2f} GW")

vrows = np.flatnonzero(valid.to_numpy())
mapped = pred([a, b], vrows, False) * cap.to_numpy()[vrows] / 1e3
log(f"  energy check, all valid hours (Jan-Aug, Oct-Dec): mapped availability {mapped.mean():.2f} GW vs measured public "
    f"{pub[valid].mean()/1e3:.2f} GW (after DSO, TSO and market curtailment) -> room for curtailment {mapped.mean() - pub[valid].mean()/1e3:+.2f} GW; "
    f"TSO RES curtailment total {rd.rd_total[valid].mean()/1e3:.2f} GW (all techs)")
for m_ in [1, 6]:
    mk = valid.to_numpy()[vrows] & (mon_all := month.to_numpy()[vrows]) == m_
    log(f"    month {m_}: mapped {mapped[mon_all == m_].mean():.2f} GW, measured public {pub[valid & (month == m_)].mean()/1e3:.2f} GW")

old = pd.read_csv(INP / "solar_mapping.csv")
new = pd.DataFrame([
    ("form", "p_max_pu_new = (a + b*cos(2*pi*(dayofyear-172)/365.25)) * p_max_pu, all German solar generators (p_nom = module/DC); public net feed-in definition (model load = ENTSO-E/Energy-Charts public load, without self-consumption)", "recommended"),
    ("a", round(float(a), 4), "seasonal scale, annual mean"),
    ("b", round(float(b), 4), "seasonal amplitude (+ in June)"),
    ("scale_mid_sep", round(float(a + b * np.cos(2 * np.pi * (260 - 172) / 365.25)), 4), "for reference: value on 17 Sep"),
], columns=["parameter", "value", "note"])
old = old[old.parameter != "form"].assign(note=lambda d: "alternative (constant): " + d.note.astype(str))
pd.concat([new, old]).to_csv(INP / "solar_mapping.csv", index=False)
with open(CACHE / "fit_report.txt", "a") as f:
    f.write("\n".join(out) + "\n")
