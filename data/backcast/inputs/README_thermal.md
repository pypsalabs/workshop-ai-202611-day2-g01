# Thermal plant parameters for the DE 2025 backcast

Inputs for the merit-order levers B2, B2b, B3, B4, C1, C2 and C5 in
`workshop/MASTERPLAN.md`. This folder only holds data. Nothing in
`workshop/calibration.py` has been changed. Every number is either from a
public source (URL in the `source` column) or comes with a stated physical
reason.

| File | Content |
|---|---|
| `thermal_parameters.csv` | `parameter, carrier, value, unit, applies_to, source`: fuel costs and adders, efficiencies, minimum load, reserves, availability, monthly must-run floors |
| `thermal_units_de.csv` | one row per German thermal generator in `backcast_2025.nc` (lignite, coal, CCGT, OCGT, oil, biomass, waste), keyed by the model generator name. Columns: suggested market capacity, reserve capacity, efficiency and coal transport adder |

## Test-week rule

The sources are capacities and statuses (BNetzA Kraftwerksliste, BNetzA
Netzreserve report, operator press releases), fuel-cost components known
before the auction (gas storage levy, transport costs), literature values,
and Energy-Charts public net generation from
`analysis/data/external/energy_charts/public_power_de.csv`, which does not
contain 15 to 21 September. The rows for September in the monthly tables
therefore cover only 1–14 and 22–30 September. They are allowed, but if you
want to stay well clear of the test week, interpolate between August and
October instead.

## What is wrong in the model today

| | Model (`backcast_2025.nc`) | 2025 reality |
|---|---|---|
| Lignite | 15.0 GW, η 0.33–0.43 (mean 0.356), fuel 7.94 €/MWh_th, MC ≈ 112 | 14.7 GW in the market, η about 0.394 capacity-weighted, fuel ≈ 3 €/MWh_th |
| Hard coal | 15.3 GW, fuel 7.82 €/MWh_th, MC ≈ 89 | **8.6 GW in the market.** 6.7 GW sit in the Netzreserve and are not in the market. η 0.435 capacity-weighted for the market fleet |
| Gas | 35.5 GW, all in the market | about 4 GW is in Netzreserve, Kapazitätsreserve or is a bnBm (special grid asset), and 1.3 GW is temporarily closed |
| Oil | 3.6 GW at about 185 €/MWh | 1.65 GW in the market. The rest is reserve (0.8 GW Netzreserve, 0.3 GW bnBm) or emergency backup gensets (NEA) |
| Waste | 3.1 GW, η 0.21–0.38, MC ≈ 114 (peaker) | 1.9 GW, runs flat at 0.8–1.3 GW (must-run) |
| Biomass | 9.0 GW, MC ≈ 20 | output flat at 3.6–4.6 GW (EEG must-run) |

The model's coal capacity is wrong in two ways. powerplantmatching counts Mannheim
and Scholven twice (2,586 + 1,983 MW and 2,220 + 760 MW), so the adjust_fleet
scaling to 15.3 GW keeps the reserve plants (Bexbach, Weiher, Scholven,
Herne, Fenne, Zolling, Staudinger, Bergkamen). At the same time it is missing
Wilhelmshaven (726 MW, 2015) and uses η 0.34 for Datteln 4 (actual 0.45).

## 1. Lignite (B2, C2)

- **Fuel cost 3.0 €/MWh_th.** This is the TSOs'/BNetzA's own assumption for
  2025/26 (Netzreservebedarf 2025, Table 2). Sensitivity range 1.5–4. Opencast
  mining is almost all fixed cost, and only diesel, conveyor power and
  operating material are marginal.
