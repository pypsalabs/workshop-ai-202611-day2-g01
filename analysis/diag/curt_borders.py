"""Net import into DE per neighbour, grid vs market run, in model-curtailment hours."""
import pandas as pd
import pypsa
import sys

SNAP = "/home/coder/snap/C6_D4"
h = pd.read_csv("analysis/diag/curt_model_bus_hourly.csv.gz", index_col=[0, 1], parse_dates=[1])
for w in sys.argv[1:]:
    tot = h.loc[w].sum(axis=1)
    hrs = tot.index[tot > 500]
    res = {}
    for name in ("grid", "market"):
        n = pypsa.Network(f"{SNAP}/{w}/solved_{name}.nc")
        c = n.buses.country
        r = {}
        for df, p0 in ((n.lines, n.lines_t.p0), (n.links, n.links_t.p0)):
            x = df[(df.bus0.map(c) != df.bus1.map(c)) & ((df.bus0.map(c) == "DE") | (df.bus1.map(c) == "DE"))]
            for i, row in x.iterrows():
                other = c[row.bus1] if c[row.bus0] == "DE" else c[row.bus0]
                s = -1 if c[row.bus0] == "DE" else 1
                r[other] = r.get(other, 0) + (s * p0.loc[hrs, i]).mean()
        res[name] = pd.Series(r)
    d = pd.DataFrame(res).round(0)
    d["diff"] = d.grid - d.market
    print(w, len(hrs), "h\n", d.T.to_string())
