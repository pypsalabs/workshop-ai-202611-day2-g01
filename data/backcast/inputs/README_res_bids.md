# Lever C3: bid structure of German wind and solar in 2025 (`res_bid_segments.csv`)

Why: the model has 0 hours with negative prices because every German wind and solar generator
bids 0. In 2025 (September left out) DE-LU had 516 negative hours, 15 to 41 per week in Apr to Jun.
The segments below hold for all of 2025. They come from the remuneration rules and the capacity
in each one, not from fitting to the tuning weeks. No September data was used.

## Segments (shares of each carrier's German capacity, mid-2025)

| carrier | segment | share | ~GW | bid EUR/MWh | basis |
|---|---|---|---|---|---|
| solar | fixed tariff / own use, must-take | 64 % | 69 | -500 | not in direct marketing (DV) |
| solar | market premium (MP), §51 does not bite | 10 % | 11 | -60 | AW 8-12 ct minus solar market value (MW) 2-3 ct |
| solar | MP, §51 bites (6/4/3 h, 15 min from 25.02.2025) | 18 % | 19 | -5 | premium lost in almost every negative hour |
| solar | other DV / PPA / post-EEG | 8 % | 9 | 0 | no support |
| onwind | fixed tariff, small turbines, Ausfallvergütung | 5 % | 3 | -500 | |
| onwind | MP 2005-2015 still on the initial tariff; 2016-20 turbines < 3 MW | 30 % | 20 | -30 | AW 8.5-9.4 ct minus MW 5-7 ct |
| onwind | MP tender plants and 2021+ plants (§51); pre-2016 on the base tariff | 47 % | 31 | -2 | premium about 0 or lost |
| onwind | other DV (Ü20, PPA) | 18 % | 12 | 0 | |
| offwind | MP, commissioned up to 2015 | 36 % | 3.3 | -100 | AW 15.4/19.4 ct minus MW about 6 ct |
| offwind | MP 2016+, 6 h rule | 34 % | 3.1 | -15 | expected value: premium kept in ~31 % of negative hours |
| offwind | other DV, zero subsidy / PPA | 30 % | 2.8 | 0 | |