- **Efficiency by block** (table below): BoA units (Neurath F/G, Niederaußem K,
  Boxberg R) 0.43–0.437; units from 1995–2000 (Schwarze Pumpe, Lippendorf,
  Boxberg Q, Schkopau) 0.40–0.42; 500/600 MW units from 1974–1985
  (Jänschwalde, Boxberg N/P, Weisweiler G/H, Niederaußem G/H) 0.35–0.36.
  Sources: OPSD `efficiency_data` (reported values), Wikipedia/RWE for
  Neurath. Where no reported value exists, the OPSD regression
  η = −4.041 + 0.00223·year is used (n = 33, 17.8 GW).
- **No Sicherheitsbereitschaft in 2025.** Jänschwalde E/F, Niederaußem E/F
  and Neurath C closed on 31 March 2024, and Weisweiler F on 1 January 2025.
  Jänschwalde A moves to standby only after 31 December 2025.
- **Minimum load.** A single unit has a minimum of 0.35–0.50 of nominal
  (Agora 2017), older units up to 0.60. For the whole fleet the observed
  hourly minimum in 2025 was 1.9–3.1 GW and the monthly 5 % quantile
  2.2–3.6 GW (higher in February and November). Suggested LP floor:
  `p_min_pu ≈ 0.18` of the market fleet (about 2.6 GW), 0.20 in winter and
  0.15 in summer. Alternatively, use linearised unit commitment with
  min_load 0.45.

## 2. Hard coal (B2b, B3)

- **Fuel = API2 (€/MWh_th, daily, `fuel_prices_by_delivery_day.csv`) +
  transport adder.** API2 is CIF ARA. The file converts it with 1 t =
  6000 kcal/kg NAR = 6.978 MWh_th. Moving the coal inland from ARA and
  unloading it costs 7–16 €/t at 2000 prices (Prognos for BNetzA) and about
  10 €/t in 2018 (low-water study), so about 1–2.5 €/MWh_th today. By site:
  coast/estuary 0.5, Lower Rhine/Ruhr 1.3, Upper Rhine/Main/Hannover 2.0,
  Neckar/Saar/Berlin/Bavaria 2.5. The **capacity-weighted average is 1.6
  €/MWh_th**, so at API2 11.5 the coal delivered to the plant costs about
  13.1 €/MWh_th.
- **Efficiency by vintage**, from the OPSD regression
  η = −3.688 + 0.00206·year (n = 32) and reported values: units from
  2013–2020 0.45–0.464 (Datteln 4 0.45, GKM 9 0.464, RDK 8, Lünen,
  Wilhelmshaven 0.46, Walsum 10 0.45), units from the 1990s 0.43–0.44
  (Rostock, Altbach 2), units from 1985–1993 about 0.40, units before 1975
  about 0.36.
- **Market fleet 2025: 8.5 GW in the block list, 8.62 GW per BNetzA** (which
  includes small CHP). Heilbronn 7 (778 MW) was in the market all of 2025 and
  moved to the Netzreserve on 1 March 2026 (EnBW). Walheim 2 closed during 2025.
- Minimum load of a single unit 0.25–0.40 (Agora). Most of the fleet's floor
  is heat-led CHP (section 6).

## 3. Gas (B3)

- **Fuel = TTF + 2.99 €/MWh (gas storage levy Jan–Jun 2025) or 2.89 (Jul–Dec
  2025) + about 1.0 network adder** (exit capacity, premium for short-term
  booking, balancing; range 0.5–2). Gas used for power generation is exempt
  from energy tax (§53 EnergieStG). The storage levy is a pass-through on
  every German exit point and was abolished on 1 January 2026.
- **Efficiency.** OPSD regression for CCGT ≥ 50 MW:
  η = −7.338 + 0.00394·year, clipped to 0.40–0.60 (n = 26). That gives 0.58
  for units from 2008–2016 (Irsching 4/5 0.60), 0.53 for 1995–2005 and 0.45
  for CHP/steam plants before 1990. Gas steam units from the 1970s run at
  0.36–0.41 and are almost all in reserve. OCGT: heavy-duty units before 1990
  0.30, 1990–2009 0.36, from 2010 0.38; engines and units < 50 MW 0.40
  (physical rationale). `thermal_units_de.csv` applies these to the gas
  plants that powerplantmatching placed at each bus, weighted by capacity. The
  CCGT mean drops from 0.521 to 0.504, which widens the spread of the gas
  supply curve. This affects the price shape, not only its level.

