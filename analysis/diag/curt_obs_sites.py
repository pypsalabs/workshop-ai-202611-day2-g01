"""Observed TSO RES curtailment per site for the tuning weeks (September excluded)."""
import pandas as pd
fn = "analysis/data/external/netztransparenz/redispatch_2025.csv.gz"
d = pd.read_csv(fn, sep=";", decimal=",")
d = d[(d.RICHTUNG == "Wirkleistungseinspeisung reduzieren") & (d.PRIMAERENERGIEART == "Erneuerbar")]
def ts(date, time, tz):
    t = pd.to_datetime(date + " " + time, format="%d.%m.%Y %H:%M")
    off = tz.map({"CET": 1, "CEST": 2})
    return t - pd.to_timedelta(off, unit="h")
d["start"] = ts(d.BEGINN_DATUM, d.BEGINN_UHRZEIT, d.ZEITZONE_VON)
d["end"] = ts(d.ENDE_DATUM, d.ENDE_UHRZEIT, d.ZEITZONE_BIS)
# drop anything touching September
sep0, sep1 = pd.Timestamp("2025-08-31 22:00"), pd.Timestamp("2025-09-30 22:00")
d = d[(d.end <= sep0) | (d.start >= sep1)]
d["mwh"] = pd.to_numeric(d.GESAMTE_ARBEIT_MWH, errors="coerce")
weeks = ["2025-01-06","2025-02-10","2025-03-10","2025-04-07","2025-05-12","2025-06-23",
         "2025-07-14","2025-08-11","2025-10-13","2025-11-10","2025-12-08"]
rows = []
for w in weeks:
    s = pd.Timestamp(w).tz_localize("Europe/Berlin").tz_convert("UTC").tz_localize(None)
    e = (pd.Timestamp(w) + pd.Timedelta(days=7)).tz_localize("Europe/Berlin").tz_convert("UTC").tz_localize(None)
    dur = (d.end - d.start).dt.total_seconds()
    ov = ((d.end.clip(upper=e) - d.start.clip(lower=s)).dt.total_seconds()).clip(lower=0)
    frac = (ov / dur).fillna(0)
    x = d.assign(week=w, mwh_w=d.mwh * frac)
    x = x[x.mwh_w > 0]
    rows.append(x.groupby(["week", "BETROFFENE_ANLAGE", "ANWEISENDER_UENB"]).mwh_w.sum())
r = pd.concat(rows).reset_index()
r.to_csv("analysis/diag/curt_obs_sites.csv", index=False)
print(r.groupby("week").mwh_w.sum().div(1e3).round(1))
tot = r.groupby(["BETROFFENE_ANLAGE", "ANWEISENDER_UENB"]).mwh_w.sum().div(1e3).sort_values(ascending=False)
print(tot.head(45).round(1).to_string())
print("n sites", len(tot), "top20 share", tot.head(20).sum() / tot.sum())
