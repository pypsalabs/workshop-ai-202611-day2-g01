"""Lever C3 check: energy balance residual (generation + trade + pumping - load) in negative vs other
midday hours, to test whether reported solar overstates feed-in when DV plants curtail. Sep excluded."""
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[2]
EC = ROOT / "analysis/data/external/energy_charts"
p = pd.read_csv(EC / "price_DE-LU.csv", index_col=0, parse_dates=True)["price_eur_mwh"]
g = pd.read_csv(EC / "public_power_de.csv", index_col=0, parse_dates=True)
df = pd.concat([p.rename("price"), g], axis=1)
df = df[df.index.month.isin([4, 5, 6, 7, 8])].dropna(subset=["price"])
gen = [c for c in g.columns if c not in ("Load", "Residual load", "Renewable share of load", "Renewable share of generation")]
df["resid_GW"] = (df[gen].sum(axis=1) - df.Load) / 1e3
mid = df[df.index.hour.isin([10, 11, 12, 13])]
print(mid.groupby(pd.cut(mid.price, [-1000, -20, -5, 0, 20, 60, 1000]), observed=True)[["resid_GW", "Solar"]].agg(["mean", "count"]).round(2).to_string())
