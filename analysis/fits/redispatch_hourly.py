"""
Hourly TSO renewable curtailment (MW, UTC) from netztransparenz redispatch,
same definition as scripts/backcast/build_observed.py (Erneuerbar + reduzieren),
split into offshore (plant name contains 'OWP' or 'Offshore') and other.
Writes analysis/fits/cache/redispatch_res_hourly.csv.
"""
from pathlib import Path

import pandas as pd

FN = "analysis/data/external/netztransparenz/redispatch_2025.csv.gz"
OUT = Path("analysis/fits/cache/redispatch_res_hourly.csv")
UTC_OFFSET = {"CET": 1, "CEST": 2, "UTC": 0}

df = pd.read_csv(FN, sep=";", decimal=",", encoding="utf-8-sig")
df = df[(df.PRIMAERENERGIEART == "Erneuerbar") & df.RICHTUNG.str.contains("reduzieren")]


def to_utc(date, time, zone):
    t = pd.to_datetime(date + " " + time, format="%d.%m.%Y %H:%M")
    return t - pd.to_timedelta(zone.map(UTC_OFFSET), unit="h")


start = to_utc(df.BEGINN_DATUM, df.BEGINN_UHRZEIT, df.ZEITZONE_VON)
end = to_utc(df.ENDE_DATUM, df.ENDE_UHRZEIT, df.ZEITZONE_BIS)
q = ((end - start) / pd.Timedelta("15min")).round().clip(lower=1).astype(int)
e = df.GESAMTE_ARBEIT_MWH.astype(float) / q
off = df.BETROFFENE_ANLAGE.str.contains("OWP|Offshore|offshore", regex=True)
parts = {"rd_total": [], "rd_offshore": []}
for s, qq, ee, o in zip(start, q, e, off):
    ser = pd.Series(ee, index=pd.date_range(s, periods=qq, freq="15min"))
    parts["rd_total"].append(ser)
    if o:
        parts["rd_offshore"].append(ser)
res = {}
for k, v in parts.items():
    mwh = pd.concat(v)
    res[k] = mwh.groupby(mwh.index.floor("h")).sum()
out = pd.DataFrame(res).reindex(pd.date_range("2025-01-01", "2025-12-31 23:00", freq="h", name="time_utc")).fillna(0)
OUT.parent.mkdir(parents=True, exist_ok=True)
out.round(1).to_csv(OUT)
print(out.describe().T)
print("offshore plant names:", df.BETROFFENE_ANLAGE[off].value_counts().head(15).to_dict())
print((out.rd_total.resample("MS").sum() / 1e3).round(0).to_dict())
