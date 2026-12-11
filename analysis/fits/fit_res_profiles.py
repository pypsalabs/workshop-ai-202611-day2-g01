"""
Fit German wind (A3/A2 shape) and solar (A1) fleet capacity factors of the
2025 model to measured public net generation (Energy-Charts), 2025 without
September (test week 15-21 Sep is inside it; whole month left out).

Inputs (caches built by extract_model_res.py, extract_solar_gens.py,
redispatch_hourly.py; Energy-Charts files from analysis/fetch):
  model fleet availability per group, per-generator solar p_max_pu,
  public_power_de, total_power_de, price_DE-LU, installed_power_de_monthly,
  hourly TSO renewable curtailment (netztransparenz).

Hour selection for fitting: month != 9, DE-LU price > 0, TSO renewable
curtailment (redispatch, "Erneuerbar", "reduzieren") < RD_MAX MW.

Outputs:
  data/backcast/inputs/wind_cf_mapping.csv   (carrier, model_cf, mapped_cf)
  data/backcast/inputs/solar_mapping.csv     (parameter, value, note)
  analysis/fits/cache/fit_report.txt         (all numbers for the README)
  analysis/fits/figures/*.png
Run: pixi run python -I analysis/fits/fit_res_profiles.py
"""

import os
import sys
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")  # other processes are solving; stay on one core
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np
from scipy.optimize import minimize, minimize_scalar
import pandas as pd

ROOT = Path.cwd()
EC = ROOT / "analysis/data/external/energy_charts"
CACHE = ROOT / "analysis/fits/cache"
INP = ROOT / "data/backcast/inputs"
FIG = ROOT / "analysis/fits/figures"
RD_MAX = 200.0  # MW, TSO renewable curtailment threshold for "uncurtailed" hours
BANNED_MONTH = 9

lines = []


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    lines.append(s)


# ---------------------------------------------------------------- data
mdl = pd.read_csv(CACHE / "model_res_de.csv", index_col=0, parse_dates=True)
rd = pd.read_csv(CACHE / "redispatch_res_hourly.csv", index_col=0, parse_dates=True)
price = pd.read_csv(EC / "price_DE-LU.csv", index_col=0, parse_dates=True).iloc[:, 0]
pub = pd.read_csv(EC / "public_power_de.csv", index_col=0, parse_dates=True)
tot = (pd.read_csv(EC / "total_power_de.csv", index_col=0, parse_dates=True)
       if (EC / "total_power_de.csv").exists() else pd.DataFrame(index=pd.DatetimeIndex([])))
inst = pd.read_csv(EC / "installed_power_de_monthly.csv", index_col="month")

# September (contains the test week) is dropped by the masks below (not_sep)


def col(df, *keys):
    for k in keys:
        for c in df.columns:
            if c.lower() == k.lower():
                return df[c]
    raise KeyError(f"{keys} not in {list(df.columns)}")


idx = mdl.index
# installed capacity (GW) at each hour: monthly value = stock at end of month,
# placed at the first instant of the next month, linear in between
t = pd.to_datetime(inst.index + "-01") + pd.offsets.MonthBegin(1)
inst.index = t
inst = inst.loc["2024-11":"2026-02"]
cap = inst.reindex(inst.index.union(idx)).interpolate(method="time").reindex(idx)
CAP = {"onwind": cap["Wind onshore"], "offwind": cap["Wind offshore"], "solar": cap["Solar DC"],
       "solar_ac": cap["Solar AC"]}

meas = pd.DataFrame({
    "onwind": col(pub, "Wind onshore"),
    "offwind": col(pub, "Wind offshore"),
    "solar": col(pub, "Solar"),
}).reindex(idx)
cf_obs = pd.DataFrame({g: meas[g] / (CAP[g] * 1e3) for g in meas})
cf_mod = pd.DataFrame({g: mdl[f"avail_{g}"] / mdl[f"pnom_{g}"] for g in ["onwind", "offwind", "solar"]})
price = price.reindex(idx)
rd = rd.reindex(idx).fillna(0.0)
month = pd.Series(idx.month, index=idx)

not_sep = month != BANNED_MONTH
valid = not_sep & cf_obs.notna().all(axis=1) & price.notna()
sel = valid & (price > 0) & (rd.rd_total < RD_MAX)
log(f"hours: total {len(idx)}, valid (no Sep, data present) {valid.sum()}, "
    f"fit set (price>0, TSO RES curtailment < {RD_MAX:.0f} MW) {sel.sum()}")
