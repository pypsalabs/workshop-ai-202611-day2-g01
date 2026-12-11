"""
Fetch 2025 series from the Energy-Charts API (api.energy-charts.info), test week excluded.

Run from the repository root:

    pixi run python -I analysis/fetch/fetch_energy_charts.py [dataset ...]

Writes hourly means, UTC, to analysis/data/external/energy_charts/<dataset>.csv.
Every request window is checked against the test week (guard.py) before it is
sent, and every result again before it is written.

Datasets
--------
price_<bzn>        day-ahead price, EUR/MWh (only zones published under CC BY 4.0,
                   Bundesnetzagentur | SMARD.de)
public_power_<cc>  public net generation per production type, MW
total_power_de     net generation incl. industrial self-supply, MW
cbet_de            scheduled commercial exchanges DE with neighbours, GW (+ import)
cbpf_de            physical cross-border flows DE, GW (+ import)
forecast_de        day-ahead forecasts of solar, wind on/offshore and load, MW
installed_power_de installed capacity per type, monthly, GW (no time axis to lock)
"""

import sys
import time
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).parent))
from guard import assert_clean, check_request, drop_test_week, safe_chunks  # noqa: E402

API = "https://api.energy-charts.info"
OUT = Path("analysis/data/external/energy_charts")
CHUNKS = safe_chunks(freq="QS")  # quarterly windows, split around the test week

# CC BY 4.0 zones only (see API doc of /price)
BZN = ["DE-LU", "AT", "BE", "CH", "CZ", "DK1", "DK2", "FR", "NL", "PL", "NO2", "SE4", "IT-North", "HU", "SI"]
COUNTRIES = ["de", "at", "be", "ch", "cz", "dk", "fr", "nl", "pl"]
FORECASTS = [("solar", "day-ahead"), ("wind_onshore", "day-ahead"), ("wind_offshore", "day-ahead"), ("load", "day-ahead")]

session = requests.Session()
session.headers["User-Agent"] = "pypsa-eur-backcast-workshop/1.0"


def get(path: str, **params) -> dict:
    for attempt in range(8):
        r = session.get(f"{API}/{path}", params=params, timeout=180)
        if r.status_code == 429:
            time.sleep(20 * (attempt + 1))
            continue
        r.raise_for_status()
        time.sleep(3)
        return r.json()
    raise RuntimeError(f"rate limited: {path} {params}")


def iso(t: pd.Timestamp) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch_series(path: str, parse, **params) -> pd.DataFrame:
    parts = []
    for a, b in CHUNKS:
        check_request(a, b)
        d = get(path, start=iso(a), end=iso(b), **params)
        df = parse(d)
        df.index = pd.to_datetime(d["unix_seconds"], unit="s", utc=True)
        df = df[(df.index >= a) & (df.index <= b)]
        parts.append(df)
    df = pd.concat(parts).sort_index()
    df = df[~df.index.duplicated()]
    df = df[drop_test_week(df.index)]
    df = df.groupby(df.index.floor("h")).mean()
    df.index = df.index.tz_localize(None).rename("time_utc")
    assert_clean(df.index)
    return df


def named(key):
    return lambda d: pd.DataFrame({p["name"]: p["data"] for p in d[key]}, dtype=float)


def save(df: pd.DataFrame, name: str, meta: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    df.round(3).to_csv(OUT / f"{name}.csv")
    print(f"{name}: {len(df)} rows, {df.index.min()} .. {df.index.max()}  [{meta}]", flush=True)


def job_price():
    for b in BZN:
        df = fetch_series("price", lambda d: pd.DataFrame({"price_eur_mwh": d["price"]}, dtype=float), bzn=b)
        save(df, f"price_{b}", "EUR/MWh, Bundesnetzagentur | SMARD.de, CC BY 4.0")


def job_public_power():
    for c in COUNTRIES:
        save(fetch_series("public_power", named("production_types"), country=c), f"public_power_{c}", "MW")


def job_total_power():
    save(fetch_series("total_power", named("production_types"), country="de"), "total_power_de", "MW")


def job_cb():
    for path in ["cbet", "cbpf"]:
        save(fetch_series(path, named("countries"), country="de"), f"{path}_de", "GW, positive = import")


def job_forecast():
    cols = []
    for p, ft in FORECASTS:
        s = fetch_series(
            "public_power_forecast",
            lambda d: pd.DataFrame({"v": d["forecast_values"]}, dtype=float),
            country="de", production_type=p, forecast_type=ft,
        )["v"].rename(f"{p}_{ft}")
        cols.append(s)
    save(pd.concat(cols, axis=1), "forecast_de", "MW, published before the day-ahead auction")


def job_installed():
    for step in ["monthly", "yearly"]:
        d = get("installed_power", country="de", time_step=step, installation_decommission="false")
        df = pd.DataFrame({p["name"]: p["data"] for p in d["production_types"]}, index=d["time"], dtype=float)
        if step == "monthly":  # "01.2025" -> "2025-01"
            df.index = [f"{t[3:]}-{t[:2]}" for t in df.index]
        df.index.name = "month" if step == "monthly" else "year"
        save(df, f"installed_power_de_{step}", "GW")


JOBS = {
    "price": job_price,
    "public_power": job_public_power,
    "total_power": job_total_power,
    "cb": job_cb,
    "forecast": job_forecast,
    "installed": job_installed,
}

if __name__ == "__main__":
    for name in sys.argv[1:] or list(JOBS):
        JOBS[name]()
