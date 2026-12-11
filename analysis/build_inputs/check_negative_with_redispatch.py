"""Lever C3: in negative-price hours of the tuning/training weeks, add back the observed TSO
curtailment (wind+solar redispatch) to see the purely market-driven reduction of wind+solar.
Uses only data/backcast/observed (training) and observed_tuning (no holdout, no test week)."""
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[2]
EC = ROOT / "analysis/data/external/energy_charts"
obs = pd.concat([pd.read_csv(f, index_col=0, parse_dates=True) for d in ["observed", "observed_tuning"]
                 for f in sorted((ROOT / "data/backcast" / d).glob("2025-*.csv"))])
obs = obs[~obs.index.duplicated()]
obs = obs[obs.index.month != 9]
g = pd.read_csv(EC / "public_power_de.csv", index_col=0, parse_dates=True)
f = pd.read_csv(EC / "forecast_de.csv", index_col=0, parse_dates=True)
df = pd.concat([obs, g[["Solar", "Wind onshore", "Wind offshore"]], f], axis=1, join="inner")
df["act"] = df[["Solar", "Wind onshore", "Wind offshore"]].sum(axis=1)
df["fc"] = df[["solar_day-ahead", "wind_onshore_day-ahead", "wind_offshore_day-ahead"]].sum(axis=1)
ref = df[df.price_eur_mwh >= 20]
r = ref.act.sum() / ref.fc.sum()
r2 = (ref.act + ref.curtailment_mw).sum() / ref.fc.sum()
print(f"weeks: {sorted(set(df.index.normalize().to_period('W').astype(str)))}")
print(f"ref ratio act/fc {r:.3f}, (act+TSO curt)/fc {r2:.3f}")
b = pd.cut(df.price_eur_mwh, [-1000, -20, -5, -0.01, 0.01, 20, 1000])
out = df.groupby(b, observed=True).apply(lambda x: pd.Series({
    "n": len(x), "fc_GW": x.fc.mean() / 1e3, "act_GW": x.act.mean() / 1e3, "tso_curt_GW": x.curtailment_mw.mean() / 1e3,
    "market_cut_GW": (x.fc * r2 - x.act - x.curtailment_mw).mean() / 1e3,
    "on_ratio": x["Wind onshore"].sum() / x["wind_onshore_day-ahead"].sum(),
    "off_ratio": x["Wind offshore"].sum() / x["wind_offshore_day-ahead"].sum()}))
print(out.round(2).to_string())
