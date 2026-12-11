"""
D3: ex-ante availability of the French nuclear fleet 2025 from REMIT notices.

    pixi run python -I analysis/build_inputs/build_fr_nuclear_availability.py <EDF export csv>

Raw data: RTE Inside Information Platform (iip.cloud-rte-france.com), "Production
unavailability", pre-built export "by market participant" EDF (17X100A100R00182), all
versions of every notice with their publication time (see data/backcast/inputs/README_borders.md).

For delivery day D (Europe/Paris) every notice is taken in the latest version published
before D-1 12:00 Europe/Paris (day-ahead gate closure). Versions published later, which
would carry information that was not known at the auction, are dropped. Dismissed versions
void a notice. Per reactor, available = min over the notices covering the time, else the
installed capacity. 5-minute grid, hourly mean.

Outputs: data/backcast/inputs/fr_nuclear_availability_2025.csv (hourly, UTC)
         data/backcast/inputs/fr_nuclear_availability_2025_daily.csv
"""

import sys

import numpy as np
import pandas as pd

RAW = sys.argv[1]
use = ["Publication Date/Time (UTC)", "Message ID", "Version", "Event Status", "Type of Unavailability",
       "Affected Asset or Unit", "Fuel Type", "Installed Capacity", "Interval Start (UTC)",
       "Interval Stop (UTC)", "Available Capacity"]
nu = pd.read_csv(RAW, usecols=use, encoding="utf-8-sig", low_memory=False)
nu = nu[nu["Fuel Type"] == "Nuclear"].copy()
for c in ["Publication Date/Time (UTC)", "Interval Start (UTC)", "Interval Stop (UTC)"]:
    nu[c] = pd.to_datetime(nu[c], utc=True)
nu = nu.rename(columns={"Publication Date/Time (UTC)": "pub", "Interval Start (UTC)": "s", "Interval Stop (UTC)": "e",
                        "Affected Asset or Unit": "unit", "Available Capacity": "avail",
                        "Installed Capacity": "inst", "Event Status": "status", "Type of Unavailability": "typ"})
nu["base"] = nu["Message ID"].str.replace(r"_\d{3}$", "", regex=True)
nu = nu[~nu.unit.str.startswith("FESSENHEIM")]  # closed 2020
keep = nu[(nu.e > "2024-12-30") & (nu.s < "2026-01-02")].base.unique()
nu = nu[nu.base.isin(keep)].sort_values(["pub", "Version"])
inst = nu.groupby("unit").inst.max()
units = list(inst.index)
uidx = {u: i for i, u in enumerate(units)}
print(len(units), "reactors,", inst.sum(), "MW")

STEP = pd.Timedelta("5min")


def availability(day, cutoff, typ=None):
    t0 = day.tz_convert("UTC")
    t1 = (day + pd.DateOffset(days=1)).tz_convert("UTC")
    v = nu[nu.pub <= cutoff] if cutoff is not None else nu
    v = v.groupby("base").tail(1)
    v = v[(v.status != "Dismissed") & (v.e > t0) & (v.s < t1)]
    if typ:
        v = v[v.typ == typ]
    grid = pd.date_range(t0, t1, freq=STEP, inclusive="left")
    A = np.tile(inst.values[:, None].astype(float), (1, len(grid)))
    g = grid.values
    for r in v.itertuples():
        m = (g >= r.s.to_datetime64()) & (g < r.e.to_datetime64())
        i = uidx[r.unit]
        A[i, m] = np.minimum(A[i, m], r.avail)
    return pd.Series(A.sum(0), index=grid).resample("1h").mean()


days = pd.date_range("2025-01-01", "2025-12-31", freq="D", tz="Europe/Paris")
ex, pl = [], []
for d in days:
    cutoff = (d - pd.Timedelta(days=1) + pd.Timedelta(hours=12)).tz_convert("UTC")
    ex.append(availability(d, cutoff))
    pl.append(availability(d, cutoff, "Planned"))
res = pd.DataFrame({"available_mw_exante": pd.concat(ex).round(0),
                    "available_mw_exante_planned_only": pd.concat(pl).round(0)})
res.index = res.index.tz_convert("UTC").tz_localize(None)
res.index.name = "time_utc"
res["installed_mw"] = inst.sum()
res["p_max_pu_exante"] = (res.available_mw_exante / inst.sum()).round(4)
res.to_csv("data/backcast/inputs/fr_nuclear_availability_2025.csv")
daily = res.copy()
daily.index = daily.index.tz_localize("UTC").tz_convert("Europe/Paris")
daily = daily.resample("D").mean()
daily.index = daily.index.date
daily.index.name = "day_local"
daily.round({"available_mw_exante": 0, "available_mw_exante_planned_only": 0, "installed_mw": 0, "p_max_pu_exante": 4}).to_csv("data/backcast/inputs/fr_nuclear_availability_2025_daily.csv")
print(res.resample("MS").mean().round(0).to_string())

# check against the final notice versions, training weeks only (never the test week)
for wk in ["2025-01-06", "2025-06-23"]:
    ds = pd.date_range(wk, periods=7, freq="D", tz="Europe/Paris")
    post = pd.concat([availability(d, None) for d in ds])
    post.index = post.index.tz_convert("UTC").tz_localize(None)
    print(wk, "ex-ante mean", round(res.available_mw_exante.reindex(post.index).mean()),
          "final-version mean", round(post.mean()))
