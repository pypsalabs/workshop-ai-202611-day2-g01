import pypsa, pandas as pd
n = pypsa.Network("/home/coder/snap/C6_D4/2025-01-06/solved_grid.nc")
de = n.buses[(n.buses.country == "DE") & (n.buses.carrier == "AC")]
print(len(de)); print(de[["x", "y"]].round(2).sort_values("y").to_string())
g = n.generators[n.generators.bus.isin(de.index)]
print(g.groupby("carrier").p_nom.sum().round(0))
print(n.lines[["bus0","bus1","s_nom","s_max_pu"]].head())
print(n.lines_t.keys() if hasattr(n.lines_t,'keys') else '')
print({k: v.shape for k, v in n.lines_t.items() if len(v.columns)})
print(n.snapshots[:3], n.snapshots[-1])
print(n.links.carrier.value_counts())
