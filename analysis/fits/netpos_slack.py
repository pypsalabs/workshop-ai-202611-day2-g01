"""
(b)/(c) of the net-position study: observed 2025 DE commercial exchanges
(Energy-Charts cbet_de, + = import into DE) vs. the trade limits that lever D1
gives the model, in all hours and in high-price hours (DE price > 120).
September is excluded entirely (test week).
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
EC = ROOT / "analysis/data/external/energy_charts"
INP = ROOT / "data/backcast/inputs"

cbet = pd.read_csv(EC / "cbet_de.csv", index_col=0, parse_dates=True)
price = pd.read_csv(EC / "price_DE-LU.csv", index_col=0, parse_dates=True).iloc[:, 0]
hourly = pd.read_csv(INP / "border_limits_hourly.csv.gz", index_col=0, parse_dates=True)
cbet = cbet.resample("h").mean()
price = price.resample("h").mean()
idx = cbet.index.intersection(price.index).intersection(hourly.index)
idx = idx[(idx.month != 9) & (idx.year == 2025)]
cbet, price, h = cbet.loc[idx] * 1e3, price.loc[idx], hourly.loc[idx]

core = {"AT": "Austria", "BE": "Belgium", "CZ": "Czech Republic", "FR": "France",
        "NL": "Netherlands", "PL": "Poland"}
imp = sum(h[f"{c}>DE_LU"] for c in core)
exp = sum(h[f"DE_LU>{c}"] for c in core)
f_imp = np.minimum(1, -h.minNetPos_DE / imp)
f_exp = np.minimum(1, h.maxNetPos_DE / exp)
lim_imp = pd.DataFrame({c: h[f"{c}>DE_LU"] * f_imp for c in core})
lim_exp = pd.DataFrame({c: h[f"DE_LU>{c}"] * f_exp for c in core})
lim_imp["CH"], lim_exp["CH"] = 4000, 800
lim_imp["DK"], lim_exp["DK"] = 2000 + 585, 2000 + 585
obs = cbet.rename(columns={v: k for k, v in core.items()}).rename(
    columns={"Switzerland": "CH", "Denmark": "DK"})
core_obs = obs[list(core)].sum(axis=1)

hp = price > 120
print(f"hours used {len(idx)}, high-price hours {hp.sum()}")
for name, m in [("all", slice(None)), ("price>120", hp)]:
    o = obs.loc[m]
    print(f"\n== {name} ==")
    print("observed net import DE total (MW): mean %.0f  p90 %.0f" %
          (o["sum"].mean() * 1, o["sum"].quantile(0.9)))
    print("observed Core net import: mean %.0f  max %.0f" % (core_obs[m].mean(), core_obs[m].max()))
    print("Core import limit -minNetPos_DE: mean %.0f" % (-h.minNetPos_DE[m]).mean())
    print("model import limit sum (Core scaled + CH + DK): mean %.0f" % lim_imp[m].sum(axis=1).mean())
    print("slack = limit sum - observed net import: mean %.0f  p10 %.0f" % (
        (lim_imp[m].sum(axis=1) - o["sum"]).mean(), (lim_imp[m].sum(axis=1) - o["sum"]).quantile(0.1)))
    tab = pd.DataFrame({
        "obs_mean": o[list(lim_imp)].mean(),
        "obs_p95": o[list(lim_imp)].quantile(0.95),
        "obs_p05": o[list(lim_imp)].quantile(0.05),
        "lim_imp_mean": lim_imp[m].mean(),
        "lim_exp_mean": lim_exp[m].mean(),
        "share_at_imp_lim": (o[list(lim_imp)] >= 0.97 * lim_imp[m]).mean(),
    })
    print(tab.round(2).to_string())

# Swiss border in detail
ch = obs.CH
print("\nCH commercial exchange (+ = CH>DE), by month: mean, min, max, share of hours <= -790")
print(pd.DataFrame({"mean": ch.groupby(ch.index.month).mean(),
                    "min": ch.groupby(ch.index.month).min(),
                    "max": ch.groupby(ch.index.month).max(),
                    "p95": ch.groupby(ch.index.month).quantile(.95),
                    "at_export_lim": (ch <= -790).groupby(ch.index.month).mean()}).round(0).to_string())
print(ch.value_counts().head(8))
