"""
Model Core net positions per zone (pkg2_all market snapshots, 11 tuning weeks,
scored hours) vs. JAO maxNetPos/minNetPos: how often would a per-zone
net-position constraint bind? Read-only.
"""
from pathlib import Path
import numpy as np
import pandas as pd
import pypsa

ROOT = Path(__file__).resolve().parents[2]
SNAP = Path("/home/coder/snap/pkg2_all")
hourly = pd.read_csv(ROOT / "data/backcast/inputs/border_limits_hourly.csv.gz", index_col=0, parse_dates=True)
CORE = ["AT", "BE", "CZ", "FR", "NL", "PL", "DE"]


def zone(n, b):
    c = n.buses.at[b, "country"]
    return "DE" if c in ("DE", "LU") else ("DK2" if c == "DK" and n.buses.at[b, "x"] > 11 else ("DK1" if c == "DK" else c))


def netpos(n):
    """Core net position per zone (MW, + = export) from the border links."""
    L = n.links[n.links.index.str.endswith(" border")]
    z0 = L.bus0.map(lambda b: zone(n, b)); z1 = L.bus1.map(lambda b: zone(n, b))
    out = {}
    for z in CORE:
        s = pd.Series(0.0, index=n.snapshots)
        for name in L.index:
            if z0[name] == z and z1[name] in CORE:
                s += n.links_t.p0[name]
            elif z1[name] == z and z0[name] in CORE:
                s -= n.links_t.p0[name]
        out[z] = s
    return pd.DataFrame(out)


if __name__ == "__main__":
    rows = []
    for w in sorted(p.name for p in SNAP.iterdir() if p.is_dir()):
        n = pypsa.Network(SNAP / w / "solved_market.nc")
        npos = netpos(n)
        sns = npos.index[48:]
        h = hourly.reindex(sns)
        for z in CORE:
            mx, mn = h[f"maxNetPos_{z}"], h[f"minNetPos_{z}"]
            v = npos.loc[sns, z]
            rows.append(dict(week=w, zone=z, mean=v.mean(),
                             over_max=(v > mx + 1).mean(), under_min=(v < mn - 1).mean(),
                             excess_mean=(np.maximum(v - mx, 0) + np.maximum(mn - v, 0)).mean()))
    df = pd.DataFrame(rows)
    print(df.pivot(index="week", columns="zone", values="over_max").round(2).to_string())
    print(df.pivot(index="week", columns="zone", values="under_min").round(2).to_string())
    print(df.pivot(index="week", columns="zone", values="excess_mean").round(0).to_string())
