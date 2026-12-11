import pandas as pd
d = pd.read_pickle("/tmp/diag2.pkl")
print(pd.DataFrame({"m_min": d.m_lignite.groupby(d.week).min()/1e3, "o_min": d.o_lignite.groupby(d.week).min()/1e3, "m_max": d.m_lignite.groupby(d.week).max()/1e3, "o_max": d.o_lignite.groupby(d.week).max()/1e3,
"m_gasmin": d.m_gas.groupby(d.week).min()/1e3, "o_gasmin": d.o_gas.groupby(d.week).min()/1e3}).round(1))
print("max model price", d.price_model.max(), "max obs", d.price_obs.max())
