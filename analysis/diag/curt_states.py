"""Model onshore wind / solar / offshore p_nom per German state (bus region area-weighted)."""
import geopandas as gpd
import pandas as pd
import pypsa

n = pypsa.Network("/home/coder/snap/C6_D4/2025-01-06/solved_grid.nc")
reg = gpd.read_file("resources/de-backcast-2025/onshore_regions.geojson").set_index("name")
reg = reg[reg.index.str.startswith("DE")]
nuts = gpd.read_file("resources/de-backcast-2025/nuts3_shapes.geojson")
print(nuts.columns.tolist()[:8])
idcol = [c for c in nuts.columns if c.lower() in ("index", "id", "nuts_id", "name")][0]
nuts = nuts[nuts[idcol].astype(str).str.startswith("DE")].copy()
nuts["state"] = nuts[idcol].astype(str).str[:3]
st = nuts.dissolve("state").to_crs(3035)
r = reg.to_crs(3035)
ov = gpd.overlay(r.reset_index(), st.reset_index()[["state", "geometry"]], how="intersection")
ov["a"] = ov.area
ov["w"] = ov.a / ov.groupby("name").a.transform("sum")
g = n.generators[n.generators.carrier.isin(["onwind", "solar", "offwind-ac"]) & n.generators.bus.str.startswith("DE")]
pn = g.groupby(["bus", "carrier"]).p_nom.sum().unstack().fillna(0)
m = ov.merge(pn, left_on="name", right_index=True)
for c in pn.columns:
    m[c] = m[c] * m.w
names = {"DEF": "SH", "DE9": "NI", "DE6": "HH", "DE5": "HB", "DE8": "MV", "DE4": "BB", "DE3": "BE",
         "DEE": "ST", "DED": "SN", "DEG": "TH", "DEA": "NW", "DE7": "HE", "DEB": "RP", "DEC": "SL",
         "DE1": "BW", "DE2": "BY"}
out = m.groupby("state")[list(pn.columns)].sum().div(1e3).round(2)
out.index = out.index.map(names)
print(out.sort_values("onwind", ascending=False).to_string())
