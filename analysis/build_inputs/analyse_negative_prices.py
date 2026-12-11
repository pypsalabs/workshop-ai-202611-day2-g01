"""Lever C3 evidence: RES feed-in vs day-ahead forecast in negative-price hours of 2025.

September is excluded completely (test week 15-21 Sep 2025 and its neighbourhood).
Reads only local Energy-Charts files (analysis/data/external/energy_charts/).
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
EC = ROOT / "analysis/data/external/energy_charts"
sys.path.insert(0, str(ROOT / "analysis/fetch"))
from guard import TEST_START, TEST_END  # noqa: E402

p = pd.read_csv(EC / "price_DE-LU.csv", index_col=0, parse_dates=True)["price_eur_mwh"]
g = pd.read_csv(EC / "public_power_de.csv", index_col=0, parse_dates=True)
f = pd.read_csv(EC / "forecast_de.csv", index_col=0, parse_dates=True)
df = pd.concat([p.rename("price"), g[["Solar", "Wind onshore", "Wind offshore", "Load",
               "Fossil brown coal / lignite", "Fossil hard coal", "Fossil gas", "Biomass",
               "Hydro Run-of-River", "Waste", "Cross border electricity trading",
               "Hydro pumped storage consumption"]], f], axis=1)
df = df[df.index.month != 9]  # drop all of September (test week guard by construction)
assert not ((df.index >= TEST_START.tz_localize(None)) & (df.index < TEST_END.tz_localize(None))).any()
df = df.dropna(subset=["price"])

neg = df.price < 0
print(f"hours {len(df)}, negative {neg.sum()} ({neg.mean():.1%}), zero/-0.01..0: {(df.price.between(-0.5,0)).sum()}")
print("negative hours per month:\n", df[neg].groupby(df[neg].index.month).size().to_string())
print("price quantiles in negative hours:", df.price[neg].quantile([0, .01, .05, .1, .25, .5, .75, .9]).round(1).to_dict())
bins = [-1000, -250, -100, -50, -20, -10, -5, -1, -0.01, 0]
print("distribution:\n", pd.cut(df.price[neg], bins).value_counts().sort_index().to_string())

pairs = {"Solar": "solar_day-ahead", "Wind onshore": "wind_onshore_day-ahead", "Wind offshore": "wind_offshore_day-ahead"}
# reference ratio actual/forecast in daytime hours with price >= 20 (no economic curtailment)
for a, fc in pairs.items():
    ok = df[fc] > 1000
    ref = df[ok & (df.price >= 20)]
    r_ref = ref[a].sum() / ref[fc].sum()
    out = {"ref(price>=20)": r_ref}
    for lo, hi in [(-0.01, 0.01), (-5, -0.01), (-20, -5), (-50, -20), (-1000, -50)]:
        s = df[ok & (df.price >= lo) & (df.price < hi)] if hi != 0.01 else df[ok & (df.price >= lo) & (df.price <= hi)]
        if len(s):
            out[f"[{lo},{hi}) n={len(s)}"] = s[a].sum() / s[fc].sum()
    s = df[ok & neg]
    out["all neg"] = s[a].sum() / s[fc].sum()
    out["all neg / ref"] = out["all neg"] / r_ref
    print(a, {k: round(v, 3) for k, v in out.items()})

# GW view for negative hours, daytime
s = df[neg]
print("\nmean GW in negative hours: ", (s[["Solar", "solar_day-ahead", "Wind onshore", "wind_onshore_day-ahead",
      "Wind offshore", "wind_offshore_day-ahead", "Load", "Fossil brown coal / lignite", "Fossil hard coal",
      "Fossil gas", "Biomass", "Cross border electricity trading", "Hydro pumped storage consumption"]].mean() / 1e3).round(2).to_string())
# deep negative hours
for thr in [-20, -50, -100]:
    d = df[df.price < thr]
    print(f"\nprice<{thr}: n={len(d)}; solar act/fc={d.Solar.sum()/d['solar_day-ahead'].sum():.3f}, "
          f"on={d['Wind onshore'].sum()/d['wind_onshore_day-ahead'].sum():.3f}, off={d['Wind offshore'].sum()/d['wind_offshore_day-ahead'].sum():.3f}; "
          f"lignite {d['Fossil brown coal / lignite'].mean()/1e3:.1f} GW, hard coal {d['Fossil hard coal'].mean()/1e3:.1f}, gas {d['Fossil gas'].mean()/1e3:.1f}, biomass {d.Biomass.mean()/1e3:.1f}")
# minimum fossil output overall in negative hours
print("\nmin GW in negative hours: lignite %.1f, hard coal %.1f, gas %.1f" % tuple(df[neg][c].min()/1e3 for c in ["Fossil brown coal / lignite", "Fossil hard coal", "Fossil gas"]))
# regression: solar shortfall (fc*ref - actual) vs price, in neg hours, midday
r = {a: df[(df[fc] > 1000) & (df.price >= 20)][a].sum() / df[(df[fc] > 1000) & (df.price >= 20)][fc].sum() for a, fc in pairs.items()}
s = df[neg & (df["solar_day-ahead"] > 10000)].copy()
s["solar_cut_GW"] = (s["solar_day-ahead"] * r["Solar"] - s.Solar) / 1e3
s["wind_cut_GW"] = (s["wind_onshore_day-ahead"] * r["Wind onshore"] - s["Wind onshore"] + s["wind_offshore_day-ahead"] * r["Wind offshore"] - s["Wind offshore"]) / 1e3
s["pb"] = pd.cut(s.price, [-1000, -50, -20, -5, -1, -0.01, 0])
print("\nimplied cut (GW) vs price band (neg hours, solar fc > 10 GW):\n", s.groupby("pb", observed=True)[["solar_cut_GW", "wind_cut_GW", "solar_day-ahead", "Solar"]].agg(["mean", "count"]).round(1).to_string())
# Fraction of forecast solar still produced in hours <= -5
d = df[(df.price <= -5) & (df["solar_day-ahead"] > 10000)]
print("\nprice<=-5 & solar fc>10GW: n=%d, solar act/(fc*ref)=%.3f, mean fc %.1f GW, mean act %.1f GW" % (
    len(d), d.Solar.sum() / (d["solar_day-ahead"].sum() * r["Solar"]), d["solar_day-ahead"].mean() / 1e3, d.Solar.mean() / 1e3))