log(f"  dropped by price<=0: {(valid & (price <= 0)).sum()}, by curtailment: "
    f"{(valid & (price > 0) & (rd.rd_total >= RD_MAX)).sum()}")

# ---------------------------------------------------------------- timing
log("\n== timing (UTC alignment): correlation model vs measured CF, model shifted by lag h ==")
for g in ["onwind", "offwind", "solar"]:
    cs = {lag: cf_mod[g].shift(lag)[valid].corr(cf_obs[g][valid]) for lag in range(-3, 4)}
    best = max(cs, key=cs.get)
    log(f"  {g:8s} " + " ".join(f"{k:+d}:{v:.4f}" for k, v in cs.items()) + f"  -> best lag {best:+d} h")
# solar: centroid of the diurnal profile (hour of day, UTC), June without filter
for m_ in [3, 6, 12]:
    mm = valid & (month == m_)
    h = idx.hour
    def centroid(s):
        s = s[mm]
        return float((s * h[mm]).sum() / s.sum())
    log(f"  solar diurnal centroid UTC, month {m_}: model {centroid(cf_mod['solar']):.2f} h, "
        f"measured {centroid(cf_obs['solar']):.2f} h")


# ---------------------------------------------------------------- helpers
def metrics(pred, obs, capgw):
    e = pred - obs
    return dict(n=len(obs), bias=e.mean(), mae=np.abs(e).mean(), rmse=np.sqrt((e**2).mean()),
                r=np.corrcoef(pred, obs)[0, 1], ratio=pred.mean() / obs.mean(),
                mae_gw=(np.abs(e) * capgw).mean(), bias_gw=(e * capgw).mean())


def fmt(d):
    return (f"n={d['n']:5d} bias={d['bias']:+.4f} ({d['bias_gw']:+.2f} GW) MAE={d['mae']:.4f} "
            f"({d['mae_gw']:.2f} GW) RMSE={d['rmse']:.4f} r={d['r']:.3f} mean ratio={d['ratio']:.3f}")


PROBS = np.r_[0.0, 0.002, 0.005, 0.01, np.arange(0.02, 0.981, 0.02), 0.99, 0.995, 0.998, 1.0]


def fit_qmap(x, y):
    """
    Quantile mapping on the selected hours -> monotone breakpoints, model CF 0..1.

    Ties in the model CF (offshore saturates at the wake factor 0.8855: ~5 %
    of all hours lie within 0.003 of the maximum) are mapped to the MEAN of
    the measured quantiles over the probability band they occupy, which keeps
    the energy and avoids a steep ramp inside the saturated band.
    """
    p = np.linspace(0, 1, 2001)
    qx, qy = np.quantile(x, p), np.quantile(y, p)
    xmax = qx[-1]
    qx = np.where(qx >= xmax - 0.003, xmax, qx)
    g = pd.Series(qy).groupby(np.round(qx, 4)).mean()
    xg, yg = g.index.to_numpy(), np.maximum.accumulate(g.to_numpy())
    bx = np.unique(np.r_[np.round(np.minimum(np.quantile(x, PROBS), xmax - 0.003), 4), xg[-1]])
    by = np.interp(bx, xg, yg)
    # beyond the largest model CF seen: continue with the slope of the top 5 %
    i = np.searchsorted(bx, np.quantile(x, 0.95))
    i = min(i, len(bx) - 2)
    slope = min(max((by[-1] - by[i]) / max(bx[-1] - bx[i], 1e-6), 0.0), 1.0)
    y_end = min(1.0, by[-1] + slope * (1.0 - bx[-1]))
    if bx[0] > 0:
        bx, by = np.r_[0.0, bx], np.r_[0.0, by]
    return np.r_[bx, 1.0], np.maximum.accumulate(np.r_[by, y_end])


def fit_binmean(x, y, width=0.025):
    """Conditional mean E[obs | model] in bins (for comparison only)."""
    b = np.floor(x / width)
    s = pd.Series(y).groupby(b).agg(["mean", "size"])
    s = s[s["size"] >= 20]
    bx = (s.index.to_numpy() + 0.5) * width
    by = np.maximum.accumulate(s["mean"].to_numpy())
    return np.r_[0.0, bx, 1.0], np.r_[0.0, by, by[-1]]


