"""
Extract hourly German wind/solar fleet availability and DE load from the 2025
model network into a small CSV (analysis/fits/cache/model_res_de.csv).

Reads only the needed variables via xarray (light on memory).
Output columns (MW, UTC-naive index = model snapshots):
  avail_<group>  sum over German generators of p_max_pu * p_nom (as-built p_nom)
  pnom_<group>   sum of p_nom (as built; constant)
  load_de        sum of loads_t.p_set at German buses
"""
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

NC = "resources/de-backcast-2025/networks/backcast_2025.nc"
OUT = Path("analysis/fits/cache/model_res_de.csv")
GROUPS = {
    "onwind": ["onwind"],
    "offwind": ["offwind-ac", "offwind-dc", "offwind-float"],
    "solar": ["solar", "solar-hsat", "solar rooftop"],
}

ds = xr.open_dataset(NC)
snap = pd.to_datetime(ds["snapshots_snapshot"].values)
bus_country = pd.Series(ds["buses_country"].values, index=ds["buses_i"].values)
gen = pd.DataFrame(
    {
        "bus": ds["generators_bus"].values,
        "carrier": ds["generators_carrier"].values,
        "p_nom": ds["generators_p_nom"].values,
        "p_max_pu": ds["generators_p_max_pu"].values,
    },
    index=ds["generators_i"].values,
)
gen["country"] = gen.bus.map(bus_country)
tv_names = pd.Index(ds["generators_t_p_max_pu_i"].values)
out = {}
info = []
for g, carriers in GROUPS.items():
    for c in carriers + [None]:
        sel = gen[(gen.country == "DE") & (gen.carrier.isin(carriers if c is None else [c]))]
        if c is not None:
            info.append((g, c, len(sel), sel.p_nom.sum()))
        if c is not None:
            continue
        pos = tv_names.get_indexer(sel.index)
        assert (pos >= 0).all(), "static p_max_pu not handled"
        pmpu = ds["generators_t_p_max_pu"].isel(generators_t_p_max_pu_i=pos).values
        out[f"avail_{g}"] = pmpu @ sel.p_nom.values
        out[f"pnom_{g}"] = np.full(len(snap), sel.p_nom.sum())
for c in ["solar", "solar-hsat", "solar rooftop"]:
    sel = gen[(gen.country == "DE") & (gen.carrier == c)]
    if len(sel):
        pos = tv_names.get_indexer(sel.index)
        out[f"avail_{c}"] = ds["generators_t_p_max_pu"].isel(generators_t_p_max_pu_i=pos).values @ sel.p_nom.values
        out[f"pnom_{c}"] = np.full(len(snap), sel.p_nom.sum())

load_bus = pd.Series(ds["loads_bus"].values, index=ds["loads_i"].values)
lt_names = pd.Index(ds["loads_t_p_set_i"].values)
de_loads = load_bus[load_bus.map(bus_country) == "DE"].index
pos = lt_names.get_indexer(de_loads)
out["load_de"] = ds["loads_t_p_set"].isel(loads_t_p_set_i=pos[pos >= 0]).values.sum(axis=1)
df = pd.DataFrame(out, index=pd.DatetimeIndex(snap, name="time_utc"))
OUT.parent.mkdir(parents=True, exist_ok=True)
df.round(2).to_csv(OUT)
print(pd.DataFrame(info, columns=["group", "carrier", "n", "p_nom_MW"]))
print(f"DE loads: {len(de_loads)}, with time series: {(pos>=0).sum()}")
print(df.describe().T)
