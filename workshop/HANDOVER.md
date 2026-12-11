# Handover (latest session state)

Updated 2026-12-11 ~10:20. Read this first, then `workshop/MASTERPLAN.md` (plan, rules) and
`workshop/BACKCAST.md` (how the model runs). Overwrite this file at every handover.

## Goal

Backcast DE 2025: predict day-ahead price and TSO curtailment for the test week 15–21 Sep 2025.
Tune on 11 tuning weeks (`config/config.tuning.yaml`), holdout 2025-09-08 and 2025-09-22
(`data/backcast/observed_holdout/`, **do not open before the freeze**). Test-week observed
outcomes are banned (AGENTS.md); all fetch scripts use `analysis/fetch/guard.py`.

## Working setup

- User works alone; Claude is the partner. Subagents for research/fits are allowed;
  only **one** process runs snakemake. Don't `git pull --autostash` while a solve runs
  (it briefly resets `workshop/calibration.py`).
- Run an experiment: `pixi run python -I analysis/run_experiment.py <tag> --set tuning|screen|train --note "..."`
  (forces fresh solves, archives `analysis/experiments/<set>/<tag>.csv`, objective vs baseline,
  appends `analysis/experiments/log.csv`). Tuning set ≈ 10 min, screen (4 weeks) ≈ 4 min.
- Objective (MASTERPLAN 2.2): mean over weeks of 0.5·price_mae/base + 0.5·curt_mae/base, baseline = 1.0.

## State of `workshop/calibration.py`

Modular: `LEVERS` (switches), `LEVER_ORDER`, `PARAMS`; one function `lever_<name>` each;
`thermal_costs()` recomputes all fossil marginal costs at the end (implied reference fuel +
daily index change + adders, per-unit efficiency). All levers currently ON:

| Lever | Plan id | Data |
|---|---|---|
| offshore_relocate | A2 | `data/backcast/inputs/offshore_connection_points.csv` |
| res_capacity_by_date | A5 | `capacity_by_date_de.csv` |
| res_profiles | A1, A3 | `wind_cf_mapping.csv`, `wind_cf_mapping_offshore_a2.csv`, `solar_mapping.csv`, helper `analysis/fits/apply_mapping.py` |
| thermal_units | B2, B2b, B3, reserve out | `thermal_units_de.csv`, `thermal_parameters.csv` |
| thermal_availability | C5 | seasonal p_max_pu (in code, from thermal_parameters.csv) |
| must_run_biomass_waste | B4 | monthly means, Sep = mean(Aug, Oct) |
| fr_nuclear | D3 | `fr_nuclear_availability_2025.csv` (REMIT ex ante, last version before D-1 12:00) |
| border_limits | D1 | `border_limits_hourly.csv.gz` (maxBEX, netpos scaling), `border_limits.csv` (NTC); both variants |
| fuel_prices_by_date | B1 | `analysis/data/external/fuel/fuel_prices_by_delivery_day.csv` |

READMEs with sources: `data/backcast/inputs/README_*.md`, `analysis/data/external/README.md`.

## Experiment log (tuning set, 11 weeks)

| tag | price MAE | curt MAE | objective |
|---|---|---|---|
| baseline | 21.63 | 29.28 | 1.000 |
| B1_fuel_by_date | 20.24 | 28.50 | 0.964 |
| A2_B2_B3_B4_C5 (+B1) | 19.62 | 31.98 | 1.019 |
| pkg2_all (all levers above) | 20.55 | 13.57 | **0.790** |

Per week details: `analysis/experiments/tuning/*.csv`.

## Findings from pkg2_all → next steps (in this order)

1. **Load shedding** in Jan (755 MWh), Nov (506), Mar (120), Feb (170), market run. Since D1
   neighbours help less. Find where (DE or DK1/others?) and why (missing D2 external
   countries? border limits too tight for non-Core NTC estimates? CH 0.8 GW export?). Shedding
   at 4000 EUR/MWh wrecks price MAE in those hours.
2. **No negative prices** in the model (0 h vs. up to 41 h/week observed, Apr–Jun). Lever C3:
   negative bids of RES (fixed tariff ≈ must-take; market premium ≈ −(premium); §51: 0). Check
   the effect on curtailment (curtailment = grid − market).
3. **Winter curtailment too low** (Jan 102 vs 322 GWh, Nov 42 vs 196, Dec 80 vs 196). Candidates:
   E1 `s_max_pu` (global, fit on tuning set), onshore curve top (README_res_fits: DSO
   curtailment missing makes the top slightly low).
4. Price bias now mostly positive (+4 to +9) except Oct (−14). Check gas adders / CCGT
   efficiencies, C6 hydro water value, C1 CHP must-run (refit temperature formula **without
   September** first), D2 external countries (`external_interconnectors.csv`).
5. Ablation of the package on the screen set (switch one lever off at a time).

## Data basis (from the data session, commits e93ad57, 5645c0e)

- `analysis/data/external/` (sources, licences, checks in its README.md), made by
  `analysis/fetch/*.py`; `guard.py` blocks the test week (2025-09-14 22:00 to 2025-09-21 22:00 UTC)
  before every request and before writing. Energy-Charts prices (15 zones), generation DE + 9
  neighbours, trade/flows DE, day-ahead forecasts DE, installed capacity per month;
  netztransparenz redispatch 2025; fuel per delivery day (use only
  `fuel_prices_by_delivery_day.csv` in calibrate); JAO Core maxNetPos/maxBEX (whole year incl.
  test week, allowed: ex-ante trade limits).
- Observed files reproduce the organisers' method (training weeks to 0.000). Holdout 09-08:
  measures crossing into the test week were dropped; last hours may show slightly too little
  curtailment.
- Not available: ENTSO-E token (free registration) for announced plant outages, NTC DK–DE and
  CH–DE, storage levels; API answers 401 without token. Day-ahead forecasts of the test week
  would be allowed (pre-auction) but are deliberately not loaded — the user decides.
- Yahoo Finance data (TTF, API2) is for research/private use; front-month futures proxy spot.

## Open decisions for the user

- RTE REMIT raw export `/tmp/dl_rte/x/` (outside repo) also contains notice versions published
  after the auction for the test week; they are filtered out. Proposal: delete those rows/the
  raw file. Not done yet — waiting for the user.
- Questions to organisers: weighting of the two scores; EEX futures allowed?
- MASTERPLAN section 5 (two persons) is outdated; experiment log there not updated (use this file
  and `analysis/experiments/log.csv`).