# ---------------------------------------------------------------- wind
log("\n== WIND ==")
# TSO renewable curtailment attributed per technology (rough): offshore = plant
# names with OWP/Offshore; everything else (onshore wind, but also PV and
# biomass clusters and mixed substations like "UW Büttel") -> onshore, so the
# onshore add-on is an upper bound.
RD_ADD = {"offwind": rd.rd_offshore, "onwind": rd.rd_total - rd.rd_offshore}
VARIANTS = {
    # as specified: hours without TSO curtailment and with positive price
    "filtered": lambda g: (sel, cf_obs[g]),
    # measured + TSO curtailment of the technology, all hours with positive price
    "plus_tso": lambda g: (valid & (price > 0), (meas[g] + RD_ADD[g]) / (CAP[g] * 1e3)),
}
rows, vrows = [], []
curves = {}
for g in ["onwind", "offwind"]:
    x, y = cf_mod[g][sel].to_numpy(), cf_obs[g][sel].to_numpy()
    capgw = CAP[g][sel].to_numpy()
    log(f"\n-- {g}: mean CF model {x.mean():.3f} measured {y.mean():.3f} (fit set); "
        f"all valid hours: model {cf_mod[g][valid].mean():.3f} measured {cf_obs[g][valid].mean():.3f}, "
        f"measured+TSO curtailment {((meas[g] + RD_ADD[g]) / (CAP[g] * 1e3))[valid].mean():.3f}")
    pts = [0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]
    for vname, fn in VARIANTS.items():
        mk, target = fn(g)
        vx_, vy_ = cf_mod[g][mk].to_numpy(), target[mk].to_numpy()
        bx, by = fit_qmap(vx_, vy_)
        curves[(g, vname)] = (bx, by)
        for xi, yi in zip(bx, by):
            vrows.append((g, vname, round(float(xi), 4), round(float(yi), 4)))
        log(f"  [{vname}] n={mk.sum()} curve: " + " ".join(f"{p:.2f}->{np.interp(p, bx, by):.3f}" for p in pts))
        log(f"    on fit set (measured, no TSO curtailment): " + fmt(metrics(np.interp(x, bx, by), y, capgw)))
        xa = cf_mod[g][valid].to_numpy()
        mapped = np.interp(xa, bx, by) * CAP[g][valid].to_numpy()
        m_gw = cf_obs[g][valid].to_numpy() * CAP[g][valid].to_numpy()
        mt_gw = m_gw + RD_ADD[g][valid].to_numpy() / 1e3
        log(f"    energy check, all valid hours: mapped availability {mapped.mean():.2f} GW, measured {m_gw.mean():.2f} GW, "
            f"measured+TSO curt. {mt_gw.mean():.2f} GW -> room left for DSO+market curtailment "
            f"{mapped.mean() - mt_gw.mean():+.2f} GW ({(mapped.mean() - mt_gw.mean()) / mapped.mean() * 100:+.1f} %)")
    log("  raw model on fit set:  " + fmt(metrics(x, y, capgw)))
    cx, cy = fit_binmean(x, y)
    log("  cond. mean on fit set: " + fmt(metrics(np.interp(x, cx, cy), y, capgw)))
    log("  cond. mean curve:      " + " ".join(f"{p:.2f}->{np.interp(p, cx, cy):.3f}" for p in pts))
    bx, by = curves[(g, "filtered")]
    q = [0.5, 0.9, 0.99]
    log("  quantiles fit set obs / raw / mapped (p50,p90,p99): "
        f"{np.quantile(y, q).round(3)} / {np.quantile(x, q).round(3)} / {np.quantile(np.interp(x, bx, by), q).round(3)}")
    log("  sensitivity of the 'filtered' curve to the hour selection (mapped CF at model 0.2/0.4/0.6/0.8):")
    for name, mk in {
        "rd<50,p>0": valid & (price > 0) & (rd.rd_total < 50),
        "rd<200,p>0 (used)": sel,
        "rd<1000,p>0": valid & (price > 0) & (rd.rd_total < 1000),
        "no rd filter,p>0": valid & (price > 0),
        "no filter": valid,
    }.items():
        vx, vy = fit_qmap(cf_mod[g][mk].to_numpy(), cf_obs[g][mk].to_numpy())
        log(f"    {name:20s} n={mk.sum():5d} " + " ".join(f"{np.interp(p, vx, vy):.3f}" for p in [0.2, 0.4, 0.6, 0.8]))

    log("  leave-one-month-out (fit on the other months, evaluate on month m; fit-set hours, measured):")
    for vname, fn in VARIANTS.items():
        mk_all, target = fn(g)
        tot_raw, tot_map, n_ = 0.0, 0.0, 0
        for m_ in [1, 2, 3, 4, 5, 6, 7, 8, 10, 11, 12]:
            tr, te = mk_all & (month != m_), sel & (month == m_)
            lx, ly = fit_qmap(cf_mod[g][tr].to_numpy(), target[tr].to_numpy())
            xt, yt, ct = cf_mod[g][te].to_numpy(), cf_obs[g][te].to_numpy(), CAP[g][te].to_numpy()
            r0, r1 = metrics(xt, yt, ct), metrics(np.interp(xt, lx, ly), yt, ct)
            tot_raw += r0["mae_gw"] * len(yt); tot_map += r1["mae_gw"] * len(yt); n_ += len(yt)
            if vname == "filtered":
                log(f"    m={m_:2d} n={te.sum():4d}  raw MAE {r0['mae_gw']:.2f} GW bias {r0['bias_gw']:+.2f} GW | "
                    f"LOO-mapped MAE {r1['mae_gw']:.2f} GW bias {r1['bias_gw']:+.2f} GW")
        log(f"    [{vname}] pooled LOO MAE: raw {tot_raw / n_:.2f} GW -> mapped {tot_map / n_:.2f} GW")

