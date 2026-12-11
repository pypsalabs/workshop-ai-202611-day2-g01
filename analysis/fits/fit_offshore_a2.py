"""
Refit the offshore CF curve on the A2-relocated profiles
(workshop/calibration.py: lever_offshore_relocate), recommended variant only:
target = (measured offshore + TSO offshore curtailment) / installed capacity,
hours with DE-LU price > 0, September left out. Same quantile mapping as
fit_res_profiles.py (fit_qmap copied unchanged via exec of its source).

Light: builds a mini pypsa.Network with only German buses and the German
offshore generators (year of snapshots) from the netCDF via xarray, applies
the real lever function, and reads the relocated fleet CF.
Output: data/backcast/inputs/wind_cf_mapping_offshore_a2.csv (carrier, model_cf, mapped_cf)
"""
import importlib.util
import os
import re

os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np
import pandas as pd
import pypsa
import xarray as xr

# --- fit_qmap and PROBS exactly as in fit_res_profiles.py
src = open("analysis/fits/fit_res_profiles.py").read()
ns = {"np": np, "pd": pd}
exec(re.search(r"PROBS = np\.r_.*?\n\n\ndef fit_binmean", src, re.S).group(0).rsplit("def fit_binmean", 1)[0], ns)
fit_qmap = ns["fit_qmap"]

# --- mini network: German buses + German offshore generators
ds = xr.open_dataset("resources/de-backcast-2025/networks/backcast_2025.nc")
snap = pd.DatetimeIndex(ds["snapshots_snapshot"].values)
bc = pd.Series(ds["buses_country"].values, index=ds["buses_i"].values)
g = pd.DataFrame({k: ds[f"generators_{k}"].values for k in
                  ["bus", "carrier", "p_nom", "marginal_cost", "efficiency", "build_year", "lifetime"]},
                 index=ds["generators_i"].values)
g = g[(g.bus.map(bc) == "DE") & g.carrier.str.startswith("offwind")]
pos = pd.Index(ds["generators_t_p_max_pu_i"].values).get_indexer(g.index)
assert (pos >= 0).all()
pmax = pd.DataFrame(ds["generators_t_p_max_pu"].isel(generators_t_p_max_pu_i=pos).values, index=snap, columns=g.index)
n = pypsa.Network()
n.set_snapshots(snap)
de_buses = bc.index[bc == "DE"]
n.add("Bus", de_buses, country="DE")
n.add("Carrier", g.carrier.unique())
n.add("Generator", g.index, **{k: g[k] for k in g.columns}, p_max_pu=pmax)

spec = importlib.util.spec_from_file_location("calibration_ws", "workshop/calibration.py")
cal = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cal)
cal.lever_offshore_relocate(n, "market", {})
ng = n.generators[n.generators.carrier.str.startswith("offwind")]
p = n.generators_t.p_max_pu[ng.index]
cf_mod = p @ ng.p_nom / ng.p_nom.sum()
print(f"relocated: {len(ng)} generators, {ng.p_nom.sum():.0f} MW at {sorted(ng.bus.unique())}")
print(f"model fleet CF (all 2025 hours): before A2 {pmax.to_numpy().mean(axis=0) @ g.p_nom / g.p_nom.sum():.3f}, "
      f"after A2 {cf_mod.mean():.3f}; max {cf_mod.max():.4f}")

