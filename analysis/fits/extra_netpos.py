"""
Lever D1b: Core net-position limits for every modelled Core zone (hook).

Lever D1 (workshop/calibration.py, lever_border_limits) turns every
cross-border branch into a link limited by the hourly Core maxBEX of its
direction. maxBEX is the largest exchange on one border when all other
exchanges are zero, so the box of all maxBEX values is far larger than the
flow-based domain. D1 scales only Germany's Core borders to maxNetPos_DE.
The other Core zones (AT, BE, CZ, FR, NL, PL) are unbounded; in the pkg2_all
runs France exports more than its Core maxNetPos in 28-98 % of the hours of
a week (mean excess up to 1.3 GW), much of it into Germany.

This hook adds, per Core zone z and hour t,

    minNetPos_z(t) <= sum of z's flows on links to other Core zones <= maxNetPos_z(t)

(JAO Publication Tool, Core maxNetPos 2025, published before the day-ahead
auction, so allowed for every week, the test week included; file
data/backcast/inputs/border_limits_hourly.csv.gz). Non-Core links (CH, DK,
GB, NO, ...) are not part of the Core net position and stay outside the sum.
Core zones that are not modelled (SI, HU, SK) are missing, so the model's
sum covers only part of AT/CZ/PL's Core exchanges; the limit is then a
relaxation, never stricter than the market.

It needs the border links of lever D1 (names ending in " border"); without
them it does nothing. Same constraint in both variants (market and grid).

Use: in the config,
    solving:
      options:
        custom_extra_functionality: analysis/fits/extra_netpos.py
The memory steps of data/custom_extra_functionality.py run first, unchanged.
"""

import importlib.util
from pathlib import Path

import pandas as pd
import xarray as xr

ROOT = Path(__file__).resolve().parents[2]
LIMITS = ROOT / "data/backcast/inputs/border_limits_hourly.csv.gz"
CORE = ["AT", "BE", "CZ", "DE", "FR", "NL", "PL"]


def zone(n, bus):
    """Bidding zone of a bus as in border_limits_hourly (DE and LU merged)."""
    c = n.buses.at[bus, "country"]
    if c in ("DE", "LU"):
        return "DE"
    if c == "DK":
        return "DK2" if n.buses.at[bus, "x"] > 11.0 else "DK1"
    return c


def hourly_limits(snapshots):
    lim = pd.read_csv(LIMITS, index_col=0, parse_dates=True)
    sns = pd.DatetimeIndex(snapshots)
    key = sns.tz_convert("UTC").tz_localize(None) if sns.tz else sns
    lim = lim.reindex(key, method="ffill")
    lim.index = snapshots
    return lim


def add_netpos_constraints(n, snapshots, zones=CORE):
    """Bound the Core net position of each zone by maxNetPos/minNetPos."""
    m = n.model
    links = n.links.index[n.links.index.str.endswith(" border")]
    if links.empty:
        return 0
    z0 = n.links.loc[links, "bus0"].map(lambda b: zone(n, b))
    z1 = n.links.loc[links, "bus1"].map(lambda b: zone(n, b))
    lim = hourly_limits(snapshots)
    p = m["Link-p"]
    dim = [d for d in p.dims if d != "snapshot"][0]
    added = 0
    for z in zones:
        out = links[(z0 == z) & z1.isin(CORE) & (z1 != z)]
        inn = links[(z1 == z) & z0.isin(CORE) & (z0 != z)]
        if out.empty and inn.empty:
            continue
        sign = pd.Series(1.0, index=out).reindex(out.union(inn)).fillna(-1.0)
        coeff = xr.DataArray(sign.values, coords={dim: sign.index}, dims=dim)
        expr = (p.sel({dim: list(sign.index)}) * coeff).sum(dim)
        hi = xr.DataArray(lim[f"maxNetPos_{z}"].values, coords={"snapshot": snapshots}, dims="snapshot")
        lo = xr.DataArray(lim[f"minNetPos_{z}"].values, coords={"snapshot": snapshots}, dims="snapshot")
        m.add_constraints(expr <= hi, name=f"Core-netpos-max-{z}")
        m.add_constraints(expr >= lo, name=f"Core-netpos-min-{z}")
        added += 1
    return added


def _memory_hook():
    path = ROOT / "data/custom_extra_functionality.py"
    spec = importlib.util.spec_from_file_location("workshop_memory_hook", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.custom_extra_functionality


def custom_extra_functionality(n, snapshots, snakemake):
    _memory_hook()(n, snapshots, snakemake)
    k = add_netpos_constraints(n, snapshots)
    print(f"Core net-position limits added for {k} zones", flush=True)
