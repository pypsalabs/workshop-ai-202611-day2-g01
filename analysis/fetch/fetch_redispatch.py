"""
Fetch the redispatch measures of the four German TSOs for 2025 from netztransparenz.de,
test week excluded.

    pixi run python -I analysis/fetch/fetch_redispatch.py

Uses the "Download CSV" form on the redispatch page (no API key needed), in
local time (ME(S)Z), the same export the organisers fed into
scripts/backcast/build_observed.py. Requested by begin date, month by month,
ending on 14 Sep and restarting on 22 Sep (local). Rows whose interval touches
the test week are dropped in memory before anything is written; only their
number is reported.

Output: analysis/data/external/netztransparenz/redispatch_2025.csv.gz (all
measures, same columns and format as the export).
"""

import html
import io
import json
import re
import sys
import time
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).parent))
from guard import check_request, overlaps  # noqa: E402

URL = "https://www.netztransparenz.de/de-de/Systemdienstleistungen/Betriebsf%C3%BChrung/Redispatch"
OUT = Path("analysis/data/external/netztransparenz/redispatch_2025.csv.gz")
C, C2 = "dnn$ctr2598$View$", "dnn_ctr2598_View_"
TZ = "Europe/Berlin"
UTC_OFFSET = {"CET": 1, "CEST": 2, "UTC": 0}


def windows():
    """Local-date windows (inclusive), split around the test week."""
    months = pd.date_range("2025-01-01", "2026-01-01", freq="MS")
    out = []
    for a, b in zip(months[:-1], months[1:]):
        out.append((a, b - pd.Timedelta(days=1)))
    res = []
    for a, b in out:
        if a.month == 9:
            res += [(a, pd.Timestamp("2025-09-14")), (pd.Timestamp("2025-09-22"), b)]
        else:
            res.append((a, b))
    for a, b in res:  # whole local days a 00:00 .. b 24:00
        check_request(
            a.tz_localize(TZ).tz_convert("UTC"),
            (b + pd.Timedelta(days=1)).tz_localize(TZ).tz_convert("UTC") - pd.Timedelta(seconds=1),
        )
    return res


def form_fields(page: str) -> dict:
    form = {}
    for m in re.finditer(r"<input[^>]*>", page):
        tag = m.group(0)
        n = re.search(r'name="([^"]+)"', tag)
        ty = re.search(r'type="([^"]+)"', tag)
        if not n or (ty and ty.group(1) in ("submit", "button", "image", "checkbox", "radio")):
            continue
        v = re.search(r'value="([^"]*)"', tag)
        form[html.unescape(n.group(1))] = html.unescape(v.group(1)) if v else ""
    return form


def fetch(session, a: pd.Timestamp, b: pd.Timestamp) -> pd.DataFrame:
    page = session.get(URL, timeout=120).text
    form = form_fields(page)

    def state(t):
        k = t.strftime("%Y-%m-%d-00-00-00")
        return json.dumps({"enabled": True, "emptyMessage": "", "validationText": k, "valueAsString": k,
                           "minDateStr": "2021-01-01-00-00-00", "maxDateStr": "2026-12-31-00-00-00",
                           "lastSetTextBoxValue": t.strftime("%d.%m.%Y")})

    form.update({
        C + "FromDatePicker": a.strftime("%Y-%m-%d"), C + "FromDatePicker$dateInput": a.strftime("%d.%m.%Y"),
        C + "ToDatePicker": b.strftime("%Y-%m-%d"), C + "ToDatePicker$dateInput": b.strftime("%d.%m.%Y"),
        C2 + "FromDatePicker_dateInput_ClientState": state(a), C2 + "ToDatePicker_dateInput_ClientState": state(b),
        C + "cbbDownloadTimZone": "ME(S)Z",
        C2 + "cbbDownloadTimZone_ClientState": json.dumps({"logEntries": [], "value": "ME(S)Z", "text": "ME(S)Z",
                                                            "enabled": True, "checkedIndices": [],
                                                            "checkedItemsTextOverflows": False}),
        C + "DownloadCSVButton": "Download CSV", "__EVENTTARGET": C + "DownloadCSVButton", "__EVENTARGUMENT": "",
    })
    r = session.post(URL, data=form, timeout=300)
    r.raise_for_status()
    if "csv" not in r.headers.get("content-type", ""):
        raise RuntimeError(f"no CSV for {a.date()}..{b.date()}")
    return pd.read_csv(io.BytesIO(r.content), sep=";", dtype=str, encoding="utf-8-sig")


def to_utc(df, d, t, z):
    ts = pd.to_datetime(df[d] + " " + df[t], format="%d.%m.%Y %H:%M")
    return (ts - pd.to_timedelta(df[z].map(UTC_OFFSET), unit="h")).dt.tz_localize("UTC")


if __name__ == "__main__":
    s = requests.Session()
    s.headers["User-Agent"] = "Mozilla/5.0 (pypsa-eur backcast workshop)"
    parts, dropped = [], 0
    for a, b in windows():
        df = fetch(s, a, b)
        start = to_utc(df, "BEGINN_DATUM", "BEGINN_UHRZEIT", "ZEITZONE_VON")
        end = to_utc(df, "ENDE_DATUM", "ENDE_UHRZEIT", "ZEITZONE_BIS")
        # interval [start, end) touches the test week?
        bad = pd.Series([overlaps(x, y - pd.Timedelta(seconds=1)) for x, y in zip(start, end)], index=df.index)
        dropped += int(bad.sum())
        df = df[~bad]
        local_begin = start[~bad].dt.tz_convert(TZ).dt.tz_localize(None).dt.normalize()
        outside = ~local_begin.between(a, b)
        print(f"{a.date()}..{b.date()}: {len(df)} rows ({int(outside.sum())} begin outside window, dropped)", flush=True)
        parts.append(df[~outside.values])  # each measure once, in the window of its begin
        time.sleep(3)
    df = pd.concat(parts)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT, sep=";", index=False, encoding="utf-8")
    print(f"written {OUT}: {len(df)} rows; dropped {dropped} rows touching the test week")
