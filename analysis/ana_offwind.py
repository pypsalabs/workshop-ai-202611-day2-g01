import pypsa, pandas as pd
n = pypsa.Network("results/de-backcast-2025/backcast/weeks/2025-06-23/solved_grid.nc")
g = n.generators
off = g[g.carrier.str.startswith("offwind") & (g.bus.map(n.buses.country)=="DE")]
df = pd.DataFrame({"p_nom":off.p_nom.round(0),"x":off.bus.map(n.buses.x).round(1),"y":off.bus.map(n.buses.y).round(1),"cf":n.generators_t.p_max_pu[off.index].mean().round(2)})
print(df.groupby(off.bus).agg({"p_nom":"sum","x":"first","y":"first","cf":"mean"}).sort_values("p_nom",ascending=False))
print("Baltic (x>10):", df[df.x>10].p_nom.sum(), "North Sea:", df[df.x<=10].p_nom.sum())
