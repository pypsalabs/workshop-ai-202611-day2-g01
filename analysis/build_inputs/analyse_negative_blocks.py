"""Lever C3: length of negative-price blocks (for EEG §51) and empirical wind supply curve.
September excluded. Local Energy-Charts files only."""
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[2]
EC = ROOT / "analysis/data/external/energy_charts"
p = pd.read_csv(EC / "price_DE-LU.csv", index_col=0, parse_dates=True)["price_eur_mwh"]
g = pd.read_csv(EC / "public_power_de.csv", index_col=0, parse_dates=True)
f = pd.read_csv(EC / "forecast_de.csv", index_col=0, parse_dates=True)
df = pd.concat([p.rename("price"), g, f], axis=1)
df = df[df.index.month != 9].dropna(subset=["price"])
neg = (df.price < 0).astype(int)
blk = (neg.diff() != 0).cumsum()
L = neg.groupby(blk).transform("sum") * neg
L = L.where(neg == 1)
print("negative hours by block length:", L.value_counts().sort_index().to_dict())
n = neg.sum()
for k in [1, 3, 4, 6]:
    print(f"share of negative hours in blocks >= {k} h: {(L >= k).sum() / n:.2f}")
print("number of blocks:", (L.groupby(blk).first().dropna()).shape[0])
# empirical curtailed share of forecast (normalised by reference ratio) by price band, wind
bands = [-1000, -100, -50, -30, -20, -10, -5, -2, -0.5, -0.01, 0.01, 5]
for a, fc in [("Wind onshore", "wind_onshore_day-ahead"), ("Wind offshore", "wind_offshore_day-ahead"), ("Solar", "solar_day-ahead")]:
    ok = df[fc] > 1000
    ref = df[ok & (df.price >= 20)]
    r = ref[a].sum() / ref[fc].sum()
    s = df[ok]
    grp = s.groupby(pd.cut(s.price, bands), observed=True)
    out = grp.apply(lambda x: pd.Series({"n": len(x), "produced_share": x[a].sum() / (x[fc].sum() * r), "fc_GW": x[fc].mean() / 1e3}))
    print("\n", a, f"(ref ratio {r:.3f})\n", out.round(3).to_string())
# monthly ratio check for solar in negative hours vs non-negative midday
s = df[(df["solar_day-ahead"] > 15000)]
s = s.assign(neg=s.price < 0)
print("\nsolar act/fc midday (fc>15GW) by month and negative flag:\n",
      s.groupby([s.index.month, "neg"]).apply(lambda x: x.Solar.sum() / x["solar_day-ahead"].sum()).unstack().round(3).to_string())
