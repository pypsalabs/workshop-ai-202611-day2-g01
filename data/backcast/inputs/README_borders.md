# Borders, neighbours, French nuclear and hydro: inputs for levers D1, D2, D3 and C6

Built 2026-12-11. All times UTC unless noted. Nothing here uses observed outcomes of
the test week, 15 to 21 September 2025: no prices, flows, net positions, generation or
aggregates. Everything is either an ex-ante market parameter (Core flow-based domain,
NTC), a nameplate rating, or a REMIT notice in the version published before the auction.

Scripts: `analysis/build_inputs/build_border_limits.py`,
`analysis/build_inputs/build_fr_nuclear_availability.py`.

## Files

| File | Content |
|---|---|
| `border_limits.csv` | per border and direction: model capacity, market limit median/p10/p90 (2025), source, ratio model/median |
| `border_limits_monthly.csv` | the same per month (median, p10, p90), Core maxBEX and maxNetPos |
| `border_limits_hourly.csv.gz` | hourly 2025 Core maxBEX per direction (`A>B`, MW) and `maxNetPos_X`/`minNetPos_X` for DE, AT, BE, CZ, FR, NL, PL |
| `external_interconnectors.csv` | interconnectors from modelled zones to zones that are not modelled, with capacity, model bus and a suggested price representation |
| `fr_nuclear_availability_2025.csv` | hourly ex-ante available capacity of the French nuclear fleet (57 reactors, 62,990 MW) |
| `fr_nuclear_availability_2025_daily.csv` | the same as daily means (local days) |
| `hydro_storage_model.csv` | the model's reservoir hydro and PHS per country: p_nom, energy, inflow |

## D1: border limits

### Model capacity

From `resources/de-backcast-2025/networks/backcast_2025.nc`: AC lines `s_nom * s_max_pu`
(0.7 everywhere), DC links `p_nom`. LU is part of the DE_LU zone. In the clustered network
the bus `DK0 *` is DK1 (West) and `DK1 0AC` is DK2 (East). In the market run the
cross-border lines stay AC lines, so loop flows through the neighbours obey KVL. The
model therefore has no explicit "border capacity"; the sum of line ratings is an upper bound.

### Market limits

- **Core borders** (DE_LU with AT, BE, CZ, FR, NL, PL, plus AT-CZ, BE-FR, BE-NL, CZ-PL and
  Core borders to SI, HU, SK): JAO Publication Tool `maxExchanges` (maxBEX), hourly 2025
  (`analysis/data/external/jao/`). This is ex ante (computed from the final flow-based domain
  before the auction), so it may be used for every week, the test week included.
- **Non-Core borders**: Swiss borders from Swissgrid D-2 NTC XML files and the monthly
  forecast NTC PDFs. Only 2026 files are online, so they serve as a **proxy for 2025** (same
  method, grid hardly changed). DK1-DE comes from the EC decision AT.40461: TenneT guarantees
  at least 1300 MW per hour, and the maximum commercial capacity is 2500 MW in 2025 (Danish
  Energy Agency; 3500 MW from 2026). The 2000 MW median for DK1-DE is an **estimate**. The
  hourly day-ahead NTC is on the ENTSO-E Transparency Platform ("Forecasted transfer
  capacities day-ahead", ex ante, allowed). You need a free API token for it, which this
  workspace does not have. Nord Pool's capacity data could not be fetched (access was denied
  from here).

### Model vs market (MW, median 2025; p10-p90 in the CSV)

| Border | Model (both directions) | Market A>B | Market B>A |
|---|---|---|---|
| DE_LU-AT | 7007 | DE>AT 5397 | AT>DE 4859 |
| DE_LU-BE | 1688 (ALEGrO 1000 + BE-LU line) | DE>BE 5284 | BE>DE 4650 |
| DE_LU-CZ | 4755 | DE>CZ 3144 | CZ>DE 5265 |
| DE_LU-FR | 4731 | DE>FR 7124 | FR>DE 3255 |
| DE_LU-NL | 9509 | DE>NL 2766 | NL>DE 5361 |
| DE_LU-PL | 4880 | DE>PL 2764 | PL>DE 3993 |
| DE_LU-CH | 13951 | DE>CH ~800 (NTC) | CH>DE ~4000 (NTC) |
| DE_LU-DK1 | 5005 | ~2000 (1300-2500) | ~2000 (1300-2500) |
| DE_LU-DK2 | 600 (Kontek) | ~585 + KF CGS up to 400 | same |
| CH-FR | 7945 | CH>FR 1300 | FR>CH 3000 |
| AT-CH | 3066 | AT>CH ~700 | CH>AT ~1200 |
| **DE_LU total Core** | 32,570 (+CH, DK: 52,126) | maxNetPos export 14,357 (p10 11,701) | import 15,797 (p10 13,464) |

