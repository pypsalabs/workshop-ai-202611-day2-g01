"""
Fit the thermal supply curve of the 8 land neighbours (lever D4, neighbour_thermal).

Writes
  data/backcast/inputs/neighbour_thermal.csv          one row per efficiency block
  data/backcast/inputs/neighbour_thermal_monthly.csv  per country, carrier, month:
                                                      p_max_pu, p_min_pu (of the block p_nom)

Method (README_neighbour_thermal.md):
1. Units: powerplantmatching (resources/de-backcast-2025/powerplants.csv) per model
   bus, scaled to the model's p_nom of the generator at that bus. Efficiency =
   reported value, else the OPSD vintage regressions used for Germany
   (README_thermal.md), clipped to physical ranges.
2. Market capacity K per country-carrier: the 95 % quantile of observed hourly
   generation in hours "in the money" (zone price above the marginal cost of a
   low-efficiency unit that day), maximised over months, divided by the winter
   availability a_w (outages are never zero). K <= model p_nom. The difference
   (mothballed / reserve / not market-available capacity) is removed from the
   least efficient units first.
3. Blocks: remaining units grouped per generator into <= 3 efficiency blocks
   (country-wide capacity terciles of efficiency).
4. Monthly availability p_max_pu = (in-the-money 95 % quantile of month) / K for
   months with >= MIN_H in-the-money hours, else literature season value a_s(m)
   (DE values, README_thermal.md section 5). Nuclear (not FR) and biomass:
   monthly 99 % quantile / p_nom (always in the money). September = mean(Aug, Oct).
5. Must-run floor p_min_pu = monthly 5 % quantile / K (CHP, system services),
   only for PL coal/lignite/gas, NL gas, CZ lignite/gas, DK biomass, Sep interpolated.

Observed data: analysis/data/external/energy_charts/public_power_<cc>.csv and
price_<zone>.csv (test week not in the files; September rows dropped here).

    pixi run python -I analysis/fits/fit_neighbour_thermal.py
"""

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
EC = ROOT / "analysis/data/external/energy_charts"
INPUTS = ROOT / "data/backcast/inputs"
NET = Path("/home/coder/snap/pkg2_all/2025-10-13/solved_market.nc")

COUNTRIES = ["AT", "BE", "CH", "CZ", "DK", "FR", "NL", "PL"]
ZONES = {"AT": ["AT"], "BE": ["BE"], "CH": ["CH"], "CZ": ["CZ"], "DK": ["DK1", "DK2"],
         "FR": ["FR"], "NL": ["NL"], "PL": ["PL"]}  # fmt: skip
EC_COL = {"CCGT": "Fossil gas", "coal": "Fossil hard coal", "lignite": "Fossil brown coal / lignite",
          "oil": "Fossil oil", "nuclear": "Nuclear", "biomass": "Biomass"}  # fmt: skip
PPM_FUEL = {"CCGT": "Natural Gas", "coal": "Hard Coal", "lignite": "Lignite", "oil": "Oil"}
BLOCK_CARRIERS = ["CCGT", "coal", "lignite", "oil"]
# literature availability by season (DE values, README_thermal.md section 5; oil as OCGT)
SEASON = {12: "w", 1: "w", 2: "w", 11: "w", 3: "w", 4: "s", 10: "s"}
AVAIL = {"lignite": {"w": 0.90, "s": 0.85, "u": 0.78}, "coal": {"w": 0.90, "s": 0.85, "u": 0.80},
         "CCGT": {"w": 0.93, "s": 0.88, "u": 0.85}, "oil": {"w": 0.95, "s": 0.90, "u": 0.88}}  # fmt: skip
MIN_H = 20  # in-the-money hours needed to identify a month
MUST_RUN = {("PL", "coal"), ("PL", "lignite"), ("PL", "CCGT"), ("NL", "CCGT"),
            ("CZ", "lignite"), ("CZ", "CCGT"), ("DK", "biomass")}  # fmt: skip
# not in the market in 2025: no FR lignite in ENTSO-E installed capacity (Gardanne
# converted to biomass); Energy-Charts shows no FR lignite generation
REMOVE = {("FR", "lignite"): "no FR lignite in 2025 (ENTSO-E installed, Energy-Charts)"}
# ENTSO-E NL biomass is incomplete (co-firing in coal units not separated)
SKIP = {("NL", "biomass")}
# DK: the model has no links to NO, SE, GB, NL (Viking/COBRA), only to DE, so
# Danish thermal plants must cover what imports covered in reality; observed DK
# thermal output understates what the model needs (Oct week: 360 MWh shed in DK
# with observed-based limits). Keep model capacity, literature availability only.
LITERATURE_ONLY = {"DK"}
MONTHS = [m for m in range(1, 13) if m != 9]


