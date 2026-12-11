"""Binding lines in hours with model curtailment, grid run, tuning weeks."""
import pandas as pd
import pypsa
import sys

SNAP = "/home/coder/snap/C6_D4"
WEEKS = sys.argv[1:] or ["2025-01-06", "2025-02-10", "2025-04-07", "2025-05-12", "2025-06-23",
                         "2025-08-11", "2025-11-10", "2025-12-08"]
h = pd.read_csv("analysis/diag/curt_model_bus_hourly.csv.gz", index_col=[0, 1], parse_dates=[1])
out = []
for w in WEEKS:
    n = pypsa.Network(f"{SNAP}/{w}/solved_grid.nc")
    hw = h.loc[w]
    tot = hw.sum(axis=1)
    hrs = tot.index[tot > 500]
    cap = n.lines.s_nom * n.lines.s_max_pu
    load = n.lines_t.p0.loc[hrs].abs() / cap
    binding = (load >= 0.99).mean()
    de = n.buses.country == "DE"
    L = n.lines.assign(share=binding, b0=n.lines.bus0, b1=n.lines.bus1,
                       y0=n.lines.bus0.map(n.buses.y), x0=n.lines.bus0.map(n.buses.x),
                       y1=n.lines.bus1.map(n.buses.y), x1=n.lines.bus1.map(n.buses.x))
    L = L[(L.share > 0.2)]
    # direction of mean flow in those hours: from -> to
    f = n.lines_t.p0.loc[hrs, L.index].mean()
    L["frm"] = [a if v > 0 else b for a, b, v in zip(L.b0, L.b1, f)]
    L["to"] = [b if v > 0 else a for a, b, v in zip(L.b0, L.b1, f)]
    L["cap_mw"] = cap[L.index].round(0)
    L["week"] = w
    L["n_hours"] = len(hrs)
    out.append(L[["week", "n_hours", "frm", "to", "cap_mw", "share"]])
    # DE-internal DC links
    dl = n.links[n.links.bus0.map(de) & n.links.bus1.map(de)]
    if len(dl):
        lp = n.links_t.p0.loc[hrs, dl.index].abs() / (dl.p_nom * dl.p_max_pu)
        print(w, "DE DC links binding share", (lp >= 0.99).mean().round(2).to_dict())
    print(w, len(hrs), "curt hours", flush=True)
o = pd.concat(out)
o.to_csv("analysis/diag/curt_binding_lines.csv")
pd.set_option("display.width", 200)
print(o.sort_values(["week", "share"], ascending=[True, False]).round(2).to_string())