The model's interconnection of Germany is about 3x too large. The worst borders are CH
(14 GW against 0.8/4 GW NTC), NL (9.5 GW against 2.8 GW export) and DK1 (5 GW against about 2 GW).

### How maxBEX relates to the simultaneous limit

maxBEX is the largest exchange on one border when **all other exchanges are zero**. It is
not a capacity that can be used on all borders at once. In 2025 the sum of DE_LU's six
export maxBEX values is a median **1.9x** maxNetPos_DE, and for imports 1.75x. Core maxBEX
is also given for zone pairs that share no border (e.g. AT>BE, DE>HU); those values are only
commercial, so ignore them. Because maxBEX is commercial (zone to zone), the physical path of
a BE>DE exchange also runs through NL and FR. That is why BE>DE is 4.7 GW while the model
has only 1.7 GW on the direct lines.

### Proposal for the model (both variants, as in MASTERPLAN D1)

1. Replace the cross-border AC lines by **controllable links** per border. Use
   `p_nom = max(maxBEX)` and time series `p_max_pu(t) = maxBEX_A>B(t)/p_nom` and
   `p_min_pu(t) = -maxBEX_B>A(t)/p_nom`, from `border_limits_hourly.csv.gz`. This is an
   "NTC" approximation without loop flows. For non-Core borders use the NTC values above,
   constant or seasonal.
2. **Net position of DE_LU**: in the **market run** connect all DE_LU ends of the Core
   border links to a single hub bus "DE_LU core", and connect the hub to any DE bus (the
   zone is a copper plate) with one link: `p_max_pu(t) = maxNetPos_DE(t)/p_nom`,
   `p_min_pu(t) = minNetPos_DE(t)/p_nom`. That gives per-border limit <= maxBEX and sum <=
   maxNetPos, the standard "maxBEX + maxNetPos" box approximation of the flow-based domain.
   The same can be done for every modelled Core zone (AT, BE, CZ, FR, NL, PL). Their non-Core
   links (CH, DK, GB, ...) stay outside the hub.
3. **Grid run**: a hub would let exports leave Germany from one point and distort the
   internal flows. Two options. (a) Keep the border links at their original buses and scale
   them by `k(t) = min(1, maxNetPos_DE(t) / sum_b maxBEX_DE>b(t))`; this is a little too
   tight when only one border is used. (b) Better, if `solve_week` can pass results: fix the
   cross-border flows of the grid run to the market result (`p_set`). That is how
   redispatch works in reality: cross-border schedules stay, and only the internal dispatch
   changes.
4. All of this uses only ex-ante data and is valid for any week. It needs no tuning; the
   only choice is median vs hourly. Hourly is better because it is known before each auction.

## D2: zones that are not modelled

`external_interconnectors.csv` lists 25 links with capacity or NTC, the nearest model bus to
the landing point (in the right country), and the distance. Not modelled are 4.0 GW FR-GB,
2.0 GW NL/BE-GB, 1.4 GW DK1-GB, 3.8 GW to NO2, 2.9 GW to SE3/SE4, about 3.3 GW FR-ES,
about 6.7 GW to Italy, and Core borders to SI, HU, SK. Kriegers Flak CGS (DE-DK2, 400 MW) is
missing inside the model.

**Price representation without observed prices.** Each external zone becomes one bus with two
generators: a seller `p in [0, cap]` at `W + d` and a buyer `p in [-cap, 0]` at `W - d`
(d about 3 to 5 EUR/MWh for losses and spread), linked to the model bus by the cable
capacity. W is built from fuel and CO2 prices known at D-2 (allowed:
`analysis/data/external/fuel/fuel_prices_by_delivery_day.csv`), with
`SRMC_CCGT = TTF/0.55 + 0.367*EUA + 2`. For orientation, its monthly mean in 2025 was 116
(Jan), 95 (Jun), 88 (Sep) EUR/MWh.

