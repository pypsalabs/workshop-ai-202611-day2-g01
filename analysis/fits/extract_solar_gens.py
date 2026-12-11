"""Cache per-generator p_max_pu (float32) and p_nom of German solar generators."""
import numpy as np
import pandas as pd
import xarray as xr

ds = xr.open_dataset("resources/de-backcast-2025/networks/backcast_2025.nc")
bc = pd.Series(ds["buses_country"].values, index=ds["buses_i"].values)
g = pd.DataFrame({"bus": ds["generators_bus"].values, "carrier": ds["generators_carrier"].values,
                  "p_nom": ds["generators_p_nom"].values}, index=ds["generators_i"].values)
sel = g[(g.bus.map(bc) == "DE") & (g.carrier == "solar") & (g.p_nom > 0)]
pos = pd.Index(ds["generators_t_p_max_pu_i"].values).get_indexer(sel.index)
arr = ds["generators_t_p_max_pu"].isel(generators_t_p_max_pu_i=pos).values.astype("float32")
np.savez_compressed("analysis/fits/cache/solar_gens_de.npz", p=arr, p_nom=sel.p_nom.values,
                    names=sel.index.values.astype(str), snapshots=ds["snapshots_snapshot"].values)
print(arr.shape, sel.p_nom.sum(), sel.index[:3].tolist())
# example generator names of all VRE (for map_cf name parsing)
print(g[(g.bus.map(bc) == "DE") & g.carrier.str.contains("wind|solar")].index[:5].tolist(),
      g[(g.bus.map(bc) == "DE") & g.carrier.str.contains("offwind")].index[:5].tolist())
