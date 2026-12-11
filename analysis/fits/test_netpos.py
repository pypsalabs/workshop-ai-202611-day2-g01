"""
Test of lever D1b (Core net-position limits, analysis/fits/extra_netpos.py)
on copies of the pkg2_all market snapshots (already calibrated).
Usage: test_netpos.py <week> <base|netpos>
Writes /tmp/netpos_<week>_<mode>.csv (hourly zone prices, DE net import).
"""
import importlib.util
import shutil
import sys
from pathlib import Path

import pandas as pd
import pypsa

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("extra_netpos", ROOT / "analysis/fits/extra_netpos.py")
X = importlib.util.module_from_spec(spec); spec.loader.exec_module(X)
mem = X._memory_hook()

week, mode = sys.argv[1], sys.argv[2]
src = Path("/home/coder/snap/pkg2_all") / week / "solved_market.nc"
cp = Path(f"/tmp/netpos_copy_{week}.nc")
if not cp.exists():
    shutil.copy(src, cp)
n = pypsa.Network(cp)


def scale_all_zones(n):
    """Variant 'scaled': per-hour factor maxNetPos_z / sum_c maxBEX_z>c for every Core zone
    (as D1 does for DE), applied to each Core link a>b as min(f_exp_a, f_imp_b)."""
    lim = X.hourly_limits(n.snapshots)
    nbrs = {}
    for col in lim.columns:
        if ">" in col:
            a, b = col.replace("DE_LU", "DE").split(">")
            nbrs.setdefault(a, []).append(col)
    f_exp, f_imp = {}, {}
    for z in X.CORE:
        ex = sum(lim[c] for c in nbrs[z])
        im = sum(lim[c] for c in lim.columns if ">" in c and c.replace("DE_LU", "DE").split(">")[1] == z)
        f_exp[z] = (lim[f"maxNetPos_{z}"] / ex).clip(upper=1).values
        f_imp[z] = (-lim[f"minNetPos_{z}"] / im).clip(upper=1).values
    L = n.links.index[n.links.index.str.endswith(" border")]
    for l in L:
        a, b = X.zone(n, n.links.at[l, "bus0"]), X.zone(n, n.links.at[l, "bus1"])
        if a not in X.CORE or b not in X.CORE:
            continue
        fw = pd.Series(1.0, index=n.snapshots) * __import__("numpy").minimum(f_exp[a], f_imp[b])
        bw = pd.Series(1.0, index=n.snapshots) * __import__("numpy").minimum(f_exp[b], f_imp[a])
        if a == "DE":  # D1 already applied f_exp_DE (fw) and f_imp_DE (bw)
            fw, bw = (fw / f_exp["DE"]).clip(upper=1), (bw / f_imp["DE"]).clip(upper=1)
        if b == "DE":
            fw, bw = (fw / f_imp["DE"]).clip(upper=1), (bw / f_exp["DE"]).clip(upper=1)
        n.links_t.p_max_pu[l] = n.get_switchable_as_dense("Link", "p_max_pu")[l] * fw.values
        n.links_t.p_min_pu[l] = n.get_switchable_as_dense("Link", "p_min_pu")[l] * bw.values


if mode == "scaled":
    scale_all_zones(n)


def extra(n, sns):
    mem(n, sns, None)
    if mode == "netpos":
        print("zones:", X.add_netpos_constraints(n, sns))


status, cond = n.optimize(solver_name="highs", extra_functionality=extra, transmission_losses=2,
                          solver="ipm", run_crossover="on", threads=4)
print(status, cond)
zones = {}
for b in n.buses.index[n.buses.carrier == "AC"]:
    zones.setdefault(X.zone(n, b), []).append(b)
out = pd.DataFrame({z: n.buses_t.marginal_price[bs].mean(axis=1) for z, bs in zones.items()})
L = n.links.index[n.links.index.str.endswith(" border")]
z0 = n.links.loc[L, "bus0"].map(lambda b: X.zone(n, b)); z1 = n.links.loc[L, "bus1"].map(lambda b: X.zone(n, b))
imp = n.links_t.p0[L[z1 == "DE"]].sum(axis=1) - n.links_t.p0[L[z0 == "DE"]].sum(axis=1)
out["DE_import"] = imp
for z in X.CORE:
    o = L[(z0 == z) & z1.isin(X.CORE)]; i = L[(z1 == z) & z0.isin(X.CORE)]
    out[f"np_{z}"] = n.links_t.p0[o].sum(axis=1) - n.links_t.p0[i].sum(axis=1)
out["shed"] = n.generators_t.p.filter(like="load shedding").sum(axis=1)
idx = pd.DatetimeIndex(out.index)
out.index = idx.tz_convert("UTC").tz_localize(None) if idx.tz else idx
out.to_csv(f"/tmp/netpos_{week}_{mode}.csv")
