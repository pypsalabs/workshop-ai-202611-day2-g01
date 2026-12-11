"""
Extract hourly diagnostics of the DE price from the pkg2_all snapshots
(market run) for the 11 tuning weeks: model/observed price, German dispatch
by technology (model vs Energy-Charts public_power_de), net imports,
neighbour zone prices (model vs observed), and the price-setting unit.

Read-only. Never touches the test week (only tuning-week hours are read)
or data/backcast/observed_holdout/.
Output: analysis/diag/price_diag_hourly.csv
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pypsa

ROOT = Path(__file__).resolve().parents[2]
SNAP = Path("/home/coder/snap/pkg2_all")
EC = ROOT / "analysis/data/external/energy_charts"
WEEKS = sorted(p.name for p in SNAP.iterdir() if p.is_dir())
ZONES = ["AT", "BE", "CH", "CZ", "DK1", "DK2", "FR", "NL", "PL"]

TECH = {  # model carrier -> tech
    "lignite": "lignite", "coal": "hard coal", "CCGT": "gas", "OCGT": "gas",
    "oil": "oil", "biomass": "biomass", "waste": "waste", "ror": "hydro",
    "hydro": "hydro", "onwind": "wind onshore", "solar": "solar", "solar-hsat": "solar",
    "geothermal": "other", "load shedding": "load shedding", "PHS": "pumped storage",
}
OBS = {  # Energy-Charts column -> tech
    "Fossil brown coal / lignite": "lignite", "Fossil hard coal": "hard coal",
    "Fossil coal-derived gas": "gas", "Fossil gas": "gas", "Fossil oil": "oil",
    "Biomass": "biomass", "Waste": "waste", "Hydro Run-of-River": "hydro",
    "Hydro water reservoir": "hydro", "Hydro pumped storage": "pumped storage",
    "Hydro pumped storage consumption": "pumped storage",
    "Wind offshore": "wind offshore", "Wind onshore": "wind onshore", "Solar": "solar",
    "Geothermal": "other", "Others": "other",
}


def zone_of(n, bus):
    c = n.buses.at[bus, "country"]
    if c in ("DE", "LU"):
        return "DE"
    if c == "DK":
        return "DK2" if n.buses.at[bus, "x"] > 11.0 else "DK1"
    return c


def main():
    pp = pd.read_csv(EC / "public_power_de.csv", index_col=0, parse_dates=True)
    cbet = pd.read_csv(EC / "cbet_de.csv", index_col=0, parse_dates=True)
    prices_obs = {
        z: pd.read_csv(EC / f"price_{z}.csv", index_col=0, parse_dates=True).iloc[:, 0]
        for z in ZONES
    }
    out = []
    for w in WEEKS:
        pred = pd.read_csv(SNAP / w / "predictions.csv", parse_dates=["time_utc"])
        idx = pd.DatetimeIndex(pred.time_utc)  # 168 scored hours (tuning week only)
        n = pypsa.Network(SNAP / w / "solved_market.nc")
        sns = pd.DatetimeIndex(n.snapshots)
        zone = pd.Series({b: zone_of(n, b) for b in n.buses.index})
        load = n.loads_t.p_set.T.groupby(n.loads.bus).sum().T
        mp = n.buses_t.marginal_price
        df = pd.DataFrame(index=sns)
        for z in ["DE"] + ZONES:
            b = zone.index[zone == z]
            lw = load.reindex(columns=b).fillna(0)
            df[f"p_{z}"] = (mp[b] * lw).sum(1) / lw.sum(1)
        de_b = zone.index[zone == "DE"]
        df["load"] = load.reindex(columns=de_b).fillna(0).sum(1)
        # dispatch
        g = n.generators
        gde = g.index[g.bus.isin(de_b)]
        gp = n.generators_t.p[gde]
        car = g.loc[gde, "carrier"].map(
            lambda c: "wind offshore" if c.startswith("offwind") else TECH.get(c, c)
        )
        disp = gp.T.groupby(car).sum().T
        s = n.storage_units
        sde = s.index[s.bus.isin(de_b)]
        sp = n.storage_units_t.p[sde].T.groupby(s.loc[sde, "carrier"].map(TECH)).sum().T
        disp = disp.add(sp, fill_value=0)
        for c in disp:
            df[f"m_{c}"] = disp[c]
        # net import of DE-LU
        imp = pd.Series(0.0, index=sns)
        for nm, l in n.links.iterrows():
            z0, z1 = zone[l.bus0], zone[l.bus1]
            if z0 == "DE" and z1 != "DE":
                imp -= n.links_t.p0[nm]
            elif z1 == "DE" and z0 != "DE":
                imp += n.links_t.p0[nm]
        for nm, l in n.lines.iterrows():
            z0, z1 = zone[l.bus0], zone[l.bus1]
            if z0 == "DE" and z1 != "DE":
                imp -= n.lines_t.p0[nm]
            elif z1 == "DE" and z0 != "DE":
                imp += n.lines_t.p0[nm]
        df["m_net import"] = imp
        # price setter: DE units with |mc - price| < 0.5 and not at a bound
        mc = n.get_switchable_as_dense("Generator", "marginal_cost")[gde]
        pmax = n.get_switchable_as_dense("Generator", "p_max_pu")[gde] * g.loc[gde, "p_nom"]
        pmin = n.get_switchable_as_dense("Generator", "p_min_pu")[gde] * g.loc[gde, "p_nom"]
        price = df.p_DE
        inner = (gp > pmin + 1) & (gp < pmax - 1)
        near = (mc.sub(price, axis=0).abs() < 0.5) & inner
        setter = []
        for t in sns:
            cand = near.columns[near.loc[t]]
            if len(cand):
                cs = car[cand]
                setter.append(cs.value_counts().index[0])
                continue
            diffs = {z: abs(df.at[t, f"p_{z}"] - price[t]) for z in ZONES}
            zmin = min(diffs, key=diffs.get)
            if diffs[zmin] < 0.5:
                setter.append(f"coupled {zmin}")
            elif sp.shape[1] and (n.storage_units_t.p[sde].loc[t].abs() > 1).any():
                setter.append("storage (water value)")
            else:
                setter.append("other")
        df["setter"] = setter
        # Is DE equal to some neighbour (model)?
        df = df.loc[idx]
        df["week"] = w
        df["price_model"] = pred.price_model.values
        df["price_obs"] = pred.price_observed.values
        o = pp.reindex(idx)
        for c, t in OBS.items():
            df[f"o_{t}"] = df.get(f"o_{t}", 0) + o[c].fillna(0)
        cb = cbet.reindex(idx)
        df["o_net import"] = (cb["sum"] - cb["Luxembourg"].fillna(0)) * 1e3
        df["o_load"] = o["Load"]
        for z in ZONES:
            df[f"po_{z}"] = prices_obs[z].reindex(idx).values
        out.append(df)
        del n
    res = pd.concat(out)
    res.index.name = "time_utc"
    res.to_csv(ROOT / "analysis/diag/price_diag_hourly.csv")
    print(res.shape)


if __name__ == "__main__":
    main()
