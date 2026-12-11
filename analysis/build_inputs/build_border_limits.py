"""
D1: model cross-border capacity vs ex-ante market limits (Core maxBEX / maxNetPos, NTC).

    pixi run python -I analysis/build_inputs/build_border_limits.py

Inputs: resources/de-backcast-2025/networks/backcast_2025.nc,
        analysis/data/external/jao/{maxExchanges,maxNetPos}_2025.csv.gz (ex ante, allowed for every week)
Outputs: data/backcast/inputs/border_limits.csv, border_limits_monthly.csv, border_limits_hourly.csv.gz
Non-Core NTCs are typed in below with their source (see data/backcast/inputs/README_borders.md).
"""
from pathlib import Path

import pandas as pd
import pypsa

OUT = Path("data/backcast/inputs")
JAO = Path("analysis/data/external/jao")
ZONE = {"DE": "DE_LU", "LU": "DE_LU"}  # market run: DE and LU are one zone

n = pypsa.Network("resources/de-backcast-2025/networks/backcast_2025.nc")
country = n.buses.country
# DK0 = DK1 (West), DK1 = DK2 (East) in the clustered network
dkzone = {"DK0 0AC": "DK1", "DK0 1AC": "DK1", "DK1 0AC": "DK2"}


def zone(bus):
    if bus in dkzone:
        return dkzone[bus]
    c = country[bus]
    return ZONE.get(c, c)


rows = []
for name, r in n.lines.iterrows():
    rows.append((zone(r.bus0), zone(r.bus1), r.s_nom * r.s_max_pu, f"AC line {name}"))
for name, r in n.links[n.links.carrier == "DC"].iterrows():
    rows.append((zone(r.bus0), zone(r.bus1), r.p_nom, f"DC link {name}"))
el = pd.DataFrame(rows, columns=["z0", "z1", "cap", "elem"])
el = el[el.z0 != el.z1]
el["border"] = el.apply(lambda r: "-".join(sorted([r.z0, r.z1])), axis=1)
model = el.groupby("border").cap.sum()

bex = pd.read_csv(JAO / "maxExchanges_2025.csv.gz", index_col=0, parse_dates=True).loc["2025-01-01":"2025-12-31 23:00"]
netpos = pd.read_csv(JAO / "maxNetPos_2025.csv.gz", index_col=0, parse_dates=True).loc["2025-01-01":"2025-12-31 23:00"]
jz = {"DE_LU": "DE"}  # JAO name

core_pairs = [("DE_LU", "AT"), ("DE_LU", "BE"), ("DE_LU", "CZ"), ("DE_LU", "FR"), ("DE_LU", "NL"), ("DE_LU", "PL"),
              ("AT", "CZ"), ("BE", "FR"), ("BE", "NL"), ("CZ", "PL"),
              # Core borders from modelled to non-modelled zones (D2)
              ("AT", "HU"), ("AT", "SI"), ("CZ", "SK"), ("PL", "SK")]
hourly = {}
for a, b in core_pairs:
    for x, y in [(a, b), (b, a)]:
        hourly[f"{x}>{y}"] = bex[f"border_{jz.get(x, x)}_{jz.get(y, y)}"]
hourly = pd.DataFrame(hourly)
for z in ["DE", "AT", "BE", "CZ", "FR", "NL", "PL"]:
    hourly[f"maxNetPos_{z}"] = netpos[f"max{z}"]
    hourly[f"minNetPos_{z}"] = netpos[f"min{z}"]
hourly.index.name = "time_utc"
hourly.to_csv(OUT / "border_limits_hourly.csv.gz", float_format="%.0f")

