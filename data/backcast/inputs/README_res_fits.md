# Wind and solar profile fits and capacity by date (levers A1, A3/A2-shape, A5)

Scripts in `analysis/fits/` (run from the repository root with `pixi run python -I ...`):
`extract_model_res.py`, `extract_solar_gens.py`, `redispatch_hourly.py` (caches in
`analysis/fits/cache/`), `capacity_by_date.py`, `fit_res_profiles.py`, `fit_solar_season.py`,
`check_apply_mapping.py`. All numbers below are in `analysis/fits/cache/fit_report.txt`;
the figure is `analysis/fits/figures/res_fits.png`.

**Data rule.** All of September 2025 is left out of every fit (the test week is in it). No test-week
outcome was fetched or used: the Energy-Charts files do not contain it (guard in `analysis/fetch/`).
Installed capacity is pre-auction information and is used for every date.

## Data and definitions

- Model: `resources/de-backcast-2025/networks/backcast_2025.nc`, German generators, p_nom already
  scaled to the annual-mean reference (solar 109.5 GW module/DC, onshore 65.9, offshore 9.5 GW).
  Fleet CF = sum(p_max_pu * p_nom) / sum(p_nom) per group.
- Measured: Energy-Charts public net generation (`public_power_de.csv`), divided by installed
  capacity at that hour (Energy-Charts monthly MaStR values, linear in time, see A5).
- Fit set: hours not in September, DE-LU price > 0, TSO renewable curtailment
  (netztransparenz redispatch, "Erneuerbar" + "reduzieren") < 200 MW: **4615 of 8040** hours.
  580 hours dropped for price <= 0, 2845 for curtailment.
- Timing: model snapshots and Energy-Charts both UTC, hour-start labels. Lag correlation peaks at
  0 h for onshore (r 0.952) and solar (r 0.986); the solar diurnal centroid of the model is 0 to 0.27 h
  later than measured (spring/summer), less than one step, no shift applied. Offshore peaks weakly at
  model shifted by -2 h (r 0.725 vs 0.712 on the fit set), consistent with half of the model capacity
  sitting at Baltic nodes that see weather later than the North Sea farms; fix by A2 (relocation), not
  by a time shift.

## A5: capacity by date (`capacity_by_date_de.csv`)

Energy-Charts monthly values are the stock at the end of the month (2024-12 and 2025-12 equal the
end-2024 / end-2025 values of `fleet_2025_reference.csv`), placed at the first instant of the next
month and interpolated linearly; daily rows for 2025. Columns `date, carrier, gw, scale_vs_model`
with `scale_vs_model = gw / model p_nom` (solar 109.5, onwind 65.9, offwind 9.5; empty for
`solar_ac`, `battery_power`, `battery_energy_gwh`, which the model does not have / does not use).

| date | solar DC | solar AC | onwind | offwind | battery GW / GWh |
|---|---|---|---|---|---|
| 2025-01-06 | 101.1 (x0.923) | 92.7 | 63.8 (x0.968) | 9.22 (x0.970) | 12.7 / 18.8 |
| 2025-06-24 | 108.4 (x0.990) | 99.2 | 65.4 | 9.22 | 14.7 / 21.8 |
| 2025-09-18 | 112.9 (x1.031) | 103.2 | 66.5 (x1.009) | 9.22 (x0.970) | 15.6 / 23.4 |

- **Model solar p_nom is module (DC) capacity** (BACKCAST.md "Solar is module capacity in both rows";
  reference = Energy-Charts "Solar DC"). Energy-Charts gives both DC and AC; fleet DC/AC = 1.093
  (AC = 0.915 of DC). Use `carrier == "solar"` (DC) for p_nom.
- Offshore: 9.215 GW all year until November (Dec 9.73); the model's 9.5 GW is 3 % too high in
  January to October.

## A3 / A2-shape: wind CF mapping (`wind_cf_mapping.csv`, variants in `wind_cf_mapping_variants.csv`)

Method: quantile mapping of model fleet CF to measured fleet CF on paired hours (monotone,
piecewise linear, about 55 breakpoints, (0,0) added, tail beyond the largest model value extended with
the slope of the top 5 %). Ties (offshore saturates at the wake factor 0.8855 in ~5 % of hours) are
mapped to the mean measured quantile of their band. Applied as a fleet-level ratio per hour to every
generator (`analysis/fits/apply_mapping.py: map_cf`), so the spatial pattern stays.

