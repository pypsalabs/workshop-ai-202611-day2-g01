# German offshore wind: grid connection points (lever A2)

`offshore_connection_points.csv` lists every German offshore wind farm in
operation in 2025 (plus the two that first fed in in Nov/Dec 2025), with its
onshore grid connection point (Netzverknüpfungspunkt), the model bus that
point maps to, and the offshore region whose weather fits the farm.

## Method

1. Farms, capacity, farm coordinates and commissioning: German Wikipedia list
   of offshore wind farms. Grid connection system and connection point:
   Wikipedia "Offshore-HGÜ-Systeme", TenneT and 50Hertz project pages, O-NEP
   (sources in the `source` column and below).
2. Connection point to model bus: nearest bus of the OSM base network
   (`networks/base.nc`, 220/380 kV), followed through
   `busmap_simplify_network.csv` and `busmap_cluster_network.csv`. Cross-checked
   by point-in-polygon against `onshore_regions.geojson`. Results:
   - Diele, Dörpen/West -> `DE0 56AC` (base buses 0.1 and 2.8 km away)
   - Emden/Ost (and Emden/Borssum) -> `DE0 36AC` (0.6 km)
   - Inhausen -> `DE0 36AC` (3.4 km)
   - Hagermarsch (110 kV, alpha ventus) -> `DE0 36AC` via Emden, the nearest transmission node
   - Garrel/Ost (He Dreiht, from Nov 2025) -> `DE0 36AC`. The new substation is not in the
     OSM base grid, so it is mapped via the Cloppenburg 220 kV bus 9 km away.
   - Büttel -> `DE0 44AC` (0.2 km)
   - Bentwisch -> `DE0 62AC` (0.5 km)
   - Lubmin -> `DE0 37AC` (1.2 km)
3. Profile source: each farm's coordinates were tested against
   `offshore_regions.geojson` (column `profile_region_bus`).
4. `in_service_2025_weeks` is True for farms that fed in before 2025-01-01. All
   three weeks (training weeks and the test week) then have the same fleet.
   Borkum Riffgrund 3 (913 MW) and He Dreiht (960 MW) only fed in for the first
   time on 2025-12-03 and 2025-11-25, so they should be left out.

## Finding: the model's offshore is almost all Baltic weather

The offshore regions in the model (`offshore_regions.geojson`) show that the
Schleswig-Holstein buses `DE0 35AC` (Kiel Bay), `DE0 86AC` (Lübeck Bay /
Fehmarn, 96 % of its area) and `DE0 99AC` (Flensburg Fjord) take their offshore
profile from the **Baltic**. Only `DE0 36AC` (the whole outer German North Sea
EEZ), `DE0 44AC` (North Frisian coast) and `DE0 18AC` (Jade/Weser) are North
Sea. Of the 9.5 GW in the model, 7.44 GW therefore runs on Baltic weather and
only 2.06 GW on North Sea weather. In reality the split is 1.81 GW Baltic and
7.25 GW North Sea. The "4.9 GW at Baltic nodes" figure in MASTERPLAN 1.2 counts
by bus location and understates the problem.

## Target p_nom per bus (farms in service before 2025-01-01)

| model bus | connection points | model p_nom now [MW] | farms sum [MW] | share | target at 9215 MW* | target at 9500 MW (current total) |
|---|---|---:|---:|---:|---:|---:|
| DE0 56AC | Diele, Dörpen/West | 0 | 3698 | 0.408 | 3761 | 3878 |
| DE0 36AC | Emden/Ost, Inhausen, (Hagermarsch) | 1806 | 1448 | 0.160 | 1473 | 1519 |
| DE0 44AC | Büttel | 195 | 2106 | 0.232 | 2142 | 2208 |
| DE0 37AC | Lubmin | 2460 | 1471 | 0.162 | 1496 | 1542 |
| DE0 62AC | Bentwisch | 2104 | 336 | 0.037 | 342 | 353 |
| DE0 35AC, 86AC, 54AC, 90AC, 18AC, 99AC | (none) | 1450, 1049, 234, 118, 56, 28 | 0 | 0 | 0 | 0 |
| **total** | | **9500** | **9060** | 1 | 9215 | 9500 |

