"""
Build observed files (price, TSO curtailment) for the tuning and holdout weeks.

    pixi run python analysis/fetch/build_observed_weeks.py

Same construction as scripts/backcast/build_observed.py (the organisers'
script): price = hourly mean of the DE-LU day-ahead price, curtailment = TSO
redispatch rows "Erneuerbar" + "reduzieren", spread evenly over each measure.
Inputs come from fetch_energy_charts.py and fetch_redispatch.py, both without
the test week. The script first rebuilds the two training weeks and stops if
they differ from the organisers' files in data/backcast/observed/.

Weeks (Mondays, local time), chosen in workshop/MASTERPLAN.md section 2:
- tuning: the two training weeks plus one week in every other month, no week
  with a clock change (30 Mar, 26 Oct) and no Easter week
- holdout: the weeks just before and just after the test week; look at them
  only at the freeze. 8-14 Sep ends exactly where the test week begins;
  measures crossing that boundary were dropped at download, so its last
  hours may slightly undercount curtailment.
"""

from pathlib import Path

import pandas as pd

from scripts.backcast.build_observed import hourly_curtailment
from scripts.backcast.common import week_window

TRAINING = ["2025-01-06", "2025-06-23"]
TUNING = TRAINING + ["2025-02-10", "2025-03-10", "2025-04-07", "2025-05-12",
                     "2025-07-14", "2025-08-11", "2025-10-13", "2025-11-10", "2025-12-08"]
HOLDOUT = ["2025-09-08", "2025-09-22"]
TEST = "2025-09-15"

EC = Path("analysis/data/external/energy_charts")
RD = Path("analysis/data/external/netztransparenz/redispatch_2025.csv.gz")


def build(week, price, curt):
    _, start, end = week_window(week, 0, "Europe/Berlin")
    idx = pd.date_range(start, end, freq="h", inclusive="left", name="time_utc")
    out = pd.DataFrame({"price_eur_mwh": price.reindex(idx), "curtailment_mw": curt.reindex(idx).fillna(0.0)})
    if out.price_eur_mwh.isna().any():
        raise ValueError(f"price does not cover {week}")
    return out.round(3)


if __name__ == "__main__":
    assert TEST not in TUNING + HOLDOUT
    price = pd.read_csv(EC / "price_DE-LU.csv", index_col=0, parse_dates=True).price_eur_mwh
    curt = hourly_curtailment(str(RD))

    for w in TRAINING:  # reproduce the organisers' files first
        ours = build(w, price, curt)
        ref = pd.read_csv(f"data/backcast/observed/{w}.csv", index_col=0, parse_dates=True)
        dp = (ours.price_eur_mwh.values - ref.price_eur_mwh.values).__abs__().max()
        dc = (ours.curtailment_mw.values - ref.curtailment_mw.values).__abs__().max()
        print(f"check {w}: max diff price {dp:.3f} EUR/MWh, curtailment {dc:.3f} MW")
        if dp > 0.01 or dc > 0.01:
            raise SystemExit("training week differs from the organisers' file, stop")

    for d, weeks in [("data/backcast/observed_tuning", TUNING), ("data/backcast/observed_holdout", HOLDOUT)]:
        Path(d).mkdir(parents=True, exist_ok=True)
        for w in weeks:
            out = build(w, price, curt)
            out.to_csv(f"{d}/{w}.csv")
            if w in HOLDOUT:  # do not look at the holdout before the freeze
                print(f"{d}/{w}.csv: {len(out)} h")
            else:
                print(f"{d}/{w}.csv: {len(out)} h, price {out.price_eur_mwh.mean():.1f} EUR/MWh, "
                      f"curtailment {out.curtailment_mw.sum() / 1e3:.0f} GWh")