def vintage_eff(carrier, year):
    """OPSD regressions (README_thermal.md): coal, lignite, CCGT; oil steam 0.33-0.38."""
    if np.isnan(year):
        year = {"CCGT": 1998, "coal": 1975, "lignite": 1975, "oil": 1975}[carrier]
    if carrier == "CCGT":
        return float(np.clip(-7.338 + 0.00394 * year, 0.40, 0.60))
    if carrier == "coal":
        return float(np.clip(-3.688 + 0.00206 * year, 0.33, 0.465))
    if carrier == "lignite":
        return float(np.clip(-4.041 + 0.00223 * year, 0.31, 0.43))
    return float(np.clip(0.33 + 0.001 * (year - 1970), 0.30, 0.38))


def threshold(carrier, fuel):
    """Daily marginal cost of a low-efficiency unit: hours above it are 'in the money'."""
    if carrier == "CCGT":
        return (fuel.ttf_eur_mwh + 1.0 + 0.198 * fuel.eua_eur_t) / 0.45 + 5.744
    if carrier == "coal":
        return (fuel.api2_eur_mwh_th + 1.6 + 0.3361 * fuel.eua_eur_t) / 0.36 + 4.1
    if carrier == "lignite":
        return (5.0 + 0.4069 * fuel.eua_eur_t) / 0.36 + 4.1  # mine-mouth 3-8 EUR/MWh_th
    return pd.Series(150.0, index=fuel.index)  # oil peakers / CHP