Two variants were fitted:

- `filtered` (as specified): measured CF on the fit set (price > 0, TSO curtailment < 200 MW).
- `plus_tso`: (measured + TSO renewable curtailment of that technology) on all hours with price > 0
  (7460 h). Offshore add-on = measures at plants named OWP/Offshore; onshore add-on = all other
  renewable measures (also contains PV and biomass clusters, so it is an upper bound for onshore).

Mapped CF at model CF 0.2 / 0.4 / 0.6 / 0.8 (model saturation point for offshore 0.8855):

| | filtered | plus_tso (recommended) |
|---|---|---|
| onshore | 0.207 / 0.350 / 0.439 / 0.518 | 0.224 / 0.397 / 0.512 / 0.626 (0.9 -> 0.70) |
| offshore | 0.126 / 0.254 / 0.413 / 0.613 | 0.126 / 0.260 / 0.428 / 0.604 (0.8855 -> 0.79) |

Fit quality on the fit set (hourly, GW):

| | raw model MAE / bias | filtered MAE | plus_tso MAE | pooled leave-one-month-out MAE raw -> filtered / plus_tso |
|---|---|---|---|---|
| onshore | 1.56 / -0.33 GW, r 0.939 | 1.22 (r 0.954) | 1.40 | 1.56 -> 1.25 / 1.42 |
| offshore | 1.36 / +1.01 GW (x1.48), r 0.713 | 0.93 | 0.92 | 1.36 -> 0.93 / 0.93 |

