"""
Run one experiment on a week set, archive its scores and compute the objective.

    pixi run python analysis/run_experiment.py <tag> [--set screen|tuning|train] [--note "..."]

- Solves all weeks of the set fresh (--forcerun solve_week: input CSVs in
  data/backcast/inputs/ are not tracked by snakemake).
- Copies metrics_summary.csv to analysis/experiments/<set>/<tag>.csv.
- Objective (MASTERPLAN 2.2): mean over weeks of
  0.5 * price_mae / price_mae_baseline + 0.5 * curt_mae / curt_mae_baseline,
  baseline = analysis/experiments/<set>/baseline.csv. Curtailment baseline is
  floored at CURT_FLOOR GWh/day so that quiet weeks do not dominate.
- Appends one line to analysis/experiments/log.csv (tag, set, git hash, levers).

`--no-solve` only rescores the current metrics_summary.csv.
"""

import argparse
import datetime as dt
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "analysis" / "experiments"
SUMMARY = ROOT / "results/de-backcast-2025/backcast/metrics_summary.csv"
SETS = {
    "train": [],
    "screen": ["config/config.screen.yaml"],
    "tuning": ["config/config.tuning.yaml"],
}
CURT_FLOOR = 5.0  # GWh/day
W_PRICE = 0.5


def objective(m: pd.DataFrame, base: pd.DataFrame) -> dict:
    m, base = m.set_index("week"), base.set_index("week")
    weeks = m.index.intersection(base.index)
    rp = m.loc[weeks, "price_mae"] / base.loc[weeks, "price_mae"]
    rc = m.loc[weeks, "curtailment_daily_mae_gwh"] / base.loc[
        weeks, "curtailment_daily_mae_gwh"
    ].clip(lower=CURT_FLOOR)
    rc_base = base.loc[weeks, "curtailment_daily_mae_gwh"] / base.loc[
        weeks, "curtailment_daily_mae_gwh"
    ].clip(lower=CURT_FLOOR)
    # normalise so that the baseline scores exactly 1.0
    score = (W_PRICE * rp + (1 - W_PRICE) * rc / rc_base.mean()).mean()
    return dict(
        objective=round(float(score), 4),
        price_mae_mean=round(float(m.loc[weeks, "price_mae"].mean()), 2),
        curt_mae_mean=round(float(m.loc[weeks, "curtailment_daily_mae_gwh"].mean()), 2),
        price_ratio=round(float(rp.mean()), 4),
        curt_ratio=round(float((rc / rc_base.mean()).mean()), 4),
        n_weeks=len(weeks),
    )


def levers() -> dict:
    spec = importlib.util.spec_from_file_location("cal", ROOT / "workshop/calibration.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return getattr(mod, "LEVERS", {})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tag")
    ap.add_argument("--set", default="screen", choices=SETS)
    ap.add_argument("--note", default="")
    ap.add_argument("--no-solve", action="store_true")
    ap.add_argument("-c", "--cores", default="4")
    a = ap.parse_args()

    if not a.no_solve:
        cmd = [
            "snakemake", "backcast_all", "-c", a.cores, "--forcerun", "solve_week",
            "--configfile", "config/config.backcast.yaml", *SETS[a.set],
        ]  # fmt: skip
        print(" ".join(cmd), flush=True)
        r = subprocess.run(cmd, cwd=ROOT)
        if r.returncode:
            sys.exit(r.returncode)

    outdir = EXP / a.set
    outdir.mkdir(parents=True, exist_ok=True)
    m = pd.read_csv(SUMMARY)
    shutil.copy(SUMMARY, outdir / f"{a.tag}.csv")
    base_fn = outdir / "baseline.csv"
    if not base_fn.exists():
        print(f"No {base_fn}; objective not computed.")
        res = {}
    else:
        res = objective(m, pd.read_csv(base_fn))

    git = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True
    ).stdout.strip()
    row = dict(
        time=dt.datetime.now().isoformat(timespec="minutes"), tag=a.tag, set=a.set,
        git=git, **res, levers=json.dumps(levers()), note=a.note,
    )  # fmt: skip
    log = EXP / "log.csv"
    pd.DataFrame([row]).to_csv(log, mode="a", header=not log.exists(), index=False)

    cols = ["week", "price_mae", "price_bias", "price_correlation",
            "curtailment_daily_mae_gwh", "curtailment_model_gwh", "curtailment_observed_gwh"]  # fmt: skip
    print(m[cols].to_string(index=False))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