# --- measured
EC = "analysis/data/external/energy_charts/"
price = pd.read_csv(EC + "price_DE-LU.csv", index_col=0, parse_dates=True).iloc[:, 0].reindex(snap)
pub = pd.read_csv(EC + "public_power_de.csv", index_col=0, parse_dates=True, usecols=["time_utc", "Wind offshore"]).iloc[:, 0].reindex(snap)
rd = pd.read_csv("analysis/fits/cache/redispatch_res_hourly.csv", index_col=0, parse_dates=True).reindex(snap).fillna(0)
inst = pd.read_csv(EC + "installed_power_de_monthly.csv", index_col="month")
inst.index = pd.to_datetime(inst.index + "-01") + pd.offsets.MonthBegin(1)
inst = inst.loc["2024-11":"2026-02"]
cap = inst.reindex(inst.index.union(snap)).interpolate(method="time").reindex(snap)["Wind offshore"]
obs = pub / (cap * 1e3)
target = (pub + rd.rd_offshore) / (cap * 1e3)
month = pd.Series(snap.month, index=snap)
valid = (month != 9) & pub.notna() & price.notna()
mk = valid & (price > 0)
sel = mk & (rd.rd_total < 200)  # evaluation set as before (measured, no TSO curtailment)
cf_old = pd.Series(pmax.to_numpy() @ g.p_nom.to_numpy() / g.p_nom.sum(), index=snap)
print(f"fit hours (no Sep, price>0): {mk.sum()}, evaluation hours (also TSO RES curt. < 200 MW): {sel.sum()}")
print(f"mean CF on valid hours: model before A2 {cf_old[valid].mean():.3f}, after A2 {cf_mod[valid].mean():.3f}, "
      f"measured {obs[valid].mean():.3f}, measured+TSO {target[valid].mean():.3f}; r(model,measured) fit set "
      f"before {cf_old[sel].corr(obs[sel]):.3f} after {cf_mod[sel].corr(obs[sel]):.3f}")
print("lag corr after A2 (fit set):", {l: round(cf_mod.shift(l)[sel].corr(obs[sel]), 4) for l in range(-3, 3)})

bx, by = fit_qmap(cf_mod[mk].to_numpy(), target[mk].to_numpy())
pts = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8]
print("curve: " + " ".join(f"{q:.1f}->{np.interp(q, bx, by):.3f}" for q in pts) + f"  max {bx[-2]:.4f}->{by[-2]:.3f}")
capgw = cap.to_numpy()


def mae_bias(pred, m):
    e = (pred - obs[m].to_numpy()) * capgw[m.to_numpy()]
    return np.abs(e).mean(), e.mean()


mapped_all = np.interp(cf_mod[valid].to_numpy(), bx, by) * capgw[valid.to_numpy()]
print(f"energy: mapped availability {mapped_all.mean():.2f} GW, measured {pub[valid].mean()/1e3:.2f}, "
      f"measured+TSO {(pub + rd.rd_offshore)[valid].mean()/1e3:.2f} GW; mapped mean CF {np.interp(cf_mod[valid], bx, by).mean():.3f}")
print("fit set: raw after A2 MAE %.2f bias %+.2f GW | mapped MAE %.2f bias %+.2f GW" %
      (*mae_bias(cf_mod[sel].to_numpy(), sel), *mae_bias(np.interp(cf_mod[sel], bx, by), sel)))
acc = np.zeros(3); n_ = 0
old_map = pd.read_csv("data/backcast/inputs/wind_cf_mapping.csv").query("carrier == 'offwind'")
for m_ in [1, 2, 3, 4, 5, 6, 7, 8, 10, 11, 12]:
    tr, te = mk & (month != m_), sel & (month == m_)
    lx, ly = fit_qmap(cf_mod[tr].to_numpy(), target[tr].to_numpy())
    r_raw = mae_bias(cf_mod[te].to_numpy(), te)
    r_new = mae_bias(np.interp(cf_mod[te], lx, ly), te)
    r_old = mae_bias(np.interp(cf_old[te], old_map.model_cf, old_map.mapped_cf), te)  # old curve, in-sample
    acc += np.array([r_raw[0], r_new[0], r_old[0]]) * te.sum(); n_ += te.sum()
    print(f"  m={m_:2d} n={te.sum():4d} raw(A2) MAE {r_raw[0]:.2f} | LOO A2-mapped MAE {r_new[0]:.2f} bias {r_new[1]:+.2f}")
print(f"pooled LOO MAE: raw A2 {acc[0]/n_:.2f} GW -> A2 mapped {acc[1]/n_:.2f} GW "
      f"(old curve on old profiles, in-sample: {acc[2]/n_:.2f} GW)")
pd.DataFrame({"carrier": "offwind", "model_cf": np.round(bx, 4), "mapped_cf": np.round(by, 4)}).to_csv(
    "data/backcast/inputs/wind_cf_mapping_offshore_a2.csv", index=False)
