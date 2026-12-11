"""Check map_cf/map_solar on the model's German wind and solar for two weeks (fleet CF after = curve(CF before))."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

sys.path.insert(0, str(Path(__file__).parent))
from apply_mapping import load_wind_mapping, map_cf, map_solar  # noqa: E402

ds = xr.open_dataset("resources/de-backcast-2025/networks/backcast_2025.nc")
snap = pd.to_datetime(ds["snapshots_snapshot"].values)
bc = pd.Series(ds["buses_country"].values, index=ds["buses_i"].values)
g = pd.DataFrame({"bus": ds["generators_bus"].values, "carrier": ds["generators_carrier"].values,
                  "p_nom": ds["generators_p_nom"].values}, index=ds["generators_i"].values)
g = g[(g.bus.map(bc) == "DE") & g.carrier.isin(["onwind", "offwind-ac", "offwind-dc", "offwind-float", "solar"])]
names = pd.Index(ds["generators_t_p_max_pu_i"].values)
m = load_wind_mapping("data/backcast/inputs/wind_cf_mapping.csv")
for a, b in [("2025-01-01", "2025-01-13"), ("2025-06-18", "2025-06-30")]:
    t = (snap >= a) & (snap < b)
    pos = names.get_indexer(g.index)
    p = pd.DataFrame(ds["generators_t_p_max_pu"].isel(snapshots=np.flatnonzero(t), generators_t_p_max_pu_i=pos).values,
                     index=snap[t], columns=g.index)
    new = map_cf(p, m, carriers=g.carrier, p_nom=g.p_nom)
    for grp, cs in [("onwind", ["onwind"]), ("offwind", ["offwind-ac", "offwind-dc", "offwind-float"])]:
        c = g.index[g.carrier.isin(cs) & (g.p_nom > 0)]
        cf0 = p[c] @ g.p_nom[c] / g.p_nom[c].sum()
        cf1 = new[c] @ g.p_nom[c] / g.p_nom[c].sum()
        err = (cf1 - np.interp(cf0, *m[grp])).abs().max()
        print(f"{a} {grp}: fleet CF {cf0.mean():.3f} -> {cf1.mean():.3f}, max {cf0.max():.3f} -> {cf1.max():.3f}, "
              f"max deviation from curve (clipping) {err:.4f}, {(new[c] >= 1).sum().sum()} clipped values")
    c = g.index[(g.carrier == "solar")]
    s = map_solar(p[c], 0.5512, 0.1252)
    print(f"{a} solar mean CF {(p[c] @ g.p_nom[c]).sum() / g.p_nom[c].sum() / len(p):.3f} -> {(s @ g.p_nom[c]).sum() / g.p_nom[c].sum() / len(p):.3f}")
