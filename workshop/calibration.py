# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT
"""
Calibration of the 2025 backcast, applied to every week and both variants.

Structure (workshop/MASTERPLAN.md, section 4.4): every lever is one function
`lever_<name>(n, variant, config)`, switched on in LEVERS and parametrised in
PARAMS. Levers run in the order of LEVER_ORDER. Input data lives in
data/backcast/inputs/ (not tracked by snakemake: run experiments with
analysis/run_experiment.py, which forces fresh solves).

Rules (MASTERPLAN 7): every number has a source or a physical reason in a
comment; no week- or date-specific special cases except true input data
(fuel prices, capacities, availabilities, temperature) looked up by the date
of the snapshots, so the same code holds for the test week.
"""

from pathlib import Path

import pandas as pd
import pypsa

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "data" / "backcast" / "inputs"
EXTERNAL = ROOT / "analysis" / "data" / "external"
TZ = "Europe/Berlin"

LEVERS = {
    "fuel_prices_by_date": True,  # B1
}

PARAMS = {
    # Reference prices already in the model's marginal costs
    # (resources/de-backcast-2025/costs_2025_processed.csv, config co2 74 EUR/t).
    "ref_fuel": {"CCGT": 42.9003, "OCGT": 42.9003, "coal": 7.8202},
    "ref_co2": 74.0,
    # Adders from the traded index to the price at the plant, EUR/MWh_th.
    # TODO(B2b/B1): source from data/backcast/inputs/thermal_parameters.csv.
    "gas_adder": 0.0,
    "coal_adder": 0.0,
}


# --------------------------------------------------------------------------
# helpers


def local_dates(n: pypsa.Network) -> pd.Index:
    """Local (Europe/Berlin) calendar date of each snapshot (snapshots are UTC)."""
    sns = pd.DatetimeIndex(n.snapshots)
    if sns.tz is None:
        sns = sns.tz_localize("UTC")
    return pd.Index(sns.tz_convert(TZ).normalize().tz_localize(None), name="date")


def gens(n: pypsa.Network, carriers, country: str | None = None) -> pd.Index:
    g = n.generators
    mask = g.carrier.isin([carriers] if isinstance(carriers, str) else carriers)
    if country is not None:
        mask &= g.bus.map(n.buses.country) == country
    return g.index[mask]


def set_mc_t(n: pypsa.Network, mc: pd.DataFrame) -> None:
    """Write time-varying marginal costs (snapshots x generators)."""
    mc = mc.set_axis(n.snapshots, axis=0)
    mct = n.generators_t.marginal_cost
    n.generators_t.marginal_cost = pd.concat(
        [mct.drop(columns=mc.columns, errors="ignore"), mc], axis=1
    )


# --------------------------------------------------------------------------
# levers


def lever_fuel_prices_by_date(n, variant, config):
    """
    B1: gas (TTF), hard coal (API2) and CO2 (EUA) prices per delivery day.

    Source: analysis/data/external/fuel/fuel_prices_by_delivery_day.csv, the
    last close on or before D-2, i.e. known before the day-ahead auction on
    D-1 (allowed input for any week). Marginal cost changes by
    (d_fuel + co2_intensity * d_co2) / efficiency against the reference prices
    in the model. Lignite, oil, waste: only CO2 changes here.
    """
    p = PARAMS
    fp = pd.read_csv(
        EXTERNAL / "fuel/fuel_prices_by_delivery_day.csv",
        index_col="delivery_day",
        parse_dates=True,
    )
    day = fp.reindex(local_dates(n), method="ffill")
    ci = n.carriers.co2_emissions
    d_fuel = {
        "CCGT": day.ttf_eur_mwh + p["gas_adder"] - p["ref_fuel"]["CCGT"],
        "OCGT": day.ttf_eur_mwh + p["gas_adder"] - p["ref_fuel"]["OCGT"],
        "coal": day.api2_eur_mwh_th + p["coal_adder"] - p["ref_fuel"]["coal"],
    }
    d_co2 = day.eua_eur_t - p["ref_co2"]
    idx = n.generators.index[n.generators.carrier.map(ci).fillna(0) > 0]
    g = n.generators.loc[idx]
    base = (
        n.generators_t.marginal_cost.reindex(index=n.snapshots, columns=idx)
        .fillna(g.marginal_cost)
    )
    cols = {}
    for name, row in g.iterrows():
        delta = d_co2.values * ci.get(row.carrier, 0.0)
        if row.carrier in d_fuel:
            delta = delta + d_fuel[row.carrier].values
        cols[name] = base[name].values + delta / row.efficiency
    set_mc_t(n, pd.DataFrame(cols))


LEVER_ORDER = [
    "fuel_prices_by_date",
]


def calibrate(n: pypsa.Network, variant: str, config: dict) -> None:
    """Apply all switched-on levers in order (see LEVERS, PARAMS)."""
    for name in LEVER_ORDER:
        if LEVERS.get(name):
            globals()[f"lever_{name}"](n, variant, config)
