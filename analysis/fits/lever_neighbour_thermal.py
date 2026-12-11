"""
Lever D4 (ready to paste into workshop/calibration.py): thermal supply curve of the neighbours.

Paste the function into the levers section, add "neighbour_thermal": True to
LEVERS and "neighbour_thermal" to LEVER_ORDER right after "thermal_availability"
(before "fr_nuclear": FR nuclear keeps its own lever D3 and is not touched here).
Paste the PARAMS entry below into PARAMS. Uses the helpers local_dates, INPUTS, STATE, set_t of
calibration.py. Marginal costs: thermal_costs() picks up the new efficiencies;
new block generators get STATE["eff0"] / STATE["mc0"] of their parent, so their
implied fuel price is the parent's.
Data and method: data/backcast/inputs/README_neighbour_thermal.md,
analysis/fits/fit_neighbour_thermal.py.
"""

import numpy as np
import pandas as pd

# --- for standalone testing only; in calibration.py these already exist -------
from workshop.calibration import INPUTS, STATE, local_dates, set_t  # noqa: E402

PARAMS = {}
# ------------------------------------------------------------------------------

# D4: apply the monthly must-run floors of neighbour_thermal_monthly.csv (PL coal,
# lignite, gas; CZ lignite, gas; NL gas; DK biomass: observed 5 % quantile, CHP and
# system services). Test: Jan week price MAE 19.7 -> 18.5 with floors, but DE net
# imports move away from observed (PL must-run exports); Oct week neutral.
PARAMS["neighbour_must_run"] = True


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
