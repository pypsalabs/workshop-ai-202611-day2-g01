import pandas as pd, numpy as np
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
d = pd.read_pickle("/tmp/diag.pkl")
loc = d.index.tz_localize("UTC").tz_convert("Europe/Berlin")
d["day"] = loc.date; d["h"] = loc.hour
rng = d.groupby(["week","day"]).agg(rm=("price_model", lambda x: x.max()-x.min()), ro=("price_obs", lambda x: x.max()-x.min())).groupby("week").mean()
print("daily range model vs obs"); print(rng.round(0))
d["sg"] = d.setter.str.replace(r"coupled .*", "coupled", regex=True)
print(pd.crosstab(d.week, d.sg, normalize="index").round(2))
print("mean model price by setter"); print(d.groupby("sg").price_model.describe().round(0))
# PHS cycling: hours with gen > 2GW, pumping < -2GW
print("PHS gen>2GW / pump<-2GW share, model vs obs")
print(pd.DataFrame({"m_gen": (d["m_pumped storage"]>2000).groupby(d.week).mean(), "o_gen": (d["o_pumped storage"]>2000).groupby(d.week).mean(),
  "m_pump": (d["m_pumped storage"]<-2000).groupby(d.week).mean(), "o_pump": (d["o_pumped storage"]<-2000).groupby(d.week).mean(),
  "m_abs": d["m_pumped storage"].abs().groupby(d.week).mean(), "o_abs": d["o_pumped storage"].abs().groupby(d.week).mean()}).round(2))
# intraday profile of dispatch error, summer and winter
s = d.week.isin(["2025-04-07","2025-05-12","2025-06-23","2025-07-14","2025-08-11"])
for lab, m in [("summer", s), ("winter+Oct", ~s)]:
    x = d[m]
    t = pd.DataFrame({k: (x[f"m_{k}"]-x[f"o_{k}"]).groupby(x.h).mean()/1e3 for k in ["lignite","hard coal","gas","pumped storage","net import","solar"]})
    t["err"] = x.err.groupby(x.h).mean(); t["pm"] = x.price_model.groupby(x.h).mean(); t["po"]=x.price_obs.groupby(x.h).mean()
    print(lab); print(t.iloc[::2].round(1))
# Oct
o = d[d.week=="2025-10-13"]
print("Oct: price model quantiles", o.price_model.quantile([0,.1,.5,.9,1]).round(0).to_dict(), "obs", o.price_obs.quantile([0,.1,.5,.9,1]).round(0).to_dict())
print(o.groupby("band", observed=True)[["err","m_gas","o_gas","m_lignite","o_lignite","m_hard coal","o_hard coal","m_net import","o_net import","m_wind onshore","o_wind onshore"]].mean().round(0))
print(o.groupby("band", observed=True)[[f"p_{z}" for z in ["AT","CH","FR","PL","DK1","NL"]]+[f"po_{z}" for z in ["AT","CH","FR","PL","DK1","NL"]]].mean().round(0))
print(pd.crosstab(o.setter, o.band))
# winter positive weeks
for w in ["2025-01-06","2025-11-10","2025-12-08"]:
    x = d[d.week==w]
    print(w, x.groupby("sg").err.agg(["size","mean"]).round(1).to_dict())
d.to_pickle("/tmp/diag2.pkl")