## 4. Reserves 2025, outside the market (C5)

| Reserve | Coal | Gas | Oil | Source |
|---|---|---|---|---|
| Netzreserve (§13b EnWG / KVBG) | 6.7 GW | 1.5 GW | 0.8 GW | BNetzA Kraftwerksliste status; BNetzA: 8,777 MW domestic reserve available in winter 2025/26 |
| Kapazitätsreserve (§13e) | – | 1.5 GW | – | Kraftwerksliste; runs until 30 Sep 2026 |
| Special grid assets (bnBm) | – | 1.0 GW (Biblis, Leipheim, Irsching 6) | 0.3 GW (Marbach 4) | Kraftwerksliste |
| Sicherheitsbereitschaft (lignite standby) | – | – | – | none in 2025 |
| Temporarily closed | – | 1.3 GW | 0.2 GW | Kraftwerksliste |

The units that the model contains are listed in `thermal_units_de.csv` in the
columns `p_nom_reserve_2025_mw` and `units_2025`. For gas and oil these
figures are scaled with the model's fleet factor. The model does not contain
the Kapazitätsreserve units Gersteinwerk and Thyrow.

## 5. Availability (C5)

- Literature: energy availability of German coal units 0.80–0.85 (VGB,
  36 lignite and 49 hard-coal units > 200 MW, 2005–2016) and of gas
  0.80–0.90. Unplanned non-usability: lignite 6.5 %, hard coal 6 % (TSO
  Leistungsbilanz). ENTSO-E/TSOs use 9 % for lignite and hard coal and 7 %
  for gas. Planned overhauls are concentrated in April to October.
- Suggested `p_max_pu`, seasonal:

| | Winter (Nov–Mar) | Apr, Oct | Summer (May–Sep) |
|---|---|---|---|
| Lignite | 0.90 | 0.85 | 0.78 |
| Hard coal | 0.90 | 0.85 | 0.80 |
| CCGT | 0.93 | 0.88 | 0.85 |
| OCGT | 0.95 | 0.90 | 0.88 |

- Check against the observed monthly maximum: lignite reached 12.9–13.7 GW in
  winter, which is 0.88–0.93 of 14.7 GW, and 9.8–11.1 GW in summer (0.67–0.75;
  this also reflects economics). Hard coal reached 7.3–8.5 GW in winter
  against 8.6 GW (0.85–0.99).
- Announced unavailability (EEX/ENTSO-E UMMs) would be better for a single
  week. This information was published before the auction and is allowed for
  any week, but it is not fetched here.

## 6. Must-run (B4, C1)

Observed public net generation in 2025, GW, by month: 5 % quantile (p05) and
mean. Energy-Charts; September without 15–21 Sep.

| Month | Lignite p05 | Coal p05 | Gas p05 | Biomass mean | Waste mean | Waste p05 | Oil p05 | Blast-furnace/coke gas mean |
|---|---|---|---|---|---|---|---|---|
| 1 | 3.50 | 1.75 | 3.85 | 4.46 | 0.87 | 0.54 | 0.36 | 0.43 |
| 2 | 7.23 | 2.68 | 4.82 | 4.55 | 0.97 | 0.59 | 0.11 | 0.49 |
| 3 | 3.98 | 1.32 | 2.52 | 4.34 | 0.98 | 0.63 | 0.33 | 0.43 |
| 4 | 3.14 | 0.60 | 1.54 | 4.16 | 1.01 | 0.66 | 0.09 | 0.53 |
| 5 | 2.62 | 0.31 | 1.18 | 3.97 | 1.09 | 0.94 | 0.24 | 0.49 |
| 6 | 2.42 | 0.30 | 0.98 | 3.83 | 0.98 | 0.79 | 0.27 | 0.42 |
| 7 | 3.58 | 0.40 | 1.10 | 3.64 | 0.90 | 0.77 | 0.28 | 0.44 |
| 8 | 2.73 | 0.18 | 1.01 | 3.78 | 0.87 | 0.77 | 0.24 | 0.48 |
| 9* | 3.46 | 0.28 | 1.42 | 3.93 | 0.82 | 0.65 | 0.11 | 0.48 |
| 10 | 2.20 | 0.53 | 1.60 | 4.12 | 1.30 | 1.14 | 0.07 | 0.50 |
| 11 | 4.94 | 1.28 | 3.91 | 4.28 | 1.26 | 0.76 | 0.11 | 0.49 |
| 12 | 3.42 | 1.59 | 4.83 | 4.42 | 1.20 | 1.07 | 0.11 | 0.52 |

