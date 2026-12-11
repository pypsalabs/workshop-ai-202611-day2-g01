"""
Lever C6 (ready to paste into workshop/calibration.py): water value of reservoir hydro.

Paste PARAMS["hydro_wv"] into PARAMS, the function into the levers section, add
"hydro_water_value": True to LEVERS and "hydro_water_value" to LEVER_ORDER after
"fuel_prices_by_date" (it reads STATE["daily"]; falls back to the fuel file).
Uses the helpers local_dates, INPUTS, EXTERNAL, STATE, set_t of calibration.py.
Data and method: data/backcast/inputs/README_hydro.md,
analysis/fits/fit_hydro_water_value.py.
"""

import numpy as np
import pandas as pd

# --- for standalone testing only; in calibration.py these already exist -------
from workshop.calibration import EXTERNAL, INPUTS, STATE, local_dates, set_t  # noqa: E402

PARAMS = {}
# ------------------------------------------------------------------------------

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
