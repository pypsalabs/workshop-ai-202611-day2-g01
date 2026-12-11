"""
Daily fuel and CO2 prices for 2025, arranged by delivery day of the day-ahead auction.

    pixi run python -I analysis/fetch/fetch_fuel.py

Sources
-------
- TTF natural gas, front-month future (ICE Endex), EUR/MWh: Yahoo Finance `TTF=F`
- Coal API2 CIF ARA, front-month future, USD/t: Yahoo Finance `MTF=F`
- EUR/USD: Yahoo Finance `EURUSD=X`
- EU allowance (EUA), EUR/t: Instrat, already in the workspace
  (data/instrat_co2_prices/primary/unknown/prices_eu_ets_all.csv, used by PyPSA-Eur)

Fuel and CO2 prices are allowed for every week (AGENTS.md), but only what was
known before the auction. The auction for delivery day D closes on D-1 at
12:00 CET, before the futures close on D-1. So the price for delivery day D is
the close of the last trading day on or before D-2. That is what
`fuel_prices_by_delivery_day.csv` holds; use that file in calibrate().

Coal: 1 t API2 = 6000 kcal/kg NAR = 25.12 GJ = 6.978 MWh thermal.
"""

import sys
import time
from pathlib import Path

import pandas as pd
import requests

OUT = Path("analysis/data/external/fuel")
EUA = Path("data/instrat_co2_prices/primary/unknown/prices_eu_ets_all.csv")
MWH_PER_T_COAL = 25.12 / 3.6
P1, P2 = int(pd.Timestamp("2024-11-01").timestamp()), int(pd.Timestamp("2026-01-01").timestamp())


def yahoo(symbol: str) -> pd.Series:
    r = requests.get(
        f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}",
        params={"period1": P1, "period2": P2, "interval": "1d"},
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=60,
    )
    r.raise_for_status()
    res = r.json()["chart"]["result"][0]
    tz = res["meta"]["exchangeTimezoneName"]
    # timestamps are the session start in exchange time; the trading date is the local date
    days = pd.to_datetime(res["timestamp"], unit="s", utc=True).tz_convert(tz).normalize().tz_localize(None)
    s = pd.Series(res["indicators"]["quote"][0]["close"], index=days, dtype=float).dropna()
    s = s[s.index.dayofweek < 5]  # weekend rows are carry-overs, not trading days
    s = s[~s.index.duplicated(keep="last")]
    print(f"{symbol}: {len(s)} trading days {s.index.min().date()}..{s.index.max().date()}, "
          f"currency {res['meta'].get('currency')}")
    time.sleep(2)
    return s


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    ttf = yahoo("TTF=F").rename("ttf_eur_mwh")
    api2 = yahoo("MTF=F").rename("api2_usd_t")
    fx = yahoo("EURUSD=X").rename("eurusd")
    eua = pd.read_csv(EUA, usecols=["price", "date"])
    eua["day"] = pd.to_datetime(eua.date, utc=True).dt.tz_localize(None).dt.normalize()
    eua = eua.groupby("day").price.last().rename("eua_eur_t")
    eua = eua[(eua.index >= "2024-11-01") & (eua.index < "2026-01-01")]

    trading = pd.concat([ttf, api2, fx, eua], axis=1).sort_index()
    trading["api2_eur_mwh_th"] = trading.api2_usd_t / trading.eurusd.ffill() / MWH_PER_T_COAL
    trading.index.name = "trading_day"
    trading.round(4).to_csv(OUT / "fuel_prices_trading_days.csv")

    # delivery day D -> last close on or before D-2 (each series on its own)
    days = pd.date_range("2025-01-01", "2025-12-31", freq="D", name="delivery_day")
    cols = ["ttf_eur_mwh", "api2_eur_mwh_th", "eua_eur_t"]
    by_delivery = pd.DataFrame(index=days)
    for c in cols:
        s = trading[c].dropna()
        by_delivery[c] = s.reindex(s.index.union(days - pd.Timedelta(days=2))).ffill().reindex(
            days - pd.Timedelta(days=2)).values
    by_delivery.round(4).to_csv(OUT / "fuel_prices_by_delivery_day.csv")
    print(by_delivery.resample("MS").mean().round(2))
    sys.exit(0 if by_delivery.notna().all().all() else 1)