- **Gas CHP (heat-led):** about 4–4.8 GW in winter and 1.0 GW in summer.
  As a function of the daily mean temperature T (°C), which is known for any
  week: `P_mr,gas ≈ 1.0 + 0.25·max(0, 15 − T)` GW (±1 GW; it slightly
  overshoots in March, April and October).
- **Hard-coal CHP:** `P_mr,coal ≈ 0.25 + 0.12·max(0, 15 − T)` GW, which gives
  1.6–2.7 GW in winter and 0.2–0.4 GW in summer.
- The p05 values are an upper bound for technical must-run. In a 5 %
  low-price hour some of that output was still economic. Hourly minima are
  roughly 0.3–1 GW lower (lignite 1.9–3.1, gas 0.8–3.4).
- **Biomass:** flat. Monthly mean 3.6–4.6 GW, i.e. 0.40–0.51 of the model's
  9.0 GW. Suggested `p_min_pu = p_max_pu = monthly mean / 9.0` (Sep ≈ 0.44,
  interpolated from Aug and Oct (3.95 GW)) and MC 0.
- **Waste:** 1.88 GW in the market (BNetzA) against 3.13 GW in the model.
  Output 0.8–1.3 GW. Suggested p_min ≈ 0.8 GW, p_max ≈ 1.3 GW, MC 0 (gate
  fees).
- Not in the model as a separate carrier: blast-furnace/coke-oven gas
  (Kuppelgas), about 0.45 GW flat, and oil refinery CHP, about 0.1–0.3 GW. Both
  are must-run.

## Resulting marginal costs

Reference prices: TTF 35 €/MWh, API2 11.5 €/MWh_th, EUA 70 €/t. Model CO2
factors (lignite 0.4069, coal 0.3361, gas 0.198 t/MWh_th) and VOM (coal and
lignite 4.1, CCGT 5.7, OCGT 6.0 €/MWh_el) are kept.

| Technology | Fuel €/MWh_th | η | MC €/MWh_el |
|---|---|---|---|
| Lignite BoA | 3.0 | 0.43 | **77** |
| Lignite 1995–2000 | 3.0 | 0.41 | **81** |
| Lignite 500 MW class | 3.0 | 0.355 | **93** (89 at 1.5 €, 96 at 4 €) |
| Coal 2013–2020 | 11.5 + 1.6 | 0.46 | **84** (81 coast, 86 Upper Rhine) |
| Coal 1990s | 13.1 | 0.43 | **89** |
| Coal 1985–1993 | 13.1 | 0.40 | **96** |
| Coal before 1975 | 13.1 | 0.36 | **106** |
| CCGT 2008–2016 | 35 + 2.89 + 1.0 | 0.58 | **97** |
| CCGT 1995–2005 | 38.9 | 0.53 | **105** |
| CCGT/CHP before 1990 | 38.9 | 0.45 | **123** |
| OCGT/engines | 38.9 | 0.40 / 0.36 / 0.30 | **138 / 153 / 182** |

