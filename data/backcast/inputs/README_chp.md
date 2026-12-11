# CHP must-run floor vs temperature (lever C1)

Files: `chp_must_run.csv` (parameters, fit quality), `temperature_de_daily.csv`
(daily mean German temperature, all of 2025). Code: `analysis/fits/temperature_de.py`,
`analysis/fits/fit_chp_must_run.py`. Figure: `analysis/fits/figures/chp_must_run.png`.
LOMO details: `analysis/fits/cache/chp_must_run_lomo.csv`.

## Sources

- Generation: Energy-Charts public net generation DE 2025, hourly
  (`analysis/data/external/energy_charts/public_power_de.csv`, columns `Fossil gas`,
  `Fossil hard coal`, `Fossil brown coal / lignite`); price `price_DE-LU.csv` for checks.
  **All of September is excluded from every fit.**
- Temperature: ERA5 2-m temperature (`temperature`) from the PyPSA-Eur cutout
  `/data/europe/raw/data/cutout/archive/v1.0/europe-2025-sarah3-era5.nc`, population-weighted
  (`resources/de-backcast-2025/pop_layout_total.nc`) over grid cells inside the German
  country shape, daily mean over UTC days. Weather is a model input, so it is allowed for
  every week including 15–21 Sep. `german_temperature_daily()` works for any date of 2025.

## Method

Per carrier, a linear quantile regression (τ = 0.05) on hourly generation with a hinge
in daily mean temperature T, T0 by grid search (8–22 °C, step 0.5):

    P_mr(T) [GW] = a + c * max(0, T0 - T)

| carrier (model) | a GW | c GW/K | T0 °C | floor at 0 °C | floor ≥ T0 |
|---|---|---|---|---|---|
| gas (CCGT) | 1.05 | 0.41 | 11.0 | 5.5 | 1.05 |
| hard coal (coal) | 0.25 | 0.12 | 13.0 | 1.8 | 0.25 |
| lignite (lignite) | 2.65 | 0.17 | 10.5 | 4.5 | 2.65 |

Mean floor in the weeks: Jan 6–12: gas 4.6, coal 1.5, lignite 4.1 GW. Jun 23–29 and
the test week (T 14–20 °C): gas 1.05, coal 0.25, lignite 2.65 GW, i.e. the summer floor.

## Fit quality (leave-one-month-out, 11 months)

Error = mean predicted floor in the held-out month minus the observed monthly 5 % quantile.

| carrier | MAE GW | bias GW | share of held-out hours below floor (min–max) |
|---|---|---|---|
| gas | 0.29 | −0.03 | 0.00–0.19 |
| hard coal | 0.26 | −0.14 | 0.00–0.29 |
| lignite | 0.99 | −0.35 | 0.00–0.24 |

Parameters are stable across folds (gas a 1.04–1.13, c 0.37–0.47, T0 10–11).
Gas and hard coal are well described by temperature (heat-led CHP). Lignite is not: its
floor is mostly fleet inflexibility/market behaviour (Feb p05 7.2 GW vs 3.7 predicted) and
belongs to lever C2; the temperature term for lignite is weak, use it only as an option.

## How to express it in PyPSA

German generators (buses with country DE) in the solved network
`/home/coder/snap/pkg2_all/2025-01-06/solved_market.nc`: CCGT 27.8 GW (96 gens), OCGT 5.1 GW,
coal 8.5 GW (26), lignite 14.7 GW (17); p_max_pu time-varying (0.9 for coal/lignite, OCGT 0.95).

    p_min_pu[t, g] = min(P_mr(carrier, T_day(t)) / sum(p_nom of DE gens of carrier), p_max_pu[t, g] - eps)

applied uniformly to every DE generator of that carrier (gas -> CCGT only; OCGT are peakers,
not CHP). Gas: 0.04 (summer) to 0.20 (0 °C) of 27.8 GW; coal: 0.03–0.21 of 8.5 GW.
If CCGT/coal p_nom is changed by other levers, divide by the final p_nom. p_min_pu without
unit commitment forces output at any price, so the floor is a hard must-run; the price in
those hours is then set by others (can go to 0/negative).

## Uncertainties

- The 5 % quantile is an upper bound for technical must-run: some of that output was still
  economic. Check in low-price hours (price < 20 EUR/MWh, n = 1023): gas lies below the
  floor in 28 % of them (median +0.15 GW above); but in cold low-price hours (T < 5 °C,
  only n = 56) gas is 0.7 GW below the floor in 89 % of hours. So in winter the hard floor
  may be ~0.7 GW (≈15 %) too high; a factor 0.85 on the temperature term is a defensible
  conservative variant. Coal: 18 %, lignite: 26 % of low-price hours below the floor.
- Energy-Charts "public net generation" excludes industrial own generation; blast-furnace
  gas (≈0.45 GW, flat) is a separate column and not included here.
- Daily T ignores wind chill, holidays and the weekly heat-demand pattern; one year of data,
  no September (the hinge region 11–13 °C is covered by Apr/May/Oct).
- Spatial distribution: uniform p_min_pu ignores where CHP plants sit; fine for price,
  less so for redispatch/curtailment.
