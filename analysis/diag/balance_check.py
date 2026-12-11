import pandas as pd
d = pd.read_pickle("/tmp/diag.pkl")
m = [c for c in d if c.startswith("m_") and c!="m_load"]; o=[c for c in d if c.startswith("o_") and c!="o_load"]
print((d[m].sum(1)-d.load).groupby(d.week).mean().round(0))
print((d[o].sum(1)-d.o_load).groupby(d.week).mean().round(0))
print(d[m].mean().round(0)); print(d[o].mean().round(0))