Compare the model today: lignite ≈ 112–119, coal ≈ 89 (fuel 7.8). The new
merit order is lignite BoA, then new coal, then older lignite and
coal from the 1990s, then CCGT, then OCGT. It is steeper (77 → 182 instead of
89 → 148), and the coal block shrinks from 15.3 to 8.6 GW.

Not included: the heat credit of CHP units (it lowers their effective
electric MC and is better handled through the must-run floor) and
part-load efficiency losses (2–4 percentage points at minimum load). For a
derate, multiply η by about 0.97 for coal and lignite.

## Block list: lignite and hard coal, 2025

η sources: OP = operator/Wikipedia, OPSD = reported `efficiency_data`, REG =
OPSD vintage regression. The coal adder is in €/MWh_th.

| Block | Carrier | Model bus | MW net | Year | Status 2025 | η | η source | Coal adder |
|---|---|---|---|---|---|---|---|---|
| Neurath F (BoA 2) | lignite | DE0 25AC | 1060 | 2012 | market | 0.43 | OP |  |
| Neurath G (BoA 3) | lignite | DE0 25AC | 1060 | 2012 | market | 0.43 | OP |  |
| Weisweiler G | lignite | DE0 25AC | 663 | 1974 | market | 0.36 | OPSD |  |
| Weisweiler H | lignite | DE0 25AC | 656 | 1975 | market | 0.36 | OPSD |  |
| Weisweiler F | lignite | DE0 25AC | 321 | 1967 | closed 1 Jan 2025 | 0.33 | OPSD |  |
| Niederaußem K (BoA 1) | lignite | DE0 45AC | 944 | 2002 | market | 0.43 | OPSD |  |
| Niederaußem G | lignite | DE0 45AC | 628 | 1974 | market | 0.355 | REG |  |
| Niederaußem H | lignite | DE0 45AC | 648 | 1974 | market | 0.355 | REG |  |
| Berrenrath, Frechen, Goldenberg (CHP) | lignite | DE0 45AC | 217 | 1975 | market | 0.33 | REG |  |
| Merkenich 6 | lignite | DE0 45AC | 75 | 2010 | closed 2025 | 0.42 | OPSD |  |
| Jänschwalde A–D (4 × 500) | lignite | DE0 49AC | 2000 | 1981–85 | market | 0.36 | OPSD/OP |  |
| Boxberg N, P (2 × 500) | lignite | DE0 22AC | 1000 | 1979–80 | market | 0.35 | OPSD |  |
| Boxberg Q | lignite | DE0 22AC | 840 | 2000 | market | 0.423 | OPSD |  |
| Boxberg R | lignite | DE0 22AC | 630 | 2012 | market | 0.437 | OPSD |  |
| Schwarze Pumpe A, B (2 × 755) | lignite | DE0 22AC | 1510 | 1997–98 | market | 0.41 | OPSD |  |
| Lippendorf R, S (2 × 891) | lignite | DE0 74AC | 1782 | 1999–2000 | market | 0.41/0.42 | OPSD |  |
| Wählitz | lignite | DE0 74AC | 31 | 1994 | market | 0.385 | OPSD |  |
| Schkopau A, B (2 × 450) | lignite | DE0 28AC | 900 | 1995–96 | market | 0.40 | OPSD |  |
| Amsdorf (CHP) | lignite | DE0 28AC | 45 | 1960 | market | 0.33 | REG |  |
| Kassel (CHP) | lignite | DE0 63AC | 54 | 1989 | market | 0.37 | OPSD |  |
| Datteln 4 | coal | DE0 33AC | 1052 | 2020 | market | 0.455 | OP | 1.3 |
| GKM 9 | coal | DE0 2AC | 843 | 2015 | market | 0.464 | OP | 2.0 |
| GKM 6 | coal | DE0 2AC | 255 | 2005 | market | 0.40 | REG | 2.0 |
| RDK 8 | coal | DE0 32AC | 834 | 2014 | market | 0.46 | OPSD | 2.0 |
| Trianel Lünen | coal | DE0 84AC | 746 | 2013 | market | 0.46 | OPSD | 1.3 |
| Wilhelmshaven (Onyx) | coal | DE0 36AC | 726 | 2015 | market, **missing in model** | 0.46 | REG | 0.5 |
| Walsum 10 | coal | DE0 24AC | 725 | 2013 | market | 0.45 | OPSD | 1.3 |
| Rostock | coal | DE0 62AC | 514 | 1994 | market | 0.432 | OPSD | 0.5 |
| Heilbronn 7 | coal | DE0 19AC | 778 | 1985 | market (Netzreserve from 1 Mar 2026) | 0.40 | REG | 2.5 |
| Altbach/Deizisau HKW 2 | coal | DE0 96AC | 323 | 1997 | market | 0.44 | OPSD | 2.5 |
| Reuter West D, E; Moabit | coal | DE0 5AC | 653 | 1987–90 | market | 0.40 | OPSD/REG | 2.5 |
| Tiefstack | coal | DE0 3AC | 189 | 1993 | market | 0.41 | REG | 0.5 |
| Wedel 1+2 | coal | DE0 86AC | 253 | 1962 | market | 0.36 | OPSD | 0.5 |
| GKH 1+2 Hannover | coal | DE0 78AC | 272 | 1989 | market | 0.40 | REG | 2.0 |
| HKW West Frankfurt 2+3 | coal | DE0 15AC | 123 | 1990 | market | 0.395 | REG | 2.0 |
| Offenbach, Krefeld-Uerdingen, Leverkusen, Flensburg (CHP) | coal | 39/87/45/99AC | 155 | – | market | 0.33–0.40 | REG | 0.5–2.0 |
| Walheim 2 | coal | DE0 96AC | 148 | 1967 | closed 2025 | 0.36 | REG | 2.5 |
| GKM 7, GKM 8 | coal | DE0 2AC | 860 | 1982/93 | Netzreserve | – | | |
| RDK 7 | coal | DE0 32AC | 517 | 1985 | Netzreserve (KVBG) | – | | |
| Bergkamen A | coal | DE0 84AC | 720 | 1981 | Netzreserve | – | | |
| Altbach/Deizisau HKW 1 | coal | DE0 96AC | 433 | 1985 | Netzreserve | – | | |
| Heilbronn 5+6 | coal | DE0 19AC | 250 | 1965 | Netzreserve | – | | |
| Staudinger 5 | coal | DE0 39AC | 522 | 1992 | Netzreserve (KVBG) | – | | |
| Bexbach, Weiher 3 | coal | DE0 75AC | 1382 | 1976/83 | Netzreserve | – | | |
| Fenne MKV+HKV | coal | DE0 13AC | 390 | 1982/89 | Netzreserve | – | | |
| Scholven B+C, Herne 4 | coal | DE0 81AC | 1125 | 1968/89 | Netzreserve | – | | |
| Zolling 5 | coal | DE0 29AC | 472 | 1985 | Netzreserve (KVBG) | – | | |