REC = {"onwind": "plus_tso", "offwind": "plus_tso"}  # see README_res_fits.md
for g, v in REC.items():
    bx, by = curves[(g, v)]
    rows += [(g, round(float(a), 4), round(float(b), 4)) for a, b in zip(bx, by)]
INP.mkdir(parents=True, exist_ok=True)
pd.DataFrame(rows, columns=["carrier", "model_cf", "mapped_cf"]).to_csv(INP / "wind_cf_mapping.csv", index=False)
pd.DataFrame(vrows, columns=["carrier", "variant", "model_cf", "mapped_cf"]).to_csv(
    INP / "wind_cf_mapping_variants.csv", index=False)
log(f"recommended curves written: {REC}")

# ---------------------------------------------------------------- solar
log("\n== SOLAR ==")
z = np.load(CACHE / "solar_gens_de.npz")
P = z["p"]  # hours x generators, float32
w = (z["p_nom"] / z["p_nom"].sum()).astype("float32")
assert np.allclose(P @ w, cf_mod["solar"].to_numpy(), atol=1e-4)
day = sel & (cf_mod["solar"] > 0.005) & (cf_obs["solar"] > 0.002)
ds_ = day.to_numpy()
Pd, yd, cd = P[ds_], cf_obs["solar"][day].to_numpy(), CAP["solar"][day].to_numpy()
mon_d = month[day].to_numpy()
log(f"solar fit hours (fit set and daylight): {day.sum()}")
log(f"  mean CF (DC) on fit hours: model {cf_mod['solar'][day].mean():.3f}, measured public {yd.mean():.3f}")
c_phys = float((CAP["solar_ac"] / CAP["solar"])[valid].mean())
log(f"  MaStR fleet DC/AC (Energy-Charts Solar DC / Solar AC): {(CAP['solar'] / CAP['solar_ac'])[valid].mean():.3f}"
    f" -> AC limit in DC units {c_phys:.3f}")


def pred(a, c, rows=slice(None)):
    return np.minimum(np.float32(a) * Pd[rows], np.float32(c)) @ w


def sse(a, c, rows=slice(None)):
    return float(((pred(a, c, rows) - yd[rows]) ** 2).sum())


def fit_ac(rows=slice(None)):
    best = None
    for a0 in (0.8, 1.0, 1.2):
        for c0 in (0.5, 0.7, 0.9):
            r = minimize(lambda v: sse(v[0], v[1], rows), [a0, c0], method="Nelder-Mead",
                         options=dict(xatol=1e-4, fatol=1e-6, maxiter=400))
            if best is None or r.fun < best.fun:
                best = r
    return best.x


