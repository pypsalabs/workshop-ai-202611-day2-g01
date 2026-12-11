# External data for the backcast (fetched 2026-12-11)

All series are UTC. **The test week, 15 to 21 September 2025 (local time),
i.e. 2025-09-14 22:00 to 2025-09-21 22:00 UTC, is not in any file of observed
outcomes.** The fetch scripts in `analysis/fetch/` refuse requests that touch
it (`guard.py`) and check the result again before writing. Do not add test-week
outcomes here by hand.

Rerun from the repository root, e.g.
`pixi run python -I analysis/fetch/fetch_energy_charts.py price`.

| Folder / file | Content | Source, licence | Test week |
|---|---|---|---|
| `energy_charts/price_<bzn>.csv` | day-ahead price, hourly mean, EUR/MWh; DE-LU, AT, BE, CH, CZ, DK1, DK2, FR, NL, PL, NO2, SE4, IT-North, HU, SI | api.energy-charts.info, Bundesnetzagentur / SMARD.de, CC BY 4.0 | excluded |
| `energy_charts/public_power_<cc>.csv` | public net generation per type, MW, hourly mean; de, at, be, ch, cz, dk, fr, nl, pl | Energy-Charts (Fraunhofer ISE) | excluded |
| `energy_charts/total_power_de.csv` | net generation incl. industrial self-supply, MW | Energy-Charts | excluded |
| `energy_charts/cbet_de.csv`, `cbpf_de.csv` | commercial exchanges / physical flows DE with each neighbour, GW, + = import | Energy-Charts | excluded |
| `energy_charts/forecast_de.csv` | day-ahead forecasts of solar, wind on/offshore, load, MW | Energy-Charts (TSO forecasts) | excluded (would be allowed as pre-auction information; fetch separately if the group decides to use it) |
| `energy_charts/installed_power_de_{monthly,yearly}.csv` | installed capacity, GW: biomass, wind on/offshore, solar DC and AC, batteries (GW and GWh) | Energy-Charts (MaStR based) | capacities are allowed |
| `netztransparenz/redispatch_2025.csv.gz` | all TSO redispatch measures 2025, as exported (`;`, decimal `,`, local time) | netztransparenz.de, "Download CSV" on the redispatch page | measures touching the test week dropped |
| `fuel/fuel_prices_trading_days.csv` | TTF front-month (EUR/MWh), API2 front-month (USD/t and EUR/MWh_th), EUR/USD, EUA (EUR/t) per trading day | Yahoo Finance (`TTF=F`, `MTF=F`, `EURUSD=X`); EUA: Instrat (already used by PyPSA-Eur) | allowed (fuel and CO2 prices) |
| `fuel/fuel_prices_by_delivery_day.csv` | the same per delivery day D = last close on or before D-2, i.e. known before the auction on D-1 | derived | **use this one in `calibrate()`** |
| `jao/maxNetPos_2025.csv.gz` | Core flow-based min/max net position per bidding zone, MW | JAO Publication Tool | ex-ante trade limits, allowed for every week, included |
| `jao/maxExchanges_2025.csv.gz` | Core maxBEX per border and direction, MW | JAO Publication Tool | ex-ante, included |

Observed files built from these (`analysis/fetch/build_observed_weeks.py`,
same method as `scripts/backcast/build_observed.py`; reproduces both training
weeks to 0.000):

- `data/backcast/observed_tuning/`: the two training weeks plus 9 more weeks
- `data/backcast/observed_holdout/`: 2025-09-08 and 2025-09-22. Do not open
  before the freeze (MASTERPLAN 7).

Checks done:

- TTF monthly means match the World Bank "Natural gas, Europe" within
  0.2 EUR/MWh; API2 is 0 to 13 % above World Bank South African coal.

Caveats:

- Measured generation is after curtailment (market and grid) and net of
  self-consumption; see MASTERPLAN A1 to A3 before fitting profiles to it.
- Front-month futures are a proxy for spot fuel prices (TTF day-ahead is not
  freely available).
- Yahoo Finance data is for personal/research use.