def main():
    import pypsa

    n = pypsa.Network(NET)
    g = n.generators.assign(country=n.generators.bus.map(n.buses.country))
    ppm = pd.read_csv(ROOT / "resources/de-backcast-2025/powerplants.csv", index_col=0)
    fuel = pd.read_csv(EC.parent / "fuel/fuel_prices_by_delivery_day.csv",
                       index_col=0, parse_dates=True)  # fmt: skip

    blocks, monthly = [], []
    for cc in COUNTRIES:
        obs = pd.read_csv(EC / f"public_power_{cc.lower()}.csv", index_col=0, parse_dates=True)
        price = pd.concat([pd.read_csv(EC / f"price_{z}.csv", index_col=0, parse_dates=True)
                           .price_eur_mwh for z in ZONES[cc]], axis=1).max(axis=1)  # fmt: skip
        obs = obs[obs.index.month != 9]
        loc = obs.index.tz_localize("UTC").tz_convert("Europe/Berlin")
        day = pd.DatetimeIndex(loc.normalize().tz_localize(None))
        month = obs.index.month
        for carrier in ["CCGT", "coal", "lignite", "oil", "nuclear", "biomass"]:
            if carrier == "nuclear" and cc == "FR":
                continue  # own lever D3
            gens = g.index[(g.country == cc) & (g.carrier == carrier)]
            p_nom = g.loc[gens, "p_nom"].sum()
            if p_nom < 1:
                continue
            col = EC_COL[carrier]
            if (cc, carrier) in REMOVE:
                monthly += [dict(country=cc, carrier=carrier, month=m, p_max_pu=0.0, p_min_pu=0.0,
                                 identified=False, source=REMOVE[(cc, carrier)]) for m in MONTHS]
                continue
            if col not in obs or (cc, carrier) in SKIP:
                continue  # no (reliable) observation: leave the model as it is
            gen = obs[col].fillna(0.0)
            row = dict(country=cc, carrier=carrier)

            if carrier in ("nuclear", "biomass"):
                q99 = gen.groupby(month).quantile(0.99)
                q05 = gen.groupby(month).quantile(0.05)
                ok = (carrier == "nuclear" or gen.max() >= 0.5 * p_nom) and cc not in LITERATURE_ONLY
                for m in MONTHS:
                    pmax = float(np.clip(q99[m] / p_nom, 0.0, 1.0)) if ok else 1.0
                    pmin = float(min(q05[m] / p_nom, pmax - 1e-3)) if (cc, carrier) in MUST_RUN else 0.0
                    monthly.append({**row, "month": m, "p_max_pu": pmax, "p_min_pu": max(pmin, 0.0),
                                    "identified": ok, "source": "q99 monthly / p_nom"})  # fmt: skip
                continue

            # --- thermal fleets with efficiency blocks
            thr = threshold(carrier, fuel).reindex(day, method="ffill").to_numpy()
            itm = price.reindex(obs.index).to_numpy() > thr
            gi = gen[itm]
            cnt = gi.groupby(month[itm]).size().reindex(MONTHS, fill_value=0)
            q95 = gi.groupby(month[itm]).quantile(0.95).reindex(MONTHS)
            ident = cnt >= MIN_H
            if cc in LITERATURE_ONLY:
                ident[:] = False
            a = AVAIL[carrier]
            if ident.any():
                # outages never zero: divide by the season's literature availability
                K = max(q95[m] / a[SEASON.get(m, "u")] for m in MONTHS if ident[m])
            else:
                K = gen.quantile(0.995) / a["w"]
            K = float(min(max(K, gen.max()), p_nom))
            if cc in LITERATURE_ONLY:
                K = float(p_nom)
            q05 = gen.groupby(month).quantile(0.05)

            # units of this country-carrier, per model generator
            units = []
            for name in gens:
                bus = g.at[name, "bus"]
                u = ppm[(ppm.bus == bus) & (ppm.Fueltype == PPM_FUEL[carrier])]
                if u.empty:
                    u = pd.DataFrame({"Capacity": [1.0], "Efficiency": [g.at[name, "efficiency"]],
                                      "DateIn": [np.nan]})  # fmt: skip
                eff = [e if (e == e and 0.25 < e < 0.65) else vintage_eff(carrier, y)
                       for e, y in zip(u.Efficiency, u.DateIn)]  # fmt: skip
                cap = u.Capacity.to_numpy() * g.at[name, "p_nom"] / u.Capacity.sum()
                units += [(name, bus, c, e) for c, e in zip(cap, eff)]
            un = pd.DataFrame(units, columns=["parent", "bus", "p_nom", "efficiency"])
            un = un.sort_values("efficiency", kind="stable").reset_index(drop=True)
            # remove capacity above K from the least efficient units (mothballed/reserve)
            cut = p_nom - K
            cum = un.p_nom.cumsum()
            removed = np.minimum(un.p_nom, np.maximum(0.0, cut - (cum - un.p_nom)))
            un["p_nom_market"] = un.p_nom - removed
            un["p_nom_removed"] = removed
            # efficiency terciles of the remaining capacity, country-wide
            live = un[un.p_nom_market > 1e-6]
            c = live.p_nom_market.cumsum() / live.p_nom_market.sum()
            un["block"] = 0
            un.loc[live.index, "block"] = np.minimum((c.to_numpy() - 1e-9) * 3 // 1, 2).astype(int)
            for (parent, b), grp in un.groupby(["parent", "block"]):
                pm = grp.p_nom_market.sum()
                eff_b = (np.average(grp.efficiency, weights=grp.p_nom_market) if pm > 0
                         else grp.efficiency.mean())  # fmt: skip
                blocks.append(dict(country=cc, carrier=carrier, parent=parent,
                                   bus=grp.bus.iloc[0], block=int(b),
                                   p_nom_model=grp.p_nom.sum(), p_nom_market=pm,
                                   efficiency=round(eff_b, 4),
                                   efficiency_model=g.at[parent, "efficiency"]))  # fmt: skip
            for m in MONTHS:
                lit = a[SEASON.get(m, "u")]
                pmax = float(np.clip(q95[m] / K, 0.05, 1.0)) if ident[m] else lit
                pmin = float(min(q05[m] / K, pmax - 1e-3)) if (cc, carrier) in MUST_RUN else 0.0
                monthly.append({**row, "month": m, "p_max_pu": pmax, "p_min_pu": max(pmin, 0.0),
                                "identified": bool(ident[m]), "itm_hours": int(cnt[m]),
                                "K_mw": K, "p_nom_model_mw": p_nom,
                                "source": "q95 in-the-money / K" if ident[m] else "literature season"})  # fmt: skip

    bl = pd.DataFrame(blocks)
    # merge blocks of one parent that carry no market capacity into the parent's block 0
    bl = bl.sort_values(["parent", "block"]).reset_index(drop=True)
    bl["generator"] = [p if b == 0 else f"{p} b{b}" for p, b in zip(bl.parent, bl.block)]
    first = bl.groupby("parent").block.transform("min")
    bl.loc[bl.block == first, "generator"] = bl.parent  # lowest block keeps the original name
    mo = pd.DataFrame(monthly)
    sep = (mo[mo.month.isin([8, 10])].groupby(["country", "carrier"])[["p_max_pu", "p_min_pu"]]
           .mean().reset_index().assign(month=9, source="mean(Aug, Oct)"))  # fmt: skip
    mo = pd.concat([mo, sep]).sort_values(["country", "carrier", "month"])
    cols = ["country", "carrier", "month", "p_max_pu", "p_min_pu", "source", "identified",
            "itm_hours", "K_mw", "p_nom_model_mw"]  # fmt: skip
    bl.round(3).to_csv(INPUTS / "neighbour_thermal.csv", index=False)
    mo[cols].round(3).to_csv(INPUTS / "neighbour_thermal_monthly.csv", index=False)

    summ = bl.groupby(["country", "carrier"]).apply(
        lambda d: pd.Series({"p_nom_model": d.p_nom_model.sum(), "K": d.p_nom_market.sum(),
                             "eff_min": d.efficiency[d.p_nom_market > 0].min(),
                             "eff_max": d.efficiency.max(),
                             "eff_model": d.efficiency_model.mean()}), include_groups=False)  # fmt: skip
    print(summ.round(3).to_string())
    print(mo.pivot_table(index=["country", "carrier"], columns="month", values="p_max_pu").round(2).to_string())
    print(mo.pivot_table(index=["country", "carrier"], columns="month", values="p_min_pu").round(2).to_string())


if __name__ == "__main__":
    main()
