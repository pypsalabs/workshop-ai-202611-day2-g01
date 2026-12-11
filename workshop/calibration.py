# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT
"""
Calibration of the 2025 backcast, applied to every week and both variants.

Structure (workshop/MASTERPLAN.md, section 4.4): every lever is one function
`lever_<name>(n, variant, config)`, switched on in LEVERS and parametrised in
PARAMS. Levers run in the order of LEVER_ORDER; marginal costs of thermal
plants are computed once at the end (`thermal_costs`) from the reference
prices, the fuel adders set by the levers, the daily prices (B1) and the
efficiencies. Input data lives in data/backcast/inputs/ and
analysis/data/external/ (not tracked by snakemake: run experiments with
analysis/run_experiment.py, which forces fresh solves).

Rules (MASTERPLAN 7): every number has a source or a physical reason in a
comment; no week- or date-specific special cases except true input data
(fuel prices, capacities, availabilities, temperature) looked up by the date
of the snapshots, so the same code holds for the test week. Monthly values
fitted to measured data leave September out (interpolated from Aug and Oct).
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pypsa

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "data" / "backcast" / "inputs"
EXTERNAL = ROOT / "analysis" / "data" / "external"
TZ = "Europe/Berlin"

LEVERS = {
    "offshore_relocate": True,  # A2
    "res_capacity_by_date": True,  # A5
    "res_profiles": True,  # A1, A3
    "fr_nuclear": True,  # D3
    "border_limits": True,  # D1
    "thermal_units": True,  # B2, B2b, B3, reserve out of the market (C5)
    "thermal_availability": True,  # C5
    "must_run_biomass_waste": True,  # B4
    "fuel_prices_by_date": True,  # B1
    "line_rating": True,  # E1
    "chp_must_run": True,  # C1
    "res_bids": False,  # C3: no price change on tuning/screen sets (price floor 0 set by zero-cost units), 3.5x solve time
    "neighbour_thermal": True,  # D4
    "hydro_water_value": True,  # C6
    "phs_availability": True,  # C6b
}

LEVER_ORDER = [
    "offshore_relocate",
    "res_capacity_by_date",
    "res_profiles",
    "thermal_units",
    "thermal_availability",
    "neighbour_thermal",
    "must_run_biomass_waste",
    "fr_nuclear",
    "border_limits",
    "fuel_prices_by_date",
    "hydro_water_value",
    "phs_availability",
    "line_rating",
    "res_bids",
    "chp_must_run",
]

PARAMS = {
    # Reference prices already in the model's marginal costs
    # (resources/de-backcast-2025/costs_2025_processed.csv, config co2 74 EUR/t).
    "ref_fuel": {"CCGT": 42.9003, "OCGT": 42.9003, "coal": 7.8202, "lignite": 7.9423},
    "ref_co2": 74.0,
    # Variable O&M per carrier, EUR/MWh_el (same cost file); waste has its
    # fuel and O&M lumped into VOM there.
    "vom": {
        "CCGT": 5.744, "OCGT": 6.0111, "coal": 4.1005, "lignite": 4.1005,
        "oil": 8.0148, "waste": 35.9309,
    },
    # B2: lignite fuel at the mine-mouth marginal cost, EUR/MWh_th. BNetzA
    # grid-reserve study 2025/26 assumption, range 1.5-4
    # (data/backcast/inputs/thermal_parameters.csv, README_thermal.md).
    "lignite_fuel": 3.0,
    # B2b: gas at the plant = TTF + Gasspeicherumlage (2.99 EUR/MWh until
    # 30 Jun 2025, 2.89 after) + ~1.0 network/balancing (thermal_parameters.csv).
    "gas_network_adder": 1.0,
    "gas_storage_levy": {"2025-01-01": 2.99, "2025-07-01": 2.89},
    # B2b: hard coal = API2 + transport from ARA ports, per unit 0.5-2.5,
    # fleet mean 1.6 EUR/MWh_th (thermal_units_de.csv).
    "coal_transport_default": 1.6,
    # E1: usable share of the thermal rating of German AC lines in the grid
    # run. PyPSA-Eur default 0.7 approximates the n-1 margin; one global
    # value fitted on the whole tuning set (not per week).
    "s_max_pu_de": 0.6,
    # C1: carriers with a heat-led must-run floor (chp_must_run.csv); add
    # "lignite" for the C2 variant (floor not temperature driven, README_chp).
    "chp_carriers": ["CCGT", "coal", "lignite"],
    # C3: bid of non-controllable must-take wind/solar; -500 is the EPEX
    # harmonised minimum clearing price.
    "must_take_bid": -500.0,
}


# D4: apply the monthly must-run floors of neighbour_thermal_monthly.csv (PL coal,
# lignite, gas; CZ lignite, gas; NL gas; DK biomass: observed 5 % quantile, CHP and
# system services). Test: Jan week price MAE 19.7 -> 18.5 with floors, but DE net
# imports move away from observed (PL must-run exports); Oct week neutral.
PARAMS["neighbour_must_run"] = True

# C6: reference CCGT short-run cost G(d) = (TTF + 0.202 EUA) / 0.55 + 5.744
# EUR/MWh_el (0.202 t/MWh_th natural gas, eta 0.55 modern CCGT, VOM from the cost
# file); water value steps q_k * G(d) with q_k in hydro_water_value.csv (fitted on
# Energy-Charts reservoir output 2025 vs zone price, September excluded).
PARAMS["hydro_wv"] = {"ccgt_eff": 0.55, "gas_co2": 0.202, "ccgt_vom": 5.744}
# C6b: pumped storage available to the day-ahead market, share of p_nom
# (turbine, pump). Observed 99.5 % quantile of hourly PHS generation /
# consumption 2025 without September (Energy-Charts public_power_<cc>.csv)
# divided by the model's PHS p_nom; the rest is held for balancing reserves,
# outages, water/head limits. CH: no pump data, turbine value used; LU (Vianden,
# no data): DE values.
PARAMS["phs_availability"] = {
    "AT": (0.45, 0.33), "BE": (0.49, 0.50), "CH": (0.45, 0.45), "CZ": (0.64, 0.95),
    "DE": (0.80, 0.79), "FR": (0.71, 0.59), "PL": (0.47, 0.54), "LU": (0.80, 0.79),
}



# --------------------------------------------------------------------------
# helpers


def local_dates(n: pypsa.Network) -> pd.DatetimeIndex:
    """Local (Europe/Berlin) calendar date of each snapshot (snapshots are UTC)."""
    sns = pd.DatetimeIndex(n.snapshots)
    if sns.tz is None:
        sns = sns.tz_localize("UTC")
    return pd.DatetimeIndex(sns.tz_convert(TZ).normalize().tz_localize(None), name="date")


def de_gens(n: pypsa.Network, carriers) -> pd.Index:
    g = n.generators
    carriers = [carriers] if isinstance(carriers, str) else carriers
    return g.index[g.carrier.isin(carriers) & (g.bus.map(n.buses.country) == "DE")]


def monthly_no_september(values: dict) -> dict:
    """Monthly values with September replaced by the mean of Aug and Oct."""
    v = dict(values)
    v[9] = 0.5 * (v[8] + v[10])
    return v


def set_t(n: pypsa.Network, attr: str, df: pd.DataFrame) -> None:
    """Write a time-varying generator attribute (snapshots x generators)."""
    df = df.set_axis(n.snapshots, axis=0)
    cur = getattr(n.generators_t, attr)
    setattr(
        n.generators_t,
        attr,
        pd.concat([cur.drop(columns=df.columns, errors="ignore"), df], axis=1),
    )


# State shared between levers of one call of calibrate(); reset each call.
STATE: dict = {}


# --------------------------------------------------------------------------
# levers


def lever_offshore_relocate(n, variant, config):
    """
    A2: German offshore wind at its real grid connection points.

    PyPSA-Eur spreads the national offshore total by near-shore potential, so
    7.4 of 9.5 GW run on Baltic weather although ~1.8 GW of German offshore
    is in the Baltic. data/backcast/inputs/offshore_connection_points.csv lists
    the farms in service before 2025 with their onshore connection point
    (TenneT / 50Hertz project pages, Wikipedia "Offshore-HGÜ-Systeme"; see
    README_offshore.md). The model's German offshore total is kept and split
    by these shares; each connection bus uses the profile of the offshore
    region its farms lie in (column profile_region_bus).
    """
    cp = pd.read_csv(INPUTS / "offshore_connection_points.csv")
    cp = cp[cp.in_service_2025_weeks.astype(bool)]
    share = cp.groupby("model_bus").capacity_mw.sum() / cp.capacity_mw.sum()
    w = cp.groupby(["model_bus", "profile_region_bus"]).capacity_mw.sum()
    w = w / w.groupby(level=0).transform("sum")

    g = n.generators
    de = g.index[g.carrier.str.startswith("offwind") & (g.bus.map(n.buses.country) == "DE")]
    total = g.loc[de, "p_nom"].sum()
    pmax = n.generators_t.p_max_pu
    region_profile = {b: pmax[grp.index[0]] for b, grp in g.loc[de].groupby("bus")}
    template = g.loc[de].sort_values("p_nom").iloc[-1]
    n.remove("Generator", de)
    keep = ["carrier", "marginal_cost", "efficiency", "build_year", "lifetime"]
    attrs = {k: template[k] for k in keep if k in template}
    for bus, s in share.items():
        prof = sum(w.loc[bus][r] * region_profile[r] for r in w.loc[bus].index)
        n.add(
            "Generator", f"{bus} offwind-ac-relocated", bus=bus, p_nom=total * s,
            p_max_pu=prof.values, **attrs,
        )  # fmt: skip


def lever_thermal_units(n, variant, config):
    """
    B2/B2b/B3 and reserve: German thermal units as in the 2025 market.

    data/backcast/inputs/thermal_units_de.csv (README_thermal.md): per model
    generator the capacity in the market in 2025 (BNetzA Kraftwerksliste;
    Netzreserve, Kapazitaetsreserve, special grid plants and temporarily
    closed units removed, Mannheim double count fixed, Wilhelmshaven added),
    the efficiency by vintage (OPSD efficiency data, unit data for lignite
    and coal) and the coal transport adder per site.
    """
    u = pd.read_csv(INPUTS / "thermal_units_de.csv").set_index("generator")
    g = n.generators
    new = u.index.difference(g.index)
    for name in new:
        r = u.loc[name]
        if r.p_nom_market_2025_mw <= 0 or r.bus not in n.buses.index:
            continue
        ref = de_gens(n, r.carrier)
        tmpl = g.loc[ref].iloc[0]
        n.add(
            "Generator", name, bus=r.bus, carrier=r.carrier, p_nom=0.0,
            efficiency=tmpl.efficiency, marginal_cost=tmpl.marginal_cost,
        )  # fmt: skip
        STATE["eff0"][name] = tmpl.efficiency
        STATE["mc0"][name] = tmpl.marginal_cost
    g = n.generators
    idx = u.index.intersection(g.index)
    g.loc[idx, "p_nom"] = u.loc[idx, "p_nom_market_2025_mw"].values
    eff = u.loc[idx, "efficiency_suggested"].dropna()
    g.loc[eff.index, "efficiency"] = eff.values
    adder = u.loc[idx].query("carrier == 'coal'").coal_transport_adder_eur_mwh_th
    STATE["fuel_adder"].update(adder.fillna(PARAMS["coal_transport_default"]).to_dict())
    STATE["lignite_fuel"] = PARAMS["lignite_fuel"]
    STATE["gas_adder"] = True


def lever_thermal_availability(n, variant, config):
    """
    C5: planned and forced outages of German thermal plants by season.

    p_max_pu from thermal_parameters.csv (availability_p_max_pu): literature
    energy availability 0.80-0.85, unplanned outages 6-9 %, consistent with
    observed winter maxima (lignite 0.88-0.93 of capacity).
    """
    season = {12: "w", 1: "w", 2: "w", 11: "w", 3: "w", 4: "s", 10: "s"}
    avail = {
        "lignite": {"w": 0.90, "s": 0.85, "u": 0.78},
        "coal": {"w": 0.90, "s": 0.85, "u": 0.80},
        "CCGT": {"w": 0.93, "s": 0.88, "u": 0.85},
        "OCGT": {"w": 0.95, "s": 0.90, "u": 0.88},
    }
    months = local_dates(n).month
    cols = {}
    for c, v in avail.items():
        pu = np.array([v[season.get(m, "u")] for m in months])
        for name in de_gens(n, c):
            cols[name] = pu
    set_t(n, "p_max_pu", pd.DataFrame(cols))


def lever_must_run_biomass_waste(n, variant, config):
    """
    B4: biomass and waste as flat must-run at the measured monthly level.

    Biomass plants are paid a fixed EEG tariff or run heat-led and produce
    3.6-4.6 GW flat (Energy-Charts public net generation 2025, without
    September), not the model's 9 GW dispatched at 20 EUR/MWh. Waste
    incinerators run ~1 GW as must-run (waste must be burnt), not 3.1 GW at
    114 EUR/MWh. Monthly means from thermal_parameters.csv (must_run_mean);
    September interpolated from Aug and Oct.
    """
    p = pd.read_csv(INPUTS / "thermal_parameters.csv")
    p = p[p.parameter == "must_run_mean"].astype({"value": float})
    month = p.applies_to.str.extract(r"month (\d+)")[0].astype(int)
    months = local_dates(n).month
    for carrier in ["biomass", "waste"]:
        gw = monthly_no_september(
            dict(zip(month[p.carrier == carrier], p.value[p.carrier == carrier]))
        )
        idx = de_gens(n, carrier)
        cap = n.generators.loc[idx, "p_nom"].sum() / 1e3
        pu = np.array([min(gw[m] / cap, 1.0) for m in months])
        df = pd.DataFrame({name: pu for name in idx})
        set_t(n, "p_max_pu", df)
        set_t(n, "p_min_pu", df)


def lever_fuel_prices_by_date(n, variant, config):
    """
    B1: gas (TTF), hard coal (API2) and CO2 (EUA) prices per delivery day.

    Source: analysis/data/external/fuel/fuel_prices_by_delivery_day.csv, the
    last close on or before D-2, i.e. known before the day-ahead auction on
    D-1 (allowed input for any week). Used by thermal_costs().
    """
    fp = pd.read_csv(
        EXTERNAL / "fuel/fuel_prices_by_delivery_day.csv",
        index_col="delivery_day",
        parse_dates=True,
    )
    STATE["daily"] = fp.reindex(local_dates(n), method="ffill")

def bidding_zone(n, bus):
    """Bidding zone of a bus: DE and LU merged, DK split at the Great Belt (11 degE)."""
    c = n.buses.at[bus, "country"]
    if c in ("DE", "LU"):
        return "DE_LU"
    if c == "DK":
        return "DK2" if n.buses.at[bus, "x"] > 11.0 else "DK1"
    return c


def border_limit_series(n, a, b, hourly, static):
    """Trade limit a>b in MW per snapshot: hourly maxBEX (Core) or static NTC."""
    col = f"{a}>{b}"
    if col in hourly.columns:
        return hourly[col].values.astype(float)
    s = static[static.direction == col]
    if len(s):
        return np.full(len(n.snapshots), float(s.market_limit_median_mw.iloc[0]))
    return None


def lever_border_limits(n, variant, config):
    """
    D1: cross-border capacity at the trade limits of the day-ahead market.

    The model allows 70 % of the physical rating of every cross-border line,
    about 3x what the market could trade (e.g. DE-NL 9.5 GW vs. maxBEX
    2.8/5.4 GW, DE-CH 14 GW vs. NTC 0.8/4 GW). Every cross-border line and
    link is replaced by a link (transport model across borders, as in market
    coupling) whose limit per direction is the ex-ante trade limit:
    Core maxBEX per hour (JAO Publication Tool, ex ante), NTC for the other
    borders (data/backcast/inputs/border_limits*.csv, README_borders.md),
    never more than the physical capacity in the model. maxBEX are unilateral
    maxima; for Germany the exports (imports) to Core neighbours are scaled
    per hour so that their sum does not exceed maxNetPos (minNetPos).
    Same limits in both variants, so that the grid run cannot export its way
    out of congestion (MASTERPLAN D1).
    """
    hourly = pd.read_csv(INPUTS / "border_limits_hourly.csv.gz", index_col=0, parse_dates=True)
    sns = pd.DatetimeIndex(n.snapshots)
    hourly = hourly.reindex(sns.tz_localize(None) if sns.tz else sns, method="ffill")
    static = pd.read_csv(INPUTS / "border_limits.csv")
    core = ["AT", "BE", "CZ", "FR", "NL", "PL"]

    # simultaneous-exchange scaling of German Core borders
    exp = sum(hourly[f"DE_LU>{c}"] for c in core)
    imp = sum(hourly[f"{c}>DE_LU"] for c in core)
    f_exp = np.minimum(1.0, hourly["maxNetPos_DE"] / exp).values
    f_imp = np.minimum(1.0, -hourly["minNetPos_DE"] / imp).values

    def limit(a, b):
        lim = border_limit_series(n, a, b, hourly, static)
        if lim is None:
            return None
        if a == "DE_LU" and b in core:
            lim = lim * f_exp
        if b == "DE_LU" and a in core:
            lim = lim * f_imp
        return lim

    # collect cross-border branches with their physical capacity
    rows = []
    for name, l in n.lines.iterrows():
        za, zb = bidding_zone(n, l.bus0), bidding_zone(n, l.bus1)
        if za != zb:
            rows.append(("Line", name, l.bus0, l.bus1, za, zb, l.s_nom * l.s_max_pu))
    for name, l in n.links.iterrows():
        if l.carrier not in ("DC", ""):
            continue
        za, zb = bidding_zone(n, l.bus0), bidding_zone(n, l.bus1)
        if za != zb:
            rows.append(("Link", name, l.bus0, l.bus1, za, zb, l.p_nom * l.p_max_pu))
    br = pd.DataFrame(rows, columns=["comp", "name", "bus0", "bus1", "z0", "z1", "cap"])
    br["pair"] = [tuple(sorted(p)) for p in zip(br.z0, br.z1)]

    for pair, grp in br.groupby("pair"):
        a, b = pair
        ab, ba = limit(a, b), limit(b, a)
        if ab is None or ba is None:
            continue  # no market data: keep the physical branch
        phys = grp.cap.sum()
        ab, ba = np.minimum(ab, phys), np.minimum(ba, phys)
        for _, r in grp.iterrows():
            share = r.cap / phys
            fwd, bwd = (ab, ba) if (r.z0, r.z1) == (a, b) else (ba, ab)
            p_nom = max(share * max(fwd.max(), bwd.max()), 1.0)
            n.remove(r.comp, r["name"])
            n.add(
                "Link", f"{r['name']} border", bus0=r.bus0, bus1=r.bus1, carrier="DC",
                p_nom=p_nom, p_max_pu=share * fwd / p_nom, p_min_pu=-share * bwd / p_nom,
            )  # fmt: skip


def lever_fr_nuclear(n, variant, config):
    """
    D3: French nuclear availability of 2025 from REMIT notices, ex ante.

    The model copies 2024 (flat 0.715). data/backcast/inputs/
    fr_nuclear_availability_2025.csv: per hour the available capacity in the
    last version of each RTE unavailability notice published before the
    day-ahead auction (D-1 12:00 Paris), see README_borders.md.
    """
    fr = pd.read_csv(INPUTS / "fr_nuclear_availability_2025.csv", index_col=0, parse_dates=True)
    sns = pd.DatetimeIndex(n.snapshots)
    avail = fr.available_mw_exante.reindex(sns, method="ffill").values
    g = n.generators
    idx = g.index[(g.carrier == "nuclear") & (g.bus.map(n.buses.country) == "FR")]
    pu = np.clip(avail / g.loc[idx, "p_nom"].sum(), 0, 1)
    set_t(n, "p_max_pu", pd.DataFrame({name: pu for name in idx}))


def lever_res_capacity_by_date(n, variant, config):
    """
    A5: German solar, onshore and offshore capacity at the date of the week.

    The model uses the mean of end-2024 and end-2025 (solar 109.5 GW); solar
    grew by ~17 GW during 2025. data/backcast/inputs/capacity_by_date_de.csv
    (Energy-Charts installed capacity, MaStR based, end-of-month stock
    interpolated per day; README_res_fits.md). Scaled per carrier with the
    capacity at the middle of the solved window; spatial pattern kept.
    """
    cap = pd.read_csv(INPUTS / "capacity_by_date_de.csv", parse_dates=["date"])
    mid = local_dates(n)[len(n.snapshots) // 2]
    groups = {"solar": ["solar", "solar-hsat"], "onwind": ["onwind"],
              "offwind": ["offwind-ac", "offwind-dc", "offwind-float"]}
    g = n.generators
    for key, carriers in groups.items():
        row = cap[(cap.carrier == key) & (cap.date == mid)]
        if row.empty:
            continue
        idx = g.index[g.carrier.isin(carriers) & (g.bus.map(n.buses.country) == "DE")]
        total = g.loc[idx, "p_nom"].sum()
        if total > 0:
            g.loc[idx, "p_nom"] *= row.gw.iloc[0] * 1e3 / total


def lever_res_profiles(n, variant, config):
    """
    A1/A3: German wind and solar availability mapped to the measured fleet.

    Fleet capacity-factor curves fitted to measured public net generation
    plus TSO curtailment, 2025 without September, hours with price > 0
    (leave-one-month-out validated; data/backcast/inputs/README_res_fits.md):
    onshore flattens the peaks (model 0.8 -> 0.63); offshore on the A2
    profiles (wind_cf_mapping_offshore_a2.csv) brings CF 0.51 -> 0.35 (wakes,
    power curve of large clusters, cable losses). Solar: seasonal scale
    0.55 + 0.125 cos(2 pi (doy-172)/365.25) of the model profile (public
    feed-in: the model load excludes self-consumption; DSO-level losses).
    """
    import importlib.util

    spec = importlib.util.spec_from_file_location("am", ROOT / "analysis/fits/apply_mapping.py")
    am = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(am)
    m = am.load_wind_mapping(INPUTS / "wind_cf_mapping.csv")
    if LEVERS.get("offshore_relocate"):
        m.update(am.load_wind_mapping(INPUTS / "wind_cf_mapping_offshore_a2.csv"))
    m = {k: v for k, v in m.items() if k in ("onwind", "offwind")}
    g = n.generators
    de = g.bus.map(n.buses.country) == "DE"
    pmax = n.generators_t.p_max_pu
    wind = g.index[de & g.carrier.isin(["onwind", "offwind-ac", "offwind-dc", "offwind-float"])]
    wind = wind.intersection(pmax.columns)
    pmax[wind] = am.map_cf(pmax[wind], m, carriers=g.carrier[wind], p_nom=g.p_nom[wind])
    sp = pd.read_csv(INPUTS / "solar_mapping.csv", index_col="parameter")
    solar = g.index[de & g.carrier.isin(["solar", "solar-hsat"])].intersection(pmax.columns)
    local = pd.DatetimeIndex(local_dates(n))
    s = am.solar_scale(local, float(sp.at["a", "value"]), float(sp.at["b", "value"])).to_numpy()
    pmax[solar] = (pmax[solar] * s[:, None]).clip(0, 1)


def lever_line_rating(n, variant, config):
    """
    E1: n-1 security margin of German AC lines (grid run only).

    The model's lines are aggregated corridors; how much of their summed
    thermal rating the TSOs can use under n-1 is not known per line, so one
    global factor applies to all lines with both ends in Germany. The market
    run merges the German zone, so it is unaffected.
    """
    de = n.buses.country == "DE"
    idx = n.lines.index[n.lines.bus0.map(de) & n.lines.bus1.map(de)]
    n.lines.loc[idx, "s_max_pu"] = PARAMS["s_max_pu_de"]


def lever_res_bids(n, variant, config):
    """
    C3: bids of German wind and solar by remuneration segment.

    data/backcast/inputs/res_bid_segments.csv (README_res_bids.md): share of
    capacity and bid per segment, from the 2025 split of fixed EEG tariff,
    market premium with and without sec. 51 EEG, and other direct marketing
    (netztransparenz, Energy-Charts); bid = -(anzulegender Wert - market
    value) where the premium is paid in negative hours, ~0 where sec. 51
    removes it, market floor for the non-controllable fixed tariff. Each
    German generator is split into one copy per segment (same carrier,
    bus and availability), so the curtailment metric still counts all.
    PARAMS["must_take_bid"] replaces the -500 floor bid of must-take segments.
    """
    seg = pd.read_csv(INPUTS / "res_bid_segments.csv")
    seg.loc[seg.bid_eur_mwh <= -500, "bid_eur_mwh"] = PARAMS["must_take_bid"]
    groups = {"solar": ["solar", "solar-hsat"], "onwind": ["onwind"],
              "offwind": ["offwind-ac", "offwind-dc", "offwind-float",
                          "offwind-ac-relocated"]}  # fmt: skip
    pmax = n.generators_t.p_max_pu
    new_pmax = {}
    for key, carriers in groups.items():
        s = seg[seg.carrier == key].reset_index(drop=True)
        if s.empty:
            continue
        g = n.generators
        idx = g.index[(g.bus.map(n.buses.country) == "DE") & g.carrier.isin(carriers)]
        for name in idx:
            r = g.loc[name]
            for i, row in s.iterrows():
                if i == 0:
                    continue
                new = f"{name} {row.segment}"
                n.add(
                    "Generator", new, bus=r.bus, carrier=r.carrier,
                    p_nom=r.p_nom * row.share_of_capacity,
                    marginal_cost=row.bid_eur_mwh, efficiency=r.efficiency,
                )  # fmt: skip
                if name in pmax:
                    new_pmax[new] = pmax[name].values
                else:
                    n.generators.at[new, "p_max_pu"] = r.p_max_pu
            n.generators.at[name, "p_nom"] = r.p_nom * s.share_of_capacity.iloc[0]
            n.generators.at[name, "marginal_cost"] = s.bid_eur_mwh.iloc[0]
    if new_pmax:
        set_t(n, "p_max_pu", pd.DataFrame(new_pmax))


def lever_chp_must_run(n, variant, config):
    """
    C1: heat-led CHP must-run of German gas (CCGT) and hard-coal plants.

    Floor P_mr(T) = a + c * max(0, T0 - T) in GW, T = daily mean German
    temperature (ERA5 from the 2025 cutout, population weighted, a model
    input for any week: data/backcast/inputs/temperature_de_daily.csv).
    Parameters: 5 % quantile regression on hourly Energy-Charts generation
    2025 without September (data/backcast/inputs/chp_must_run.csv,
    README_chp.md; leave-one-month-out MAE 0.29 GW gas, 0.26 GW coal).
    OCGT are peakers, not CHP; lignite's floor is not temperature driven.
    Applied as p_min_pu on all German units of the carrier, after the other
    levers have set p_nom and p_max_pu.
    """
    par = pd.read_csv(INPUTS / "chp_must_run.csv").set_index("model_carrier")
    temp = pd.read_csv(INPUTS / "temperature_de_daily.csv", index_col="date", parse_dates=True)
    sns = pd.DatetimeIndex(n.snapshots)
    day = (sns.tz_convert("UTC").tz_localize(None) if sns.tz else sns).normalize()
    T = temp.T_daily_C.reindex(day, method="ffill").to_numpy()
    pmax = n.generators_t.p_max_pu
    for carrier in PARAMS["chp_carriers"]:
        p = par.loc[carrier]
        mr = (p.a_GW + p.c_GW_per_K * np.maximum(0.0, p.T0_C - T)) * 1e3
        idx = de_gens(n, carrier)
        cap = n.generators.loc[idx, "p_nom"].sum()
        if cap <= 0:
            continue
        pu = mr / cap
        cols = {}
        for name in idx:
            top = pmax[name].to_numpy() if name in pmax else np.full(len(sns), n.generators.at[name, "p_max_pu"])
            cols[name] = np.minimum(pu, top - 1e-3)
        set_t(n, "p_min_pu", pd.DataFrame(cols))


def lever_neighbour_thermal(n, variant, config):
    """
    D4: thermal fleets of the 8 land neighbours as a rising supply curve.

    The model gives every neighbour fleet its full ENTSO-E installed capacity,
    available all year, at one efficiency per carrier (e.g. NL 18.4 GW gas,
    FR 12.8 GW gas, PL 18.5 GW hard coal), so the neighbours' merit order never
    gets scarce. data/backcast/inputs/neighbour_thermal.csv (README_neighbour_
    thermal.md): per model generator up to 3 efficiency blocks (powerplantmatching
    units, reported efficiency or OPSD vintage regression), with the capacity
    above the observed market maximum (mothballed, reserve, not market-available;
    least efficient units first) removed: CCGT, coal, lignite, oil.
    neighbour_thermal_monthly.csv: p_max_pu per country, carrier and month =
    95 % quantile of observed output in hours in the money / market capacity
    (else literature seasonal availability as for DE), nuclear (not FR) and
    biomass the monthly 99 % quantile; p_min_pu = monthly 5 % quantile where
    there is a clear CHP/system must-run (PL, CZ, NL gas, DK biomass).
    DK keeps its capacity with literature availability only (the model lacks
    DK's links to NO/SE, so observed DK output understates what it must cover).
    Energy-Charts 2025 without September; September = mean(Aug, Oct).
    """
    bl = pd.read_csv(INPUTS / "neighbour_thermal.csv")
    mo = pd.read_csv(INPUTS / "neighbour_thermal_monthly.csv")
    g = n.generators
    bl = bl[bl.parent.isin(g.index)]
    for parent, grp in bl.groupby("parent"):
        tmpl = g.loc[parent]
        for _, r in grp.iterrows():
            if r.generator != parent:
                n.add(
                    "Generator", r.generator, bus=r.bus, carrier=r.carrier,
                    p_nom=r.p_nom_market, efficiency=r.efficiency,
                    marginal_cost=tmpl.marginal_cost,
                )  # fmt: skip
                STATE["eff0"][r.generator] = STATE["eff0"].get(parent, tmpl.efficiency)
                STATE["mc0"][r.generator] = STATE["mc0"].get(parent, tmpl.marginal_cost)
        own = grp[grp.generator == parent]
        if len(own):
            n.generators.at[parent, "p_nom"] = own.p_nom_market.iloc[0]
            n.generators.at[parent, "efficiency"] = own.efficiency.iloc[0]
        else:  # all of the parent's capacity sits in higher blocks
            n.generators.at[parent, "p_nom"] = 0.0

    g = n.generators
    country = g.bus.map(n.buses.country)
    months = local_dates(n).month
    pmax, pmin = {}, {}
    for (cc, carrier), rows in mo.groupby(["country", "carrier"]):
        if cc == "FR" and carrier == "nuclear":
            continue  # lever D3
        r = rows.set_index("month").reindex(months)
        idx = g.index[(country == cc) & (g.carrier == carrier)]
        for name in idx:
            pmax[name] = r.p_max_pu.to_numpy()
            if (r.p_min_pu > 0).any():
                pmin[name] = np.minimum(r.p_min_pu.to_numpy(), r.p_max_pu.to_numpy() - 1e-3).clip(0)
    set_t(n, "p_max_pu", pd.DataFrame(pmax))
    if pmin and PARAMS["neighbour_must_run"]:
        set_t(n, "p_min_pu", pd.DataFrame(pmin))


def lever_hydro_water_value(n, variant, config):
    """
    C6: reservoir hydro as a price-responsive supply curve instead of a free,
    cyclic storage that a perfect-foresight week LP spreads optimally over the peaks.

    Per country c with a fit (AT, CH, FR, CZ, PL, DE; hydro_water_value.csv),
    every StorageUnit of carrier 'hydro' is replaced by generators at its bus
    (share = p_nom of the unit / p_nom of the country):
    - '<su> base': must-run, p_min_pu = p_max_pu = base(t) / P_c, cost 0;
    - '<su> wv<k>', k = 1..5: p_max_pu = cap_k(t) / P_c, cost q_k * G(d).
    base(t), cap_k(t): monthly values of the fit (month of the local date).
    Energy follows the model's own inflow of the week, I_c (weather input):
    E_c = observed mean output of the months of the week. If I_c >= E_c, the
    surplus I_c - E_c is added to the must-run base (in the model, part of the
    run-of-river of e.g. AT sits in 'hydro'); else base and steps are scaled
    by I_c / E_c. base + steps are capped at P_c. Countries without a fit
    (BE) keep their storage unit.
    """
    p = PARAMS["hydro_wv"]
    wv = pd.read_csv(INPUTS / "hydro_water_value.csv")
    q = [float(x) for x in wv.q.iloc[0].split()]
    capcols = [f"cap{k + 1}_mw" for k in range(len(q))]

    daily = STATE.get("daily")
    if daily is None:
        fp = pd.read_csv(EXTERNAL / "fuel/fuel_prices_by_delivery_day.csv",
                         index_col="delivery_day", parse_dates=True)
        daily = fp.reindex(local_dates(n), method="ffill")
    G = (daily.ttf_eur_mwh.values + p["gas_co2"] * daily.eua_eur_t.values) / p["ccgt_eff"] + p["ccgt_vom"]
    month = local_dates(n).month

    su = n.storage_units.copy()
    su_c = su.bus.map(n.buses.country)
    inflow = n.storage_units_t.inflow
    pmax, pmin, mc, new, drop = {}, {}, {}, [], []
    for c, rows in wv.groupby("country"):
        idx = su.index[(su.carrier == "hydro") & (su_c == c)]
        if idx.empty:
            continue
        P = su.loc[idx, "p_nom"].sum()
        m = rows.set_index("month").reindex(month)  # per snapshot
        base = m.base_mw.values
        caps = m[capcols].values  # snapshots x K
        I = inflow.reindex(columns=idx).fillna(0).sum(axis=1).mean()
        E = m.obs_mean_mw.mean()
        if I >= E:
            base = base + (I - E)
        else:
            base, caps = base * I / E, caps * I / E
        base = np.minimum(base, P)
        room = np.maximum(P - base, 0)
        tot = caps.sum(axis=1)
        caps = caps * np.minimum(1, room / np.where(tot > 0, tot, 1))[:, None]
        for s in idx:
            name = f"{s} base"
            new.append((name, su.at[s, "bus"], su.at[s, "p_nom"], 0.0))
            pmax[name] = pmin[name] = base / P
            for k in range(len(q)):
                name = f"{s} wv{k + 1}"
                new.append((name, su.at[s, "bus"], su.at[s, "p_nom"], q[k] * G.mean()))
                pmax[name] = caps[:, k] / P
                mc[name] = q[k] * G
        drop.extend(idx)
    if not new:
        return
    n.remove("StorageUnit", drop)
    names = [x[0] for x in new]
    n.add("Generator", names, bus=[x[1] for x in new], p_nom=[x[2] for x in new],
          marginal_cost=[x[3] for x in new], carrier="hydro")
    set_t(n, "p_max_pu", pd.DataFrame(pmax))
    set_t(n, "p_min_pu", pd.DataFrame(pmin))
    set_t(n, "marginal_cost", pd.DataFrame(mc))


def lever_phs_availability(n, variant, config):
    """
    C6b: pumped storage capacity available to the day-ahead market.

    With full p_nom and cyclic state of charge, the ~29 GW of PHS in DE and its
    neighbours arbitrage every spread larger than 1/eta = 1/0.75 and clamp the
    price into a band max/min = 1.33 (Oct 2025 week: 88-117 EUR/MWh). Observed
    PHS output never exceeds 45-80 % of the model's p_nom (PARAMS); set
    p_max_pu / p_min_pu to these shares, same for every week.
    """
    su = n.storage_units
    c = su.bus.map(n.buses.country)
    for cc, (gen, pump) in PARAMS["phs_availability"].items():
        idx = su.index[(su.carrier == "PHS") & (c == cc)]
        n.storage_units.loc[idx, "p_max_pu"] = gen
        n.storage_units.loc[idx, "p_min_pu"] = -pump


def thermal_costs(n):
    """
    Marginal cost of every fossil generator, time-varying.

    fuel at plant = implied reference fuel price (from the model's static
    marginal cost and efficiency) + change of the index price (B1)
    + adders (B2b); mc = (fuel + co2_intensity * co2_price) / efficiency + VOM.
    """
    p = PARAMS
    ci = n.carriers.co2_emissions
    dates = local_dates(n)
    daily = STATE.get("daily")
    T = len(n.snapshots)
    co2 = daily.eua_eur_t.values if daily is not None else np.full(T, p["ref_co2"])
    levy = pd.Series(p["gas_storage_levy"])
    levy.index = pd.to_datetime(levy.index)
    gas_levy = levy.reindex(dates, method="ffill").values
    d_index = {
        "gas": (daily.ttf_eur_mwh.values - p["ref_fuel"]["CCGT"]) if daily is not None else 0.0,
        "coal": (daily.api2_eur_mwh_th.values - p["ref_fuel"]["coal"]) if daily is not None else 0.0,
    }
    g = n.generators
    idx = g.index[g.carrier.map(ci).fillna(0) > 0]
    cols = {}
    for name in idx:
        c = g.at[name, "carrier"]
        vom = p["vom"].get(c, 0.0)
        eff0 = STATE["eff0"].get(name, g.at[name, "efficiency"])
        mc0 = STATE["mc0"].get(name, g.at[name, "marginal_cost"])
        fuel = (mc0 - vom) * eff0 - ci[c] * p["ref_co2"]  # implied fuel price
        fuel = np.full(T, fuel)
        if c in ("CCGT", "OCGT"):
            fuel = fuel + d_index["gas"]
            if STATE.get("gas_adder") and g.at[name, "bus"] in n.buses.index[n.buses.country == "DE"]:
                fuel = fuel + gas_levy + p["gas_network_adder"]
        elif c == "coal":
            fuel = fuel + d_index["coal"] + STATE["fuel_adder"].get(name, 0.0)
        elif c == "lignite" and STATE.get("lignite_fuel") is not None:
            if n.buses.at[g.at[name, "bus"], "country"] == "DE":
                fuel = np.full(T, STATE["lignite_fuel"])
        cols[name] = (fuel + ci[c] * co2) / g.at[name, "efficiency"] + vom
    set_t(n, "marginal_cost", pd.DataFrame(cols))


def calibrate(n: pypsa.Network, variant: str, config: dict) -> None:
    """Apply all switched-on levers in order (see LEVERS, PARAMS)."""
    STATE.clear()
    STATE.update(
        eff0=n.generators.efficiency.to_dict(),
        mc0=n.generators.marginal_cost.to_dict(),
        fuel_adder={},
    )
    for name in LEVER_ORDER:
        if LEVERS.get(name):
            globals()[f"lever_{name}"](n, variant, config)
    thermal_costs(n)
