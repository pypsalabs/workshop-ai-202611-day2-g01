# Thermal supply curve of the neighbours (lever D4, `neighbour_thermal`)

Files: `neighbour_thermal.csv` (efficiency blocks, one row per generator),
`neighbour_thermal_monthly.csv` (p_max_pu, p_min_pu per country, carrier, month).
Fit: `analysis/fits/fit_neighbour_thermal.py`. Lever (ready to paste):
`analysis/fits/lever_neighbour_thermal.py`. Test: `analysis/fits/test_neighbour_thermal.py`.

## Problem

The model gives each neighbour fleet its full ENTSO-E installed capacity, available
all year, at one efficiency per carrier (CCGT 0.57, coal 0.356, lignite 0.33).
NL 18.4 GW gas, FR 12.8 GW, BE 8.2 GW, PL 18.5 GW hard coal all sit at nearly the
same marginal cost, so the neighbours never run short.

## Sources

- Model capacities: `backcast_2025.nc` / solved pkg2_all networks. They match the
  ENTSO-E 2025 installed capacity almost exactly (Energy-Charts `/installed_power`,
  `analysis/data/external/energy_charts/installed_power_<cc>_yearly.csv`, fetched by
  `analysis/build_inputs/fetch_installed_neighbours.py`; these are capacities, not outcomes).
- Units: powerplantmatching, `resources/de-backcast-2025/powerplants.csv` (bus, capacity,
  DateIn, a few reported efficiencies).
- Efficiency where none is reported: the OPSD vintage regressions used for DE
  (README_thermal.md). CCGT −7.338 + 0.00394·year (0.40–0.60), coal −3.688 + 0.00206·year,
  lignite −4.041 + 0.00223·year. Oil steam units 0.33–0.38.
- Observed output: Energy-Charts public net generation per country
  (`public_power_<cc>.csv`, ENTSO-E). Zone prices come from `price_<zone>.csv` and
  fuel/CO2 per delivery day from `fuel_prices_by_delivery_day.csv`. **All September
  rows are dropped. September values = mean(Aug, Oct).** The test week is not in the
  files (guard.py).
- Literature seasonal availability: DE values (README_thermal.md section 5: VGB,
  TSO Leistungsbilanz).

## Method

1. **Market capacity K** per country and carrier (CCGT, coal, lignite, oil). Take the
   hours "in the money", when the zone price is above the daily cost of a
   low-efficiency unit (gas η 0.45, coal η 0.36, lignite η 0.36 at 5 €/MWh_th, oil
   150 €/MWh). In those hours every available unit should run. K = max over months of
   the 95 % quantile of output in those hours, divided by the literature availability
   of that season (outages are never zero). K is at most p_nom. Capacity above K
   (mothballed, reserve or not market-available units) is removed from the
   **least efficient units first**.
2. **Blocks.** The remaining units of a country-carrier are split into capacity
   terciles by efficiency. Each model generator gets up to 3 blocks: `<gen>` (lowest
   block present) plus `<gen> b1`/`b2`.
3. **p_max_pu per month** = in-the-money 95 % quantile / K, for months with at least 20
   in-the-money hours. For other months it is the literature season value
   (winter/Apr+Oct/summer: CCGT 0.93/0.88/0.85, coal 0.90/0.85/0.80, lignite
   0.90/0.85/0.78, oil 0.95/0.90/0.88). Nuclear (not FR, which has lever D3) and
   biomass: the monthly 99 % quantile / p_nom.
4. **Must-run p_min_pu** = monthly 5 % quantile / K, only where there is clear CHP or
   system must-run: PL coal, lignite and gas, CZ lignite and gas, NL gas, DK biomass.
   Switch: `PARAMS["neighbour_must_run"]`.