Per model generator (lignite and coal, ≥ 40 MW). MW are real net MW, not
scaled. Gas, oil, biomass and waste rows are in the CSV.

| Generator | p_nom model | Market 2025 | Reserve 2025 | η model | η suggested | Coal adder |
|---|---|---|---|---|---|---|
| DE0 13AC coal | 468 | 0 | 390 | 0.356 | – | – |
| DE0 15AC coal | 93 | 123 | 0 | 0.396 | 0.395 | 2.0 |
| DE0 19AC coal | 773 | 778 | 250 | 0.448 | 0.40 | 2.5 |
| DE0 24AC coal | 823 | 725 | 0 | 0.424 | 0.45 | 1.3 |
| DE0 29AC coal | 355 | 0 | 472 | 0.453 | – | – |
| DE0 2AC coal | 3435 | 1098 | 860 | 0.381 | 0.449 | 2.0 |
| DE0 32AC coal | 1016 | 834 | 517 | 0.451 | 0.46 | 2.0 |
| DE0 33AC coal | 791 | 1052 | 0 | 0.34 | 0.455 | 1.3 |
| DE0 36AC coal (new) | 0 | 726 | 0 | – | 0.46 | 0.5 |
| DE0 39AC coal | 433 | 49 | 522 | 0.376 | 0.40 | 2.0 |
| DE0 3AC coal | 116 | 189 | 0 | 0.407 | 0.41 | 0.5 |
| DE0 5AC coal | 584 | 653 | 0 | 0.387 | 0.40 | 2.5 |
| DE0 62AC coal | 386 | 514 | 0 | 0.41 | 0.432 | 0.5 |
| DE0 75AC coal | 1039 | 0 | 1382 | 0.374 | – | – |
| DE0 78AC coal | 205 | 272 | 0 | 0.398 | 0.40 | 2.0 |
| DE0 81AC coal | 2567 | 0 | 1125 | 0.362 | – | – |
| DE0 84AC coal | 541 | 746 | 720 | 0.378 | 0.46 | 1.3 |
| DE0 86AC coal | 190 | 253 | 0 | 0.407 | 0.36 | 0.5 |
| DE0 87AC coal | 131 | 54 | 0 | 0.356 | 0.34 | 1.3 |
| DE0 96AC coal | 1157 | 323 | 433 | 0.401 | 0.44 | 2.5 |
| DE0 22AC lignite | 3069 | 3980 | 0 | 0.399 | 0.402 | |
| DE0 25AC lignite | 4764 | 3439 | 0 | 0.335 | 0.403 | |
| DE0 28AC lignite | 729 | 945 | 0 | 0.388 | 0.397 | |
| DE0 45AC lignite | 2649 | 2437 | 0 | 0.372 | 0.382 | |
| DE0 49AC lignite | 2313 | 2000 | 0 | 0.384 | 0.36 | |
| DE0 74AC lignite | 1398 | 1813 | 0 | 0.399 | 0.414 | |