Leave-one-month-out (fit on 10 months, score the 11th; per-month lines shown for `filtered`) improves the MAE in 10 of 11 months for
onshore (worse only in July: 1.18 -> 1.26 GW) and in all 11 months for offshore; the bias stays within
+-0.6 GW except onshore January (+1.3 GW, the model's January wind is too strong for any static curve).

**Why `plus_tso` and not `filtered`, and the bias.** The measured series is output after curtailment
and after nothing else that matters for wind (self-consumption is nil: total and public wind are equal).
Selecting hours *without* TSO curtailment conditions on the observed outcome: windy hours in which
the real fleet ran high are the ones the TSOs curtailed, so they drop out and the top of the curve is
pulled down (onshore at model 0.8: 0.518 at < 200 MW, 0.544 at < 1000 MW, 0.595 without filter). The
energy check over all valid hours shows it: the filtered onshore curve gives 11.24 GW mean
availability, *less* than the 11.94 GW that was actually generated after curtailment (12.33 GW with
TSO curtailment added) - impossible for an availability. `plus_tso` gives 12.40 GW, i.e. just above
measured + TSO curtailment. It still misses DSO curtailment (not in the data; ~1/3 of grid curtailment
nationally) and is inflated by PV/biomass measures in the onshore add-on, so the true onshore curve is
probably at or slightly above `plus_tso` at the top. For offshore both variants coincide below 0.8;
`plus_tso` uses more windy hours (better top end) and offshore has no DSO curtailment, so it is close
to the true pre-curtailment availability (room left: +0.08 GW = 2.4 %, i.e. market curtailment at
negative prices, which is excluded by price > 0, and noise).

Caveats: the curves are fleet-level and fitted on the as-built spatial distribution. If offshore
capacity is moved between nodes (A2), the fleet CF changes and the offshore curve should be refitted
(rerun `extract_model_res.py` on the changed p_nom, then `fit_res_profiles.py`, a few minutes). Wind
measured CF uses MaStR capacity at that date; scale `p_nom` with A5 too, since the curve is a CF->CF map.

## A1: solar (`solar_mapping.csv`)

- **Self-consumption question settled:** the model's German load (`loads_t.p_set`, ENTSO-E) equals
  Energy-Charts public "Load" (mean 53.38 vs 53.40 GW, r = 0.999, identical in May-July at 03, 12 and
  19 UTC; slope of the difference vs solar 0.003). Energy-Charts' load including self-consumption is
  56.7 GW. So the model load is net of self-consumption, and solar must be on the same basis: public
  net feed-in (total solar incl. self-consumption is 1.28 x public). A self-consumption deduction is
  justified; fitting to public solar does it implicitly.
- The gap is a **pure scale**: measured public / model is 0.56-0.61 in every model-CF bin from 0.05
  to 0.8. An inverter cap never binds after scaling (fleet max 0.46 measured, 0.80 model; the fitted
  cap 0.80 and the MaStR AC/DC cap 0.915 give exactly the scale-only result). No physical cap
  recommended. Even against total solar (incl. self-consumption) the model is ~25 % too high (atlite
  default panel, all south-facing, no soiling/shading/snow).
- The scale is **seasonal**: public/model by month 0.47 (Jan), 0.49, 0.56, 0.63, 0.68, 0.71 (Jun),
  0.66, 0.63, (Sep left out), 0.58, 0.43, 0.35 (Dec); against total solar 0.59-0.87, i.e. part of it is
  the larger winter share of self-consumption, part low-sun-angle losses. Fitted shape
  `s(doy) = a + b cos(2 pi (doy - 172) / 365.25)`, **a = 0.551, b = 0.125** (0.426 at the winter
  solstice, 0.676 at the summer solstice; 0.558 in mid-September, interpolated from both sides).
- Fit quality (1814 daylight fit-set hours): raw MAE 9.38 GW (bias +9.0 GW, x1.69); constant scale
  0.583: MAE 2.28 GW; seasonal: MAE 1.61 GW, r 0.976. Pooled leave-one-month-out MAE: constant
  2.40 GW, seasonal **1.63 GW**; a and b move by < 0.01 between folds. Worst fold: October (seasonal
  bias -1.75 GW), December (+1.72 GW).
- Energy check (all valid hours): mapped availability 8.02 GW vs measured public 7.95 GW. Little room
  is left for curtailment, so the scale may be slightly low (the fit set lacks sunny summer middays
  with negative prices) or the public series, extrapolated by the TSOs, shows curtailment only partly.
  Consider a ~5 % higher `a` as a sensitivity; decide on the tuning set, not the two training weeks.

## Recommended usage in `calibrate()` (German generators only)

```python
import sys; sys.path.insert(0, "analysis/fits")
from apply_mapping import load_wind_mapping, map_cf, map_solar
# 1) A5: p_nom of solar (DC), onwind, offwind by the week's mid date from capacity_by_date_de.csv
# 2) wind: n.generators_t.p_max_pu[de_wind] = map_cf(p[de_wind], load_wind_mapping(".../wind_cf_mapping.csv"),
#                                                    carriers=n.generators.carrier, p_nom=n.generators.p_nom)
# 3) solar: n.generators_t.p_max_pu[de_solar] = map_solar(p[de_solar], a=0.5512, b=0.1252)
```

Order does not matter (all are CF maps, p_nom separate). `check_apply_mapping.py` confirms the
mapped fleet CF follows the curve within 0.005 (generator-level clipping at 1).
Effect on the training weeks (fleet CF): January onshore 0.456 -> 0.409, offshore 0.694 -> 0.554;
June solar mean CF 0.212 -> 0.143.

## Offshore curve after A2 (`wind_cf_mapping_offshore_a2.csv`)

`analysis/fits/fit_offshore_a2.py` applies `lever_offshore_relocate` from `workshop/calibration.py`
(5 connection-bus generators, 9.5 GW kept) to the year's German offshore profiles and refits the
recommended variant (measured + TSO offshore curtailment, price > 0, no September; 7460 hours).
Use this file **instead of** the offwind block of `wind_cf_mapping.csv` whenever A2 is on.

- Model fleet CF (valid hours) 0.476 before A2 -> 0.512 after A2 (North Sea profiles are windier);
  measured 0.318, measured + TSO curtailment 0.344; mapped 0.352 (3.26 GW vs 3.18 GW measured + TSO).
- Hourly correlation with measured (fit set) rises from 0.713 to 0.863; best lag now -1 h (0.872 vs 0.863 at 0).
- Curve: 0.1->0.055, 0.2->0.112, 0.3->0.166, 0.4->0.225, 0.5->0.283, 0.6->0.353, 0.7->0.440,
  0.8->0.554, 0.8855 (saturation)->0.795.
- Pooled leave-one-month-out MAE: raw A2 1.41 GW -> mapped 0.59 GW (old profiles + old curve: 0.93 GW);
  better in all 11 months, monthly bias within +-0.32 GW.