s_only = minimize_scalar(lambda a: sse(a, 10.0), bounds=(0.3, 1.5), method="bounded").x
a_phys = minimize_scalar(lambda a: sse(a, c_phys), bounds=(0.3, 1.5), method="bounded").x
a_fit, c_fit = fit_ac()
for name, (a, c) in {"raw": (1.0, 10.0), "scale only": (s_only, 10.0),
                     f"scale + MaStR AC cap {c_phys:.3f}": (a_phys, c_phys),
                     "scale + fitted cap": (a_fit, c_fit)}.items():
    log(f"  {name:28s} a={a:.4f} cap={min(c, 1):.4f}  " + fmt(metrics(pred(a, c), yd, cd)))

b = pd.cut(cf_mod["solar"][day], [0, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8])
r = (cf_obs["solar"][day].groupby(b, observed=True).mean() / cf_mod["solar"][day].groupby(b, observed=True).mean())
log("  measured/model by model CF bin: " + " ".join(f"{str(k)}:{v:.3f}" for k, v in r.items()))
log(f"  max fleet CF: model {cf_mod['solar'][valid].max():.3f}, measured {cf_obs['solar'][valid].max():.3f}; "
    f"p99 on fit hours model {cf_mod['solar'][day].quantile(0.99):.3f} measured {cf_obs['solar'][day].quantile(0.99):.3f}")
mean_ratio_m = pd.Series(yd).groupby(mon_d).mean() / pd.Series(Pd @ w).groupby(mon_d).mean()
log("  measured/model mean by month (fit hours): " + " ".join(f"{k}:{v:.3f}" for k, v in mean_ratio_m.items()))

log("  leave-one-month-out (scale+cap refit on the other months):")
tr_raw = tr_map = n_ = 0.0
for m_ in [1, 2, 3, 4, 5, 6, 7, 8, 10, 11, 12]:
    tr, te = np.flatnonzero(mon_d != m_), np.flatnonzero(mon_d == m_)
    a_m, c_m = fit_ac(tr)
    r0 = metrics(Pd[te] @ w, yd[te], cd[te])
    r1 = metrics(pred(a_m, c_m, te), yd[te], cd[te])
    tr_raw += r0["mae_gw"] * len(te); tr_map += r1["mae_gw"] * len(te); n_ += len(te)
    log(f"    m={m_:2d} n={len(te):4d} a={a_m:.3f} cap={c_m:.3f}  raw MAE {r0['mae_gw']:.2f} GW bias {r0['bias_gw']:+.2f} | "
        f"LOO MAE {r1['mae_gw']:.2f} GW bias {r1['bias_gw']:+.2f} GW")
log(f"    pooled LOO MAE: raw {tr_raw / n_:.2f} GW -> mapped {tr_map / n_:.2f} GW")
# energy check on all valid hours: mapped availability vs measured public solar + TSO curtailment
Pv = P[valid.to_numpy()]
mapped = (np.minimum(np.float32(a_fit) * Pv, np.float32(c_fit)) @ w) * CAP["solar"][valid].to_numpy()
log(f"  energy check, all valid hours: mapped {mapped.mean():.2f} GW, raw {(Pv @ w * CAP['solar'][valid].to_numpy()).mean():.2f} GW,"
    f" measured public {meas['solar'][valid].mean() / 1e3:.2f} GW")

# ---------------------------------------------------------------- self-consumption check
log("\n== LOAD / SELF-CONSUMPTION ==")
v = valid
ld_mod = mdl.load_de
for c in pub.columns:
    if "load" in c.lower():
        s = pub[c].reindex(idx)
        log(f"  public_power '{c}': mean {s[v].mean()/1e3:.2f} GW, model DE load {ld_mod[v].mean()/1e3:.2f} GW, "
            f"ratio model/EC {ld_mod[v].mean()/s[v].mean():.3f}, r={ld_mod[v].corr(s[v]):.3f}")
for c in tot.columns:
    if "load" in c.lower():
        s = tot[c].reindex(idx)
        log(f"  total_power '{c}': mean {s[v].mean()/1e3:.2f} GW")
for c in ["Solar", "Wind onshore", "Wind offshore"]:
    try:
        a_, b_ = col(pub, c).reindex(idx)[v].mean(), col(tot, c).reindex(idx)[v].mean()
        log(f"  {c}: public {a_/1e3:.2f} GW, total {b_/1e3:.2f} GW, ratio {b_/a_:.3f}")
    except KeyError as e:
        log(f"  {c}: {e}")
