"""Model vs observed TSO curtailment per region and technology, tuning weeks.

Model: grid-run curtailment per bus and carrier, scaled per hour by
(grid - market)_+ / grid of the whole country (the market run's curtailment
has no meaningful location). Observed: redispatch_2025 per site (curt_obs_sites.py),
September excluded.
"""
import geopandas as gpd
import pandas as pd
import pypsa
from shapely.geometry import Point

SNAP = "/home/coder/snap/C6_D4"
WEEKS = ["2025-01-06", "2025-02-10", "2025-03-10", "2025-04-07", "2025-05-12", "2025-06-23",
         "2025-07-14", "2025-08-11", "2025-10-13", "2025-11-10", "2025-12-08"]
CARR = ["solar", "solar-hsat", "onwind", "offwind-ac", "offwind-dc", "offwind-float",
        "offwind-ac-relocated"]
BALTIC_BUSES = {"DE0 37AC", "DE0 62AC", "DE0 35AC", "DE0 86AC", "DE0 99AC", "DE0 54AC", "DE0 90AC"}


def region_of_bus(x, y, name):
    if name == "DE0 3AC" or (y >= 53.6 and x < 11.0):
        return "SH+HH"
    if x < 11.0 and y >= 52.1:
        return "Lower Saxony"
    if x >= 11.0 and y >= 50.5:
        return "50Hertz NE"
    return "South/West"


def tech(c):
    return "solar" if c.startswith("solar") else ("onwind" if c == "onwind" else "offwind")


def curt_by_gen(n):
    g = n.generators[n.generators.carrier.isin(CARR) & (n.generators.bus.map(n.buses.country) == "DE")]
    av = n.get_switchable_as_dense("Generator", "p_max_pu")[g.index] * g.p_nom
    return (av - n.generators_t.p[g.index]).clip(lower=0), g


rows, hourly = [], {}
for w in WEEKS:
    gn = pypsa.Network(f"{SNAP}/{w}/solved_grid.nc")
    mn = pypsa.Network(f"{SNAP}/{w}/solved_market.nc")
    start = pd.Timestamp(w).tz_localize("Europe/Berlin").tz_convert("UTC").tz_localize(None)
    sns = gn.snapshots[gn.snapshots >= start]
    cg, g = curt_by_gen(gn)
    cm, _ = curt_by_gen(mn)
    cg, cm = cg.loc[sns], cm.loc[sns]
    tg, tm = cg.sum(1), cm.reindex(columns=cm.columns).sum(1)
    model = (tg - tm).clip(lower=0)
    scale = (model / tg).fillna(0)
    b = gn.buses.loc[g.bus]
    reg = pd.Series([region_of_bus(x, y, nm) for x, y, nm in zip(b.x, b.y, b.index)], index=g.index)
    te = g.carrier.map(tech)
    reg[te == "offwind"] = ["Offshore Baltic" if bb in BALTIC_BUSES else
                            "Offshore Büttel" if bb == "DE0 44AC" else "Offshore Ems/Jade"
                            for bb in g.bus[te == "offwind"]]
    att = cg.mul(scale, axis=0)
    e = att.sum() / 1e3
    df = pd.DataFrame({"gwh": e, "region": reg, "tech": te, "bus": g.bus})
    df["week"] = w
    rows.append(df.groupby(["week", "region", "tech"]).gwh.sum().reset_index())
    # per bus too
    hourly[w] = att.T.groupby(g.bus).sum().T
    print(w, round(model.sum() / 1e3, 1), "market", round(tm.sum() / 1e3, 1), "grid", round(tg.sum() / 1e3, 1), flush=True)
m = pd.concat(rows)
m.to_csv("analysis/diag/curt_model_regions.csv", index=False)
pd.concat(hourly, names=["week"]).to_csv("analysis/diag/curt_model_bus_hourly.csv.gz")
print(m.pivot_table(index="week", columns=["region", "tech"], values="gwh", aggfunc="sum").round(0).fillna(0).to_string())