## How it was built

1. German generators read from
   `resources/de-backcast-2025/networks/backcast_2025.nc`. Lignite, coal and
   oil are aggregated per bus, and their efficiency and marginal cost are
   static.
2. The 2025 status of each unit comes from the BNetzA Kraftwerksliste CSV
   (Datenstand 05.11.2026): units with `Jahr_Stilllegung` ≥ 2025 or none,
   grouped by `Kraftwerksstatus`. Statuses that changed after 2025 were
   corrected: Heilbronn 7 was in the market in 2025, Jänschwalde A was in the
   market until 31 December 2025. The Netzreserve units match the list of
   units dispatched in winter 2024/25 (BNetzA Netzreservebedarf 2025,
   Fig. 1). Market totals: BNetzA Systemanalyse 2025, Table 1.
3. Blocks were assigned to model buses through the powerplantmatching `bus`
   column, or through OPSD coordinates and the clustered
   `onshore_regions.geojson`.
4. Efficiency regressions are capacity-weighted (√MW) least squares of OPSD
   `efficiency_data` on the commissioning year, for units ≥ 50 MW.
5. The monthly statistics come from `public_power_de.csv` (UTC hours, test
   week absent).

## Caveats

- These values are structural (sourced, not fitted to the training weeks),
  so none of them is tuned to the observed price. The temperature formulas
  and the biomass/waste floors are fitted to all of 2025 without the test
  week, not to the training weeks.
- The `p_min_pu` floors and the must-run from §6 overlap (lignite and coal
  CHP are counted in both). Apply one of them, not both.
- Gas efficiencies per bus rest on the powerplantmatching commissioning
  dates, which for small CHP are sometimes the site's original date.
- Oil `p_nom_market_2025_mw` scales the non-reserve capacity pro rata to the
  1.65 GW market total. `oil_backup_genset_share` shows how much of each bus is
  combustion engines (mostly NEA).