# Non-Core NTCs (MW), ex ante published values; median, p10, p90 as far as known
# Sources: Swissgrid D-2 NTC XML (2026 days, proxy for 2025), Swissgrid monthly forecast NTC 2026,
# EC decision AT.40461 (TenneT DK1-DE minimum 1300 MW), Danish Energy Agency (DK1-DE 2500 MW in 2025),
# Energinet/50Hertz (Kontek 600 MW, Kriegers Flak CGS 400 MW), COBRAcable 700 MW, Great Belt 600 MW.
ntc = [
    ("CH-DE_LU", "CH>DE_LU", 4000, 2380, 4000, "Swissgrid D-2/monthly NTC 2026 (proxy for 2025): CH>DE 4000, reduced to 2380/1250 on some days"),
    ("CH-DE_LU", "DE_LU>CH", 800, 600, 900, "Swissgrid D-2/monthly NTC 2026 (proxy for 2025): DE>CH 800 (600-950)"),
    ("CH-FR", "CH>FR", 1300, 900, 1300, "Swissgrid D-2/monthly NTC 2026 (proxy)"),
    ("CH-FR", "FR>CH", 3000, 2227, 3200, "Swissgrid D-2/monthly NTC 2026 (proxy)"),
    ("AT-CH", "AT>CH", 700, 436, 1200, "Swissgrid D-2/monthly NTC 2026 (proxy)"),
    ("AT-CH", "CH>AT", 1200, 636, 1200, "Swissgrid D-2/monthly NTC 2026 (proxy)"),
    ("DE_LU-DK1", "DK1>DE_LU", 2000, 1300, 2500, "estimate: min. guaranteed 1300 MW (EC AT.40461), max commercial 2500 MW in 2025 (DEA; 3500 from 2026); hourly NTC on ENTSO-E TP"),
    ("DE_LU-DK1", "DE_LU>DK1", 2000, 1300, 2500, "estimate, as above"),
    ("DE_LU-DK2", "DK2>DE_LU", 585, 400, 985, "Kontek 600 MW (NTC ~585) + Kriegers Flak CGS 400 MW (hybrid, reduced by offshore wind); model lacks KF CGS"),
    ("DE_LU-DK2", "DE_LU>DK2", 585, 400, 985, "as above"),
    ("DK1-NL", "DK1>NL", 700, 700, 700, "COBRAcable 700 MW rating"),
    ("DK1-NL", "NL>DK1", 700, 700, 700, "COBRAcable 700 MW rating"),
    ("DK1-DK2", "DK1>DK2", 590, 590, 600, "Great Belt HVDC 600 MW rating"),
    ("DK1-DK2", "DK2>DK1", 590, 590, 600, "Great Belt HVDC 600 MW rating"),
]
recs = []
for a, b in core_pairs:
    bd = "-".join(sorted([a, b]))
    for x, y in [(a, b), (b, a)]:
        s = hourly[f"{x}>{y}"]
        recs.append(dict(border=bd, direction=f"{x}>{y}", model_capacity_mw=model.get(bd, 0.0),
                         market_limit_median_mw=s.median(), p10_mw=s.quantile(0.1), p90_mw=s.quantile(0.9),
                         source="JAO Core maxBEX 2025 (hourly, ex ante); unilateral max, not simultaneous"))
for bd, d, med, p10, p90, src in ntc:
    recs.append(dict(border=bd, direction=d, model_capacity_mw=model.get(bd, 0.0),
                     market_limit_median_mw=med, p10_mw=p10, p90_mw=p90, source=src))
for z in ["DE", "AT", "BE", "CZ", "FR", "NL", "PL"]:
    for kind, col in [("export", f"maxNetPos_{z}"), ("import", f"minNetPos_{z}")]:
        s = hourly[col].abs()
        recs.append(dict(border=f"netpos_{z}", direction=f"{z} total Core {kind}", model_capacity_mw=float("nan"),
                         market_limit_median_mw=s.median(), p10_mw=s.quantile(0.1), p90_mw=s.quantile(0.9),
                         source="JAO Core maxNetPos 2025 (ex ante); limit on the sum over Core borders"))
res = pd.DataFrame(recs)
res["ratio_model_to_median"] = (res.model_capacity_mw / res.market_limit_median_mw).round(2)
res.round(0).to_csv(OUT / "border_limits.csv", index=False)

m = hourly.groupby(hourly.index.month)
monthly = pd.concat({"median": m.median(), "p10": m.quantile(0.1), "p90": m.quantile(0.9)}, axis=0)
monthly.index.names = ["stat", "month"]
monthly.round(0).to_csv(OUT / "border_limits_monthly.csv")

# how much maxBEX overstates simultaneous exchange: sum of DE export maxBEX vs maxNetPos DE
exp = hourly[[f"DE_LU>{z}" for z in ["AT", "BE", "CZ", "FR", "NL", "PL"]]].sum(axis=1)
imp = hourly[[f"{z}>DE_LU" for z in ["AT", "BE", "CZ", "FR", "NL", "PL"]]].sum(axis=1)
print("sum maxBEX export / maxNetPos DE: median", round((exp / hourly.maxNetPos_DE).median(), 2))
print("sum maxBEX import / |minNetPos DE|: median", round((imp / hourly.minNetPos_DE.abs()).median(), 2))
print(el.groupby("border").elem.apply(list))
pd.set_option("display.width", 200)
print(res.to_string())
