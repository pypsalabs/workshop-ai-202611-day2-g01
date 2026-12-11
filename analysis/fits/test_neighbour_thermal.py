"""
Test lever D4 on solved market networks of pkg2_all (read-only copies).

For each week: apply lever_neighbour_thermal to the solved network (which already
has calibrate() effects), recompute the time-varying marginal cost of changed /
new thermal blocks as (mc_t(parent) - VOM) * eff_parent / eff_block + VOM,
re-solve with HiGHS, compare DE price with data/backcast/observed_tuning/<monday>.csv
(first 2 days lead-in, not scored) and the stored pkg2_all solution.

    pixi run python -I analysis/fits/test_neighbour_thermal.py 2025-10-13 [--no-minrun]
"""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pypsa

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from workshop import calibration as cal  # noqa: E402

spec = importlib.util.spec_from_file_location("lnt", ROOT / "analysis/fits/lever_neighbour_thermal.py")
lnt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lnt)

SNAP = Path("/home/coder/snap/pkg2_all")


def de_price(n):
    buses = n.buses.index[n.buses.country.isin(["DE", "LU"]) & (n.buses.carrier == "AC")]
    p = n.buses_t.marginal_price[buses]
    load = n.loads_t.p_set.T.groupby(n.loads.bus).sum().T.reindex(columns=buses).fillna(0)
    return (p * load).sum(axis=1) / load.sum(axis=1)


def de_net_import(n):
    de = n.buses.country == "DE"
    imp = 0.0
    for comp, df, flows in [("Link", n.links, n.links_t.p0), ("Line", n.lines, n.lines_t.p0)]:
        a, b = df.bus0.map(de), df.bus1.map(de)
        into = df.index[~a & b]  # p0 > 0 flows bus0 -> bus1 (into DE)
        out = df.index[a & ~b]
        imp = imp + flows[into].sum(axis=1) - flows[out].sum(axis=1)
    return imp


def stats(price, obs):
    t = obs.index
    p = price.reindex(t)
    hi = obs >= obs.quantile(0.9)
    return dict(mae=(p - obs).abs().mean(), bias=(p - obs).mean(), std=p.std(),
                max=p.max(), hi_bias=(p[hi] - obs[hi]).mean())  # fmt: skip


def main(week, minrun=True):
    n = pypsa.Network(SNAP / week / "solved_market.nc")
    obs = pd.read_csv(ROOT / f"data/backcast/observed_tuning/{week}.csv", index_col=0, parse_dates=True)
    obs = obs.price_eur_mwh
    sns = pd.DatetimeIndex(n.snapshots)
    obs.index = obs.index.tz_localize(sns.tz) if sns.tz else obs.index
    obs = obs[obs.index >= sns[0] + pd.Timedelta("48h")]
    base_price = de_price(n)
    base_imp = de_net_import(n)
    gen_c = n.generators.bus.map(n.buses.country)
    disp0 = n.generators_t.p.T.groupby([gen_c, n.generators.carrier]).sum().T.mean()

    eff_before = n.generators.efficiency.copy()
    cal.STATE.clear()
    cal.STATE.update(eff0=n.generators.efficiency.to_dict(), mc0=n.generators.marginal_cost.to_dict(), fuel_adder={})
    bl = pd.read_csv(cal.INPUTS / "neighbour_thermal.csv")
    if not minrun:
        mo = pd.read_csv(cal.INPUTS / "neighbour_thermal_monthly.csv")
        mo["p_min_pu"] = 0.0
        orig = cal.INPUTS / "neighbour_thermal_monthly.csv"
        tmp = Path("/tmp/nt/inputs")
        tmp.mkdir(parents=True, exist_ok=True)
        mo.to_csv(tmp / "neighbour_thermal_monthly.csv", index=False)
        (tmp / "neighbour_thermal.csv").write_text((cal.INPUTS / "neighbour_thermal.csv").read_text())
        lnt.INPUTS = tmp
    lnt.lever_neighbour_thermal(n, "market", {})

    # time-varying marginal cost of changed / new blocks
    mc_t = n.generators_t.marginal_cost
    cols = {}
    for _, r in bl[bl.parent.isin(n.generators.index)].iterrows():
        vom = cal.PARAMS["vom"].get(r.carrier, 0.0)
        e0 = eff_before[r.parent]
        base = mc_t[r.parent] if r.parent in mc_t else pd.Series(n.generators.at[r.parent, "marginal_cost"], index=n.snapshots)
        cols[r.generator] = (base - vom) * e0 / r.efficiency + vom
    cal.set_t(n, "marginal_cost", pd.DataFrame(cols))

    n.optimize(solver_name="highs")
    if "--save" in sys.argv:
        n.export_to_netcdf(f"/tmp/nt/{week}_d4.nc")
    new_price = de_price(n)
    new_imp = de_net_import(n)
    disp1 = n.generators_t.p.T.groupby([n.generators.bus.map(n.buses.country), n.generators.carrier]).sum().T.mean()
    shed = n.generators_t.p[n.generators.index[n.generators.carrier == "load shedding"]].sum().sum()

    ls = n.generators.index[n.generators.carrier == "load shedding"]
    sh = n.generators_t.p[ls].T.groupby(n.generators.bus[ls].map(n.buses.country)).sum().T
    print("shedding MWh by country:", sh.sum()[sh.sum() > 0].round(0).to_dict(),
          "hours:", (sh.sum(axis=1) > 0).sum())
    zp = n.buses_t.marginal_price.T.groupby(n.buses.country).mean().T
    print("zone price mean/max:\n", zp.agg(["mean", "max"]).round(0).to_string())
    s0, s1 = stats(base_price, obs), stats(new_price, obs)
    lead = sns >= sns[0] + pd.Timedelta("48h")
    out = pd.DataFrame({"pkg2_all": s0, "D4": s1})
    out.loc["obs_std"] = obs.std()
    out.loc["obs_max"] = obs.max()
    out.loc["net_import_GW"] = [base_imp[lead].mean() / 1e3, new_imp[lead].mean() / 1e3]
    out.loc["shed_MWh"] = [np.nan, shed]
    print(f"=== {week} minrun={minrun}")
    print(out.round(2).to_string())
    th = ["CCGT", "coal", "lignite", "oil", "nuclear", "biomass"]
    d = pd.DataFrame({"before": disp0, "after": disp1}).fillna(0) / 1e3
    d = d[d.index.get_level_values(1).isin(th) & (d.index.get_level_values(0) != "DE")]
    print("mean dispatch GW (neighbours):")
    print(d.round(2).T.to_string())
    pd.DataFrame({"obs": obs, "pkg2_all": base_price.reindex(obs.index), "D4": new_price.reindex(obs.index)}).to_csv(
        f"/tmp/nt/price_{week}_{'mr' if minrun else 'nomr'}.csv"
    )


if __name__ == "__main__":
    main(sys.argv[1], minrun="--no-minrun" not in sys.argv)
