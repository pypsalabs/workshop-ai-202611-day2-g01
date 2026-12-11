import json, pandas as pd, pypsa
d = json.load(open("analysis/data/pp_2025-01-04.json"))
t = pd.to_datetime(d["unix_seconds"], unit="s")
obs = pd.DataFrame({p["name"]: p["data"] for p in d["production_types"]}, index=t).astype(float)
obs = obs.groupby(obs.index.floor("h")).mean()/1e3
n = pypsa.Network("results/de-backcast-2025/backcast/weeks/2025-01-06/solved_market.nc")
g = n.generators; de = g.index[g.bus.map(n.buses.country)=="DE"]
av = (n.get_switchable_as_dense("Generator","p_max_pu")[de]*g.p_nom[de]).T.groupby(g.carrier[de]).sum().T/1e3
p = n.generators_t.p[de].T.groupby(g.carrier[de]).sum().T/1e3
pr = pd.read_csv("results/de-backcast-2025/backcast/weeks/2025-01-06/predictions.csv", index_col=0, parse_dates=True)
ob = pd.read_csv("data/backcast/observed/2025-01-06.csv", index_col=0, parse_dates=True)
idx = pr.index[:36:3]
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(pd.DataFrame({"price_m":pr.price_model,"price_o":ob.price_eur_mwh,"onw_av_m":av.onwind,"onw_o":obs["Wind onshore"],"off_av_m":av["offwind-ac"],"off_o":obs["Wind offshore"],
   "coal_m":p.coal,"coal_o":obs["Fossil hard coal"],"lig_m":p.lignite,"lig_o":obs["Fossil brown coal / lignite"],"gas_o":obs["Fossil gas"],"imp_o":obs["Cross border electricity trading"]}).loc[idx].round(1))
