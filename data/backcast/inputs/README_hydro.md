# Reservoir hydro water value and pumped-storage availability (lever C6)

Files: `hydro_water_value.csv` (one row per country and month). Code:
`analysis/fits/fit_hydro_water_value.py` (fit), `analysis/fits/lever_hydro_water_value.py`
(`lever_hydro_water_value`, `lever_phs_availability`, ready to paste into
`workshop/calibration.py`). Model configuration before the lever: `hydro_storage_model.csv`.

## Problem

In the solved networks every reservoir (`StorageUnit` carrier `hydro`, AT 6.2 GW, CH 9.7,
FR 8.6, CZ, PL, DE, BE) has marginal cost 0, cyclic state of charge and its weekly
inflow as energy budget. The perfect-foresight week LP places this energy exactly in the
highest-price hours. Pumped storage (`PHS`, about 29 GW in DE and neighbours, efficiency
0.866 each way) arbitrages every spread larger than 1/0.75 at full `p_nom`.

## Sources

- Hourly reservoir and pumped-storage generation/consumption 2025 per country:
  Energy-Charts public net generation, `analysis/data/external/energy_charts/public_power_<cc>.csv`
  (column `Hydro water reservoir`, `Hydro pumped storage`, `Hydro pumped storage consumption`).
- Zone day-ahead prices: `price_<zone>.csv` (AT, CH, FR, CZ, PL, DE-LU), same folder.
- TTF and EUA per delivery day (known before the auction):
  `analysis/data/external/fuel/fuel_prices_by_delivery_day.csv`.
- **All of September is excluded from every fit**; September rows are the mean of Aug and Oct.

## Method: reservoir supply curve

Reference cost of a modern gas plant per delivery day,

    G(d) = (TTF_d + 0.202 * EUA_d) / 0.55 + 5.744   EUR/MWh_el

and the ratio r = zone price / G. Observed reservoir output per country:

    R(t) = base_m + sum_k cap_k,s * 1[ r(t) >= q_k ],   q = 0.9, 1.1, 1.25, 1.45, 1.75

base_m = 10 % quantile of R in month m plus a fitted intercept; cap_k,s >= 0 by
non-negative least squares, separately for winter (Oct-Mar) and summer (Apr-Aug).
Implied water value: most flexible capacity of AT, CH, CZ, PL, DE switches on at
1.1-1.75 G in winter (Oct 2025: G ~ 92 -> 100-160 EUR/MWh), lower in summer (0.9-1.25 G);
FR responds already from 0.9 G.

Leave-one-month-out validation (hourly MAE, MW; reference: flat monthly mean):

| country | LOMO MAE | flat MAE | LOMO corr | mean output |
|---|---|---|---|---|
| AT | 143 | 189 | 0.75 | 399 |
| CH | 759 | 1069 | 0.69 | 1914 |
| FR | 507 | 668 | 0.79 | 1653 |
| CZ | 60 | 89 | 0.63 | 83 |
| PL | 28 | 42 | 0.66 | 63 |
| DE | 86 | 106 | 0.62 | 148 |

## Use in the model (`lever_hydro_water_value`)

Each reservoir `StorageUnit` of a fitted country is replaced by generators at its bus
(share by p_nom): a must-run `base` (cost 0) and five steps with cost q_k * G(d).
Energy follows the model's own weekly inflow I_c (weather input, allowed for every
week): with E_c = observed mean output of the week's months, if I_c >= E_c the surplus
I_c - E_c is added to the must-run base (part of the model's 'hydro' is run-of-river in
the observed categories, e.g. AT: model inflow 2.6 GW in Oct, observed reservoir 0.34 GW);
otherwise base and steps are scaled by I_c / E_c. BE (12 MW, no data) keeps its storage unit.

## Pumped storage (`lever_phs_availability`, PARAMS `phs_availability`)

Observed 99.5 % quantile of hourly PHS generation / pumping (2025 without Sep) divided by
model p_nom: AT 0.45/0.33, BE 0.49/0.50, CH 0.45 (no pump data), CZ 0.64/0.95,
DE 0.80/0.79, FR 0.71/0.59, PL 0.47/0.54, LU = DE. Used as p_max_pu / -p_min_pu.
The rest of p_nom is reserves (FCR/aFRR), outages and head/water limits. Efficiency kept.

## Test (re-solve of pkg2_all market networks, DE price vs observed)

| week | variant | MAE | std model (obs) | high-price-hour bias |
|---|---|---|---|---|
| 2025-10-13 | pkg2_all | 27.3 | 6.4 (54.1) | -85.9 |
| 2025-10-13 | water value + PHS | 25.5 | 7.8 | -82.4 |
| 2025-01-06 | pkg2_all | 20.5 | 17.2 (39.5) | -24.2 |
| 2025-01-06 | water value only | 20.4 | 17.8 | -22.0 |
| 2025-01-06 | water value + PHS | 19.1 | 21.7 | -22.0 |

Hydro is not the main cause of the flat price: in Oct the merit order itself is flat
(DE CCGT 92-135, coal 87-123, lignite 85-111 EUR/MWh; NL 18 GW, FR 13 GW, AT 4.6 GW
CCGT at about 89 EUR/MWh, all fully available), so no scarcity arises. The water-value
steps only set the price once neighbours' thermal availability / supply steps create
scarcity.