Capacity basis: Energy-Charts installed power for June 2025 (`analysis/data/external/energy_charts/installed_power_de_monthly.csv`):
PV 108.6 GW DC, onshore 65.4 GW, offshore 9.2 GW. Capacity in the market premium model for June 2025
(netztransparenz, from Next Kraftwerke's table): PV 30.3 GW, onshore 50.2 GW, offshore 6.6 GW.
"Sonstige Direktvermarktung" (other direct marketing) is 26.7 GW in June 2025. It is not split by
technology for 2025, so I used the split from April 2026 (PV 34 %, onshore 44 %, offshore 15 %).
That split is a proxy. The splits inside the market premium model (by commissioning year,
the < 3 MW and < 400/500 kW exemptions, initial vs. base tariff) are my estimates from annual
additions (BNetzA, Fachagentur Wind und Solar). Each one is uncertain by about ±5 percentage points.

## Rules used

- **Fixed EEG tariff** (PV mostly ≤ 100 kW): the TSOs sell these volumes on the day-ahead market
  without a price limit (EEAV; the old §8 exception, limits between -350 and -150, appears to have
  been removed in 2021). Most of these plants have no remote control, so the volume is must-take.
  The Solarspitzengesetz (25.02.2025) pays no tariff for new plants at negative prices. New small
  plants without a smart meter are capped at 60 % feed-in, so they stay must-take.
- **Sliding market premium**: premium = AW minus the monthly technology market value. A rational
  bid is about -premium (BMWK monitoring 2024: marketers bid "slightly below the estimated
  premium").
- **§51 EEG**: no premium during negative blocks. The block length depends on when the plant was
  commissioned: from 2016 (EEG 2014/2017) 6 h; 2021-2022 4 h; 2023 to 24.02.2025 3 h in 2024-2025;
  from 25.02.2025 every negative quarter hour. Exempt are wind < 3 MW (EEG 2014/2017), plants
  < 500 kW (from 2016, before 2023) and < 400 kW (from 2023), and all plants commissioned before 2016.
  In 2025 (without September), 69/91/97 % of the negative hours were in blocks of at least
  6/4/3 h, so for 2021+ plants the premium is almost always lost and the bid is about 0.
- **Other direct marketing / PPA**: no support, so these plants bid 0 or a little above.

## Checks against observations (2025 without September, `analysis/build_inputs/analyse_negative_*.py`)

- 516 negative hours: 14 in Jan, 30 Mar, 75 Apr, 129 May, 141 Jun, 12 Jul, 64 Aug, 51 Oct. Quantiles:
  median -2.0, 25 % -9.3, 10 % -30.9, 5 % -52, 1 % -118, minimum -250.3. 338 of 516 hours lie between
  -5 and 0. This points to a broad merit-order step near 0 (§51 plants and other direct marketing)
  and a thin tail made of premium plants.
- Observed supply curve, actual feed-in / TSO day-ahead forecast, normalised to the ratio at
  price ≥ 20:
  - offshore: 0.97 (0..5), 0.82-0.90 (-5..0), 0.67 (-10..-5), 0.54 (-20..-10), 0.36 (-50..-30),
    0.28 (-100..-50), 0.20 (< -100). This matches the three offshore segments (30 % at 0, 34 % at
    -15, 36 % at -100) closely. Offshore output is fully metered, so this is the cleanest check of
    the remuneration logic.
  - onshore: 0.96 (0..5), 0.89-0.91 (-20..0), 0.78 (-50..-30), 0.65 (-100..-50), 0.39 (< -100, n=11).
  - solar: 0.98-1.01 at every negative price level. Within a month, negative-price midday hours are
    2-6 % below non-negative ones, about 1-2 GW.
- Tuning and training weeks with the observed TSO curtailment added back (it is part of the
  "actual" dip): the market-driven cut of wind and solar is 1.9 GW at -5..0, 3.1 GW at -20..-5 and
  3.6 GW below -20, against about 50-57 GW available. Offshore 0.52-0.80, onshore 0.94-0.99.
- Thermal plants in negative hours (mean, minimum): lignite 3.1, 1.9 GW; hard coal 0.75, 0.1 GW;
  gas 1.5, 0.8 GW; biomass 3.6 GW. Net export 7.0 GW, pumping 4.5 GW.
- Neighbours, share of DE negative hours where the zone was also negative: NL 90 %, BE 82 %,
  DK1 79 %, FR 72 %, AT 63 %, CZ 56 %, PL 48 %, CH 49 %.

**Conflict and how I resolved it.** By capacity, 8 % (solar) to 18 % (onshore) other direct
marketing plus large §51 segments should curtail at any negative price. The measured onshore and
solar series show a much smaller cut. The German TSOs extrapolate onshore and solar "actuals" from
reference plants. These extrapolations probably miss part of the curtailment by direct marketers.
Offshore is fully metered and follows the capacity structure. So I kept the capacity-based shares
and treat the measured solar and onshore cut as a lower bound.

If the model then gives too few negative hours, or prices that are too shallow, move toward the
"empirical" variant: solar must-take about 85 %, onshore §51/0 segments halved. Base that on all
non-September hours, not on the tuning weeks. Doing it per week would overfit.

## Implementation (for `calibrate()`, which only the user edits)

1. For each German generator with carrier in {solar, solar-hsat, onwind, offwind-ac, offwind-dc,
   offwind-float}, make one copy per segment. Each copy gets the same bus, carrier and
   `p_max_pu`, `p_nom = share × p_nom` and `marginal_cost = bid`. Then remove the original or set
   its `p_nom` to 0. Keep the carrier names so that `compute_metrics.curtailment()` still counts all
   segments. Run this after `res_capacity_by_date` and `res_profiles`, and before `thermal_costs()`.
2. In the market run, use the bids as given.
3. In the grid run, also use the bids. Redispatch 2.0 prices RES curtailment at imputed costs
   (priority factor ≥ 10), and must-take rooftop PV cannot be redispatched. Note that model
   curtailment = grid minus market. Negative bids reduce market-run curtailment, because only the
   0/-2/-5 segments curtail at mildly negative prices, so measured curtailment can rise. The -500
   segments make grid-run curtailment of rooftop PV very expensive, so congestion is relieved by
   wind and ground-mounted PV first. Watch the curtailment MAE in Jun/Aug, where the model already
   curtails too much in midday peaks.
4. Interactions:
   - Prices only go negative if the rest of the system cannot absorb the surplus at about 0. Check
     these in the model: lignite minimum load about 2 GW across the fleet (p_min_pu / must-run);
     CHP must-run (C1); biomass must-run 3.5 GW (B4, already fixed); pumped storage and batteries;
     exports.
   - Neighbours: NL, BE, DK1 and FR were negative in 72-90 % of DE's negative hours. If their wind
     and solar keep bidding 0, they absorb German surplus up to the border limits and hold the DE
     price at about 0. Apply a simple version to them: 0 for subsidy-free/SDE++ capacity (no SDE++
     payment at negative prices), and a must-take rooftop share of about 40-60 % for NL/BE PV.
   - -500 is the harmonised SDAC floor. If the model hits it, flexibility is missing (batteries
     about 16-25 GWh in DE, power-to-heat, exports). Then use -250 to -400 for must-take instead of
     pushing shares around.

## Uncertainties

- Shares inside the market premium model by commissioning year and exemptions: estimates, ±5 pp.
- Technology split of other direct marketing for 2025 (2026 split used); offshore 2.8 GW is about ±1 GW.
- The premium level changes with the monthly market value (low in spring for solar, higher in
  winter). Fixed bids are a mid-year approximation. A refinement that holds for any week: bid =
  -(AW minus the market value of the previous month), using data known before the auction. The
  September market value contains the test week and must not be used.
- Measured onshore and solar output may not show direct-marketer curtailment (see conflict above).

## Sources

- Next Kraftwerke, MP capacity per technology and month 2025 (from netztransparenz.de):
  https://www.next-kraftwerke.de/wissen/direktvermarktung
- Öko-Institut/Energy Brainpool for BMWK, "Monitoring der Direktvermarktung, Jahresbericht 2024":
  https://www.bundeswirtschaftsministerium.de/Redaktion/DE/Publikationen/Energie/monitoring-der-direktvermarktung-jahresbericht-24.pdf
  (Tab. 1: MP 92.8 GW, sonst. DV 23.5 GW end of 2024; Tab. 2: §51 blocks; bidding behaviour)
- Contextcrew, technology split of direct marketing April 2026:
  https://www.contextcrew.de/marktpraemie-und-sonstige-direktvermarktung-eeg-gesamtportfolio-waechst-auf-1329-gw/
- Clearingstelle EEG|KWKG, Solarspitzengesetz overview and §51 FAQ:
  https://www.clearingstelle-eeg-kwkg.de/sites/default/files/2025-07/Das_Solarspitzengesetz_Ein_Ueberblick.pdf ,
  https://www.clearingstelle-eeg-kwkg.de/haeufige-rechtsfrage/264
- Monthly market values 2025 (netztransparenz, reported by pv magazine and Solarserver):
  https://www.pv-magazine.de/2025/06/10/marktwert-solar-sinkt-unter-2-cent-im-mai/ ,
  https://www.solarserver.de/2025/07/09/monatsmarktwert-solar-rutscht-im-juni-weiter-ab/
- EEAV §8 price limit (historical): https://www.energie-chronik.de/130216.htm
- Observations: `analysis/data/external/energy_charts/` (price_*.csv, public_power_de.csv,
  forecast_de.csv), `data/backcast/observed*/` (tuning and training weeks only).
