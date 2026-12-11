import pandas as pd, numpy as np
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
d = pd.read_csv("analysis/diag/price_diag_hourly.csv", index_col=0, parse_dates=True)
d["err"] = d.price_model - d.price_obs
d["band"] = pd.cut(d.price_obs, [-1e9, 40, 120, 1e9], labels=["low", "mid", "high"])
print("price_model vs p_DE max diff", (d.price_model - d.p_DE).abs().max())
r = d.groupby("week").agg(bias=("err", "mean"), mae=("err", lambda x: x.abs().mean()),
    std_m=("price_model", "std"), std_o=("price_obs", "std"), mean_o=("price_obs", "mean"))
for b in ["low", "mid", "high"]:
    s = d[d.band == b].groupby("week").err
    r[f"n_{b}"] = s.size(); r[f"bias_{b}"] = s.mean(); r[f"maeShare_{b}"] = d[d.band==b].groupby("week").err.apply(lambda x: x.abs().sum()) / d.groupby("week").err.apply(lambda x: x.abs().sum())
r["neg_obs"] = d.groupby("week").price_obs.apply(lambda x: (x < 0).sum())
r["shed_h"] = d.groupby("week")["m_load shedding"].apply(lambda x: (x > 1).sum())
print(r.round(1)); print(r.mean().round(1))
print("pooled band", d.groupby("band", observed=True).err.agg(["size","mean", lambda x: x.abs().mean()]).round(1))
# dispatch
techs = ["lignite","hard coal","gas","biomass","waste","hydro","pumped storage","wind onshore","wind offshore","solar","net import","load"]
d["m_load"]=d["load"]
dd = pd.DataFrame({t: (d[f"m_{t}"]-d[f"o_{t}"]).groupby(d.week).mean()/1e3 for t in techs if f"m_{t}" in d})
print("model - observed GW"); print(dd.round(2)); print(dd.mean().round(2))
print("obs mean GW"); print(pd.DataFrame({t: d[f"o_{t}"].groupby(d.week).mean()/1e3 for t in techs}).mean().round(2))
# by band
print("model-obs GW by price band (pooled)")
print(pd.DataFrame({t: (d[f"m_{t}"]-d[f"o_{t}"]).groupby(d.band, observed=True).mean()/1e3 for t in techs}).round(2))
# setter
d["big"] = d.err.abs() > 30
print("setter all"); print(pd.crosstab(d.setter, d.band, margins=True))
print("setter: mean err by setter"); print(d.groupby("setter").err.agg(["size","mean",lambda x:x.abs().mean()]).round(1))
print("setter in big error hours"); print(pd.crosstab(d.setter[d.big], np.sign(d.err[d.big])))
# coupling: model vs observed
Z = ["AT","BE","CH","CZ","DK1","DK2","FR","NL","PL"]
cm = pd.DataFrame({z: ((d[f"p_{z}"]-d.p_DE).abs()<0.5).groupby(d.week).mean() for z in Z})
co = pd.DataFrame({z: ((d[f"po_{z}"]-d.price_obs).abs()<0.5).groupby(d.week).mean() for z in Z})
print("coupled share model"); print(cm.round(2)); print("observed"); print(co.round(2))
print("any coupled model", ((pd.concat([(d[f"p_{z}"]-d.p_DE).abs()<0.5 for z in Z],axis=1)).any(axis=1)).groupby(d.week).mean().round(2).to_dict())
print("any coupled obs", ((pd.concat([(d[f"po_{z}"]-d.price_obs).abs()<0.5 for z in Z],axis=1)).any(axis=1)).groupby(d.week).mean().round(2).to_dict())
# neighbour price bias
nb = pd.DataFrame({z: (d[f"p_{z}"]-d[f"po_{z}"]).groupby(d.week).mean() for z in Z})
print("neighbour price bias model-obs"); print(nb.round(1))
# error by hour of day (local)
loc = d.index.tz_localize("UTC").tz_convert("Europe/Berlin").hour
print("err by local hour"); print(d.err.groupby(loc).mean().round(1).to_dict())
print("err by hour, summer weeks"); s=d.week.isin(["2025-04-07","2025-05-12","2025-06-23","2025-07-14","2025-08-11"]); print(d.err[s].groupby(loc[s]).mean().round(1).to_dict())
# corr of err with dispatch errors
for t in techs:
    print(t, round(np.corrcoef(d.err, d[f"m_{t}"]-d[f"o_{t}"])[0,1],2))
d.to_pickle("/tmp/diag.pkl")