| Zone | W (suggestion) | Reason |
|---|---|---|
| NO2 | k_season x SRMC_CCGT; k = 0.80 Dec-Mar, 0.75 Apr, 0.45 May-Jul (snow melt, spill risk), 0.65 Aug-Sep, 0.75 Oct-Nov | Reservoir hydro bids its water value, the expected value of the water in later hours, which the continental gas price sets via the cables |
| SE3/SE4 | like NO2 but k lower by 0.1 in summer (nuclear and wind surplus); for SE4 take d = 10 | hydro plus nuclear; SE4 is often a deficit area tied to DK2/DE |
| GB | `(TTF+1)/0.52 + 0.367*(UKA + carbon price support)`, UK carbon about 65-75 EUR/t in 2025 (UKA plus GBP 18/t CPS) | gas sets the GB price in most hours; GB wind is not in the model, so one step |
| IT_NORD | SRMC_CCGT(PSV, about TTF+2) + 5 | gas-set, structurally above DE |
| ES | 0.3 x SRMC_CCGT from 10 to 17 local time Apr-Sep, 0.6 in winter middays, otherwise SRMC_CCGT | solar-dominated middays, gas in the evening |
| SI/HU/SK | 0.8 x SRMC_CCGT off-peak, 1.05 x on-peak | nuclear base plus gas peak; they sit inside the Core domain, and maxNetPos AT/CZ/PL limits them |
| LT | SRMC_CCGT + 5 | gas-set, deficit |
| UA | leave out (import only, small) | |

The k factors are priors from the economics of hydro, not fits. If the group calibrates
them, use one common factor across all weeks of the tuning set, not per week. Nordic
forward prices before the auction would be ex ante too (MASTERPLAN 2.6), but the group has
to decide that; they are not used here.

## D3: French nuclear availability 2025

**Model now**: FR nuclear p_nom 65,690 MW (4 buses) and a static `p_max_pu` 0.715 from
`data/nuclear_p_max_pu.csv` (2024 copied to 2025; PyPSA-Eur conventional `p_max_pu`, one
number per country), so 46,968 MW all year. The real 2025 fleet is 57 reactors, 62,990 MW
(Flamanville 3 included, Fessenheim excluded).

**Source**: RTE Inside Information Platform (iip.cloud-rte-france.com), the pre-built
"Production unavailability" export for market participant EDF. It has all versions of every
REMIT notice with publication time. Downloaded 2026-12-11 by a POST to
`/api/iip/v1/indispo_prod/telecharger/prechargee`, the same request the "Download" button of
the site sends. The raw file stays outside the repository (`/tmp`).

**Method (ex ante)**: for delivery day D (Paris time), every notice is taken in its latest
version published **before D-1 12:00 Paris time** (gate closure of the day-ahead auction).
Later versions (prolongations, new forced outages) are dropped. Dismissed versions void a
notice, and overlapping notices per reactor take the minimum available capacity. Units with
no notice are at their installed capacity. Resolution is 5 minutes, written as hourly means.
`available_mw_exante_planned_only` counts only planned notices.

**Mixed source**: the export also has versions published after the auction, including for
the test week. They are read but removed by the publication-time filter before any number
is computed. No final ("ex-post") value of the test week was computed or looked at. The
ex-post check was done only for the training weeks.

| Week | Ex-ante available (mean) | Model now | p_max_pu on model p_nom |
|---|---|---|---|
| 6-12 Jan | 54,831 MW (final notices: 54,518) | 46,968 | 0.835 |
| 23-29 Jun | 41,600 MW (final notices: 40,363) | 46,968 | 0.633 |
| 15-21 Sep | 45,749 MW (ex ante only) | 46,968 | 0.696 |

Monthly means: Jan 54.7, Apr 42.1, May 40.2, Aug 44.1, Sep 46.8, Dec 54.6 GW. The model is
about 8 GW too low in winter and 5 GW too high in early summer.

**Use in `calibrate()`**: `n.generators_t.p_max_pu[fr_nuclear] = available_mw_exante(t) / 65690`
(the same value at all four FR buses; or rescale p_nom to 62,990 and use `p_max_pu_exante`).
Availability is an upper bound. EDF also modulates below it, and summer river-temperature
limits are in the notices when they were announced.

## C6: hydro storage in the model

`hydro_storage_model.csv` (marginal cost 0 everywhere, cyclic over the solved 9 days):