*9215 MW is the Energy-Charts installed capacity for Jan to Oct 2025
(`analysis/data/external/energy_charts/installed_power_de_monthly.csv`, flat
from Sep 2024 until Oct 2025). The 155 MW gap to the Wikipedia sum comes from
small differences in rated capacity (for example Gode Wind 3: 242 MW grid
capacity vs 253 MW nameplate). Choosing the total is a separate decision. The
shares above are the A2 result. North Sea / Baltic = 80 % / 20 %.

## Which p_max_pu to use

- `DE0 56AC` has no offshore generator (its offshore region is a 0 km² sliver).
  Copy the p_max_pu of `DE0 36AC 0 offwind-ac-2025`. All 3.7 GW connected via
  Diele/Dörpen sit in the 36AC region, the outer German EEZ west of Helgoland.
  Use carrier `offwind-ac`, or `offwind-dc` if the group wants to tell them apart.
  The 36AC dc profile has an even higher CF (0.59), so stay with ac unless
  the CF is mapped separately.
- `DE0 36AC`: keep its own profile. All of its farms are in the 36AC region.
- `DE0 44AC` (Büttel): 1516 of the 2106 MW (Helgoland cluster: Amrumbank West,
  Meerwind, Nordsee Ost, Kaskasi, Sandbank) are in the 36AC region, and 590 MW
  (Butendiek, DanTysk) are in the 44AC region. Use either
  `0.72·p(36AC) + 0.28·p(44AC)` or simply the 44AC profile. The
  difference is small (CF 0.53 vs 0.48).
- `DE0 37AC`, `DE0 62AC`: keep their own profiles. Baltic 1/2 are geometrically
  just inside the 37AC region, but 62AC's profile is a close Baltic neighbour.
- In the model all vintages (2010/2015/2020/2025) at a bus share an identical
  p_max_pu. Scale them proportionally or collapse onto one generator.

## Caveats

- **A2 alone raises the mean offshore CF** from 0.478 to about 0.51, because
  the North Sea profiles (36AC: 0.53) are windier than the Baltic ones it
  replaces. A2 fixes *where* the infeed and curtailment happen (TenneT area
  instead of Lubmin), not *how much*. The CF level (observed ≈ 0.32) still
  needs the second half of A2 (wake/power-curve mapping).
- Line capacity at the new hub `DE0 56AC`: 3 lines with 10.2 GW s_nom (7.1 GW at
  s_max_pu 0.7), plus 0.6 GW onshore wind and 0.25 GW mean load, so 3.9 GW of
  offshore fits locally. Congestion will move to the lines south of it, which is
  where real TenneT redispatch happens.
- Global Tech I was on BorWin2 (Diele) at first and is listed on BorWin3
  (Emden/Ost) today. Albatros is listed on BorWin2 by Wikipedia and on BorWin3
  by the federal portal. Either way the 400 or 118 MW moves only between 56AC
  and 36AC.
- Gode Wind 3 was fully commissioned on 2025-02-28 and fed in from May 2024.
  Baltic Eagle had all turbines grid-connected by Oct 2024, and full
  commissioning was announced in July 2025. Energy-Charts counts both from 2024,
  so they are kept in the fleet for all weeks.
- Connection point coordinates are approximate (±1–2 km). All of them map
  unambiguously, because the nearest base bus lies within 3.5 km, except
  Hagermarsch (110 kV) and Garrel/Ost (new).
- No observed outcomes (generation, prices, redispatch) were used. All inputs
  are capacities, locations and commissioning dates.

## Sources

- https://de.wikipedia.org/wiki/Liste_der_deutschen_Offshore-Windparks
- https://de.wikipedia.org/wiki/Offshore-HG%C3%9C-Systeme
- https://www.tennet.eu/de/uebertragungsnetz/offshore-projekte-deutschland
- https://www.tennet.eu/de/projekte/riffgat ; https://www.tennet.eu/de-en/projects/alpha-ventus
- https://de.wikipedia.org/wiki/Offshore-Windpark_Nordergr%C3%BCnde
- https://www.50hertz.com/de/Netz/Netzausbau/ProjekteaufSee/Ostwind2
- https://data.netzausbau.de/2025/O-NEP_2025_UENB-Entwurf_2b.pdf (NVPs Dörpen/West, Diele, Emden/Ost, Büttel)
- https://www.offshorewind.biz/2025/03/06/gode-wind-3-enters-commercial-operation
- https://www.iberdrola.com/press-room/news/detail/iberdrola-masdar-complete-wind-turbine-installation-baltic-eagle-offshore-wind-farm
