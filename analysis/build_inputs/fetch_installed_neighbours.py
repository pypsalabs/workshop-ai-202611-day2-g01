"""
Installed capacity per production type of the 8 land neighbours, yearly (GW).

Energy-Charts /installed_power (ENTSO-E Transparency "installed capacity per
production type", published ex ante for the year). No time axis of outcomes,
so the test-week lock does not apply. Writes
analysis/data/external/energy_charts/installed_power_<cc>_yearly.csv.

    pixi run python -I analysis/build_inputs/fetch_installed_neighbours.py
"""

import time
from pathlib import Path

import pandas as pd
import requests

OUT = Path("analysis/data/external/energy_charts")
COUNTRIES = ["at", "be", "ch", "cz", "dk", "fr", "nl", "pl"]

s = requests.Session()
s.headers["User-Agent"] = "pypsa-eur-backcast-workshop/1.0"
for c in COUNTRIES:
    r = s.get(
        "https://api.energy-charts.info/installed_power",
        params=dict(country=c, time_step="yearly", installation_decommission="false"),
        timeout=120,
    )
    r.raise_for_status()
    d = r.json()
    df = pd.DataFrame({p["name"]: p["data"] for p in d["production_types"]}, index=d["time"], dtype=float)
    df.index.name = "year"
    df.round(3).to_csv(OUT / f"installed_power_{c}_yearly.csv")
    print(c, df.loc["2025"].dropna()[lambda x: x > 0].to_dict())
    time.sleep(3)