| Country | Reservoir p_nom (MW) | Energy (GWh) | Inflow 2025 (TWh) | Inflow Jan / Jun / Sep (GW) | PHS p_nom (MW) | PHS energy (GWh) |
|---|---|---|---|---|---|---|
| AT | 6,248 | 3,200 | 26.0 | 1.68 / 3.74 / 3.77 | 6,121 | 2,089 |
| CH | 9,670 | 7,326 | 23.7 | 1.66 / 4.46 / 4.36 | 4,371 | 328 |
| FR | 8,613 | 7,997 | 33.8 | 6.03 / 3.28 / 1.96 | 6,076 | 87 |
| DE | 402 | 300 | 1.8 | 0.37 / 0.14 / 0.13 | 7,362 | 138 |
| CZ | 621 | 1,500 | 1.7 | | 1,155 | 3 |
| PL | 164 | 1,600 | 1.0 | | 1,875 | 17 |
| BE / LU | 13 / - | | | | 1,308 / 1,294 | 6 / 8 |

Run-of-river (generators): FR 7.1, DE 4.0, CH 3.9, AT 2.4 GW.

Oddities: `CH0 1AC hydro` has 4.2 GW but max_hours 0.17, so it acts like run-of-river.
AT PHS has 425 h and 264 h (2.1 TWh; seasonal pumped storage counted as PHS). `DE0 65AC PHS`
has 1.9 GW x 54 h. DE PHS totals 7.4 GW, while MASTERPLAN C6 gives a reference of 9.9 GW.

**Problem**: with cost 0 and a cyclic 9-day window, each reservoir must release exactly its
inflow of the window, and the optimiser puts that inflow into the highest-price hours. That
flattens the price peaks, and it gets the season wrong. In summer the model releases the
whole snow-melt inflow, which real reservoirs store. In winter it releases only the inflow,
while real reservoirs draw down.

**Proposal (water value)**: for carrier `hydro` in AT, CH, FR (and the small ones):
- `cyclic_state_of_charge = False`, with initial state of charge about 50 % of energy. The
  energy limit then does not bind within 9 days; spill stays allowed.
- `marginal_cost = W_c(t) = k_season x SRMC_CCGT(t)` (fuel prices at D-2), with k = 0.95
  Dec-Feb, 0.90 Mar-Apr (low reservoirs before the melt), 0.50 May-Jul (melt, risk of spill),
  0.75 Aug-Sep (refilling for winter, Swiss winter reserve), 0.85 Oct-Nov.
- A must-run share for the summer: `p_min_pu` equal to about 30 % of the mean inflow divided
  by p_nom in May to September (residual and environmental flow, full reservoirs).

Reasoning: operators bid reservoir water at its opportunity cost, the price expected in the
hours where the water would otherwise be used. In the CWE system those hours are mostly set
by gas. That is why the opportunity cost is tied to SRMC_CCGT, and why it is lower when
spill threatens (melt) and higher when reservoirs are scarce (late winter). PHS keeps cost 0
and stays cyclic, since it is pure arbitrage.

A volume-based alternative: drop the cyclic constraint and set the end-of-window state of
charge to `initial - seasonal drawdown`. The drawdown comes from multi-year average
reservoir curves (BFE for CH, E-Control for AT, RTE for FR, years before 2025). Like the k
factors, set it once per season and do not fit it per week.

## Sources

- JAO Publication Tool, Core maxExchanges and maxNetPos 2025 (fetched by `analysis/fetch/fetch_jao.py`).
- Swissgrid NTC values: D-2 XML (e.g. `NTC-20261212.xml`, `NTC-20261201.xml`, `NTC-20260603.xml`), monthly forecast NTC Jan/Jun/Sep 2026 (`https://www.swissgrid.ch/en/home/customers/topics/congestion-mgmt/ntc.html`).
- European Commission, case AT.40461 DE/DK Interconnector, commitments decision (minimum 1300 MW, max commercial 2500 / 3500 MW).
- Danish Energy Agency (DK1-DE 2500 MW in 2025, 3500 MW from Q2 2026); netztransparenz.de CEP 70 % pages (DE-DK1 minimum share 62.3 % in 2025).
- RTE Inside Information Platform, Production unavailability, export for EDF (REMIT).
- Interconnector ratings: operators' published nameplate values (NordLink, Baltic Cable, Skagerrak, Konti-Skan, Viking Link, NorNed, BritNed, Nemo, IFA, IFA2, ElecLink, COBRAcable, Kontek, Kriegers Flak CGS, LitPol, SwePol). FR-ES, FR-IT, AT-IT NTCs are typical ranges; check them on the ENTSO-E Transparency Platform when a token is available.