5. Exceptions: **DK** keeps its capacity and uses literature availability only. The
   model has no NO/SE buses, so DK cannot import from the Nordics, and limits based on
   observed output led to 360 MWh of load shedding in DK in the October week. **FR
   lignite** (977 MW, Gardanne) is set to 0: there is no FR lignite in ENTSO-E 2025.
   **NL biomass** is untouched, because ENTSO-E NL biomass is incomplete (co-firing).
   **CH gas** (99 MW) and **AT oil** are untouched (no observed series).

## Result (K vs model p_nom, efficiency range of market blocks)

| | model GW | K GW | η blocks (model η) | notes |
|---|---|---|---|---|
| NL gas | 18.4 | 12.1 | 0.45–0.59 (0.34–0.57) | 6.3 GW old/steam units out; Jan p_max 0.93, summer 0.58–0.63 |
| FR gas | 12.8 | 8.7 | 0.56–0.60 (0.50–0.58) | Apr 0.31, Jun–Aug 0.44–0.55 |
| BE gas | 8.2 | 5.8 | 0.52–0.60 (0.57) | BE nuclear by month 1.0 → 0.69 in Dec (Doel 1/2, Tihange 1 closures) |
| AT gas | 4.6 | 3.6 | 0.55–0.59 (0.58) | summer 0.12–0.31 (CHP off, Mellach reserve) |
| PL coal | 18.5 | 13.0 | 0.37–0.47 (0.356) | winter 0.81–0.90, summer ~0.49; must-run 0.25–0.48 |
| PL lignite | 7.0 | 6.7 | 0.35–0.43 (0.33) | 0.70–0.90 |
| PL gas | 6.7 | 4.7 | 0.60 (0.57) | must-run 0.23–0.53 |
| CZ lignite | 7.1 | 5.5 | 0.34–0.37 (0.33) | 0.51–0.87 |
| FR coal | 1.4 | 0.7 | 0.40 | runs only Nov–Feb (0.05 otherwise) |
| FR oil | 3.0 | 1.4 | 0.35–0.38 | |
| CH nuclear | 3.1 | – | – | 0.96 Jan–Apr, 0.52–0.63 May–Dec (Gösgen outage) |

Higher efficiencies make the cheap fleets (PL coal/lignite, NL coal) cheaper. Removing
capacity and seasonal outages makes the expensive end scarcer.

## Test (pkg2_all solved market networks, lever applied, re-solved with HiGHS)

DE price, scored days only (observed_tuning). hi = hours in the top 10 % of observed prices.

| week | variant | MAE | bias | std (obs) | max (obs) | hi bias | DE net import GW (obs) |
|---|---|---|---|---|---|---|---|
| 10-13 | pkg2_all | 27.3 | −14.3 | 6.4 (54) | 114 (407) | −135 | 8.6 (4.0) |
| 10-13 | D4 | 25.8 | −12.2 | 8.0 | 120 | −128 | 6.8 |
| 10-13 | D4 no must-run | 25.9 | −10.8 | 8.0 | 121 | −127 | 5.1 |
| 01-06 | pkg2_all | 20.5 | +8.8 | 17.2 (39) | 116 (165) | −31 | 1.5 (−2.3) |
| 01-06 | D4 | 18.5 | +4.8 | 17.9 | 117 | −32 | 2.7 |
| 01-06 | D4 no must-run | 19.7 | +7.5 | 16.8 | 118 | −30 | 1.8 |

(Observed net import from Energy-Charts cbet_de, including NO/SE, which the model lacks.)
DK load shedding in Jan: 755 MWh in pkg2_all, 817 MWh with D4. This is the existing
missing-Nordic-links problem.

**The price stays flat.** In the October peak hour (DE 120 €/MWh), DE CCGT runs 14.4 of
19.9 GW available, DE OCGT (135–174) and oil are unused, PHS runs 9 of 29.6 GW and
hydro 14 of 25.7 GW. The neighbour fleets are no longer slack (NL gas and PL coal are
at their limit), but DE's own gas plus storage cap the price near the cost of the
dearest CCGT. Spikes to 165–407 need DE-side scarcity (gas availability, storage limits:
see lever C6/C6b phs_availability) or bid mark-ups above short-run cost.
