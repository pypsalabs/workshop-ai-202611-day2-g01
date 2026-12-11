"""
Ex-ante trade limits of Core flow-based market coupling from the JAO Publication Tool, 2025.

    pixi run python -I analysis/fetch/fetch_jao.py

Only two endpoints, both computed from the flow-based domain that is published
before the day-ahead auction and therefore allowed for every week, the test
week included (AGENTS.md: "trade limits published for the auction"):

- maxNetPos     min/max net position per bidding zone, MW
- maxExchanges  maxBEX, largest bilateral exchange per border and direction, MW

Market results of the same tool (netPos, scheduled exchanges, shadow prices,
...) are outcomes and must not be fetched; the allow-list below enforces that.

Output: analysis/data/external/jao/<endpoint>_2025.csv.gz, UTC, native resolution.
"""

import time
from pathlib import Path

import pandas as pd
import requests

ALLOWED = {"maxNetPos", "maxExchanges"}
API = "https://publicationtool.jao.eu/core/api/data/"
OUT = Path("analysis/data/external/jao")

s = requests.Session()
s.headers["User-Agent"] = "pypsa-eur-backcast-workshop/1.0"


def fetch(endpoint: str, day: pd.Timestamp) -> list:
    assert endpoint in ALLOWED
    params = {"FromUtc": day.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
              "ToUtc": (day + pd.Timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%S.000Z")}
    for attempt in range(6):
        try:
            r = s.get(API + endpoint, params=params, timeout=120)
            if r.status_code == 429:
                time.sleep(15 * (attempt + 1))
                continue
            r.raise_for_status()
            return r.json()["data"]
        except (requests.RequestException, KeyError):
            time.sleep(10 * (attempt + 1))
    raise RuntimeError(f"failed: {endpoint} {day.date()}")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    days = pd.date_range("2024-12-30", "2025-12-31", freq="D")
    for ep in sorted(ALLOWED):
        rows = []
        for i, d in enumerate(days):
            rows += fetch(ep, d)
            time.sleep(0.5)
            if i % 30 == 0:
                print(ep, d.date(), len(rows), flush=True)
        df = pd.DataFrame(rows)
        df["dateTimeUtc"] = pd.to_datetime(df.dateTimeUtc, utc=True).dt.tz_localize(None)
        df = df.drop(columns="id").drop_duplicates("dateTimeUtc").set_index("dateTimeUtc").sort_index()
        df.index.name = "time_utc"
        df = df.dropna(axis=1, how="all")
        df.to_csv(OUT / f"{ep}_2025.csv.gz")
        print(f"{ep}: {len(df)} rows {df.index.min()}..{df.index.max()}, {df.shape[1]} columns", flush=True)