ec_load = col(pub, "Load").reindex(idx)
diff = (ld_mod - ec_load)[v]
sol = meas["solar"][v]
beta = np.polyfit(sol.to_numpy() / 1e3, diff.to_numpy() / 1e3, 1)
log(f"  model load - EC load: mean {diff.mean()/1e3:+.2f} GW; slope vs measured public solar {beta[0]:+.3f} GW/GW "
    "(a load incl. PV self-consumption would show a positive slope)")
for hh in [3, 12, 19]:
    mk = v & (idx.hour == hh) & (month.isin([5, 6, 7]))
    log(f"    May-Jul {hh:02d} UTC: model {ld_mod[mk].mean()/1e3:.2f} GW, EC load {ec_load[mk].mean()/1e3:.2f} GW")
log(f"  public net generation sum mean {pub.reindex(idx)[v].clip(lower=0).sum(axis=1).mean()/1e3:.2f} GW")

# ---------------------------------------------------------------- outputs
pd.DataFrame([
    ("form", "p_max_pu_new = min(scale * p_max_pu, cap), per generator, German solar (p_nom = module/DC)", ""),
    ("scale", round(float(a_fit), 4), "fitted, scale+cap variant"),
    ("cap", round(float(c_fit), 4), "fitted per-generator cap (fraction of module capacity)"),
    ("scale_with_mastr_cap", round(float(a_phys), 4), "scale fitted with cap fixed to MaStR AC/DC"),
    ("cap_mastr_ac_dc", round(c_phys, 4), "Energy-Charts Solar AC / Solar DC, 2025 mean"),
    ("scale_only", round(float(s_only), 4), "scale fitted without cap"),
    ("fit_hours", int(day.sum()), f"2025 without Sep, price>0, TSO RES curtailment<{RD_MAX:.0f} MW, daylight"),
], columns=["parameter", "value", "note"]).to_csv(INP / "solar_mapping.csv", index=False)
(CACHE / "fit_report.txt").write_text("\n".join(lines) + "\n")

# ---------------------------------------------------------------- figures
try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    sys.path.insert(0, str(ROOT / "workshop/plotstyle"))
    import studystyle as st

    st.use()
    FIG.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 3, figsize=(9.6, 3.4))
    for ax, g, color in [(axes[0], "onwind", st.GROUPS["Onshore wind"]), (axes[1], "offwind", st.GROUPS["Offshore wind"])]:
        x, y = cf_mod[g][sel], cf_obs[g][sel]
        ax.scatter(x, y, s=1, color=st.NEUTRAL, alpha=0.3, rasterized=True)
        bx, by = curves[(g, "plus_tso")]
        ax.plot(bx, by, color=color, lw=2)
        ax.text(0.97, by[np.searchsorted(bx, 0.6)] - 0.12, "solid: measured + TSO curtailment\n(recommended)\ndashed: hours without curtailment",
                ha="right", fontsize=7, color="#222222") if g == "onwind" else None
        bx, by = curves[(g, "filtered")]
        ax.plot(bx, by, color=color, lw=1.2, ls="--")
        ax.plot([0, 1], [0, 1], color="#222222", lw=0.6, ls=":")
        ax.set_xlim(0, 1), ax.set_ylim(0, 1)
        ax.set_xlabel("model fleet capacity factor")
        ax.set_title(f"{'Onshore' if g == 'onwind' else 'Offshore'} wind, Germany 2025,\nmeasured fleet CF", loc="left")
    ax = axes[2]
    xs = cf_mod["solar"][day]
    ax.scatter(xs, yd, s=1, color=st.NEUTRAL, alpha=0.3, rasterized=True)
    order = np.argsort(xs.to_numpy())
    ax.plot(xs.to_numpy()[order], pd.Series(pred(a_fit, c_fit)[order]).rolling(200, center=True).mean(),
            color=st.GROUPS["Solar"], lw=2)
    ax.plot([0, 1], [0, 1], color="#222222", lw=0.6, ls=":")
    ax.set_xlim(0, 0.9), ax.set_ylim(0, 0.9)
    ax.set_xlabel("model fleet capacity factor (DC)")
    ax.set_title("Solar, Germany 2025,\nmeasured public CF (DC)", loc="left")
    ax.text(0.88, 0.05, "line: constant scale fit;\nrecommended: seasonal scale", ha="right", fontsize=7, color="#222222")
    fig.savefig(FIG / "res_fits.png", dpi=300)
    log(f"figure: {FIG / 'res_fits.png'}")
except Exception as e:  # figures are optional
    log(f"figure skipped: {e}")
