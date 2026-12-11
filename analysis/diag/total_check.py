import pandas as pd
d = pd.read_pickle("/tmp/diag.pkl")
t = pd.read_csv("analysis/data/external/energy_charts/total_power_de.csv", index_col=0, parse_dates=True).reindex(d.index)
p = pd.read_csv("analysis/data/external/energy_charts/public_power_de.csv", index_col=0, parse_dates=True).reindex(d.index)
cols = [c for c in t.columns if c in p.columns]
print((t[cols]-p[cols]).mean().round(0))
print("total Load", t.get("Load", pd.Series()).mean(), "public Load", p.Load.mean(), "model load", d.load.mean())
