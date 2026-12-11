"""Capacity of the model's north->south cuts and what sits behind them."""
import pandas as pd
import pypsa

n = pypsa.Network("/home/coder/snap/C6_D4/2025-01-06/solved_grid.nc")
b = n.buses
de = b.index[(b.country == "DE") & (b.carrier == "AC")]
sets = {
    "SH+HH": [i for i in de if b.y[i] >= 53.6 and b.x[i] < 11.0] + ["DE0 3AC"],
    "SH only": [i for i in de if b.y[i] >= 53.6 and b.x[i] < 11.0],
    "NDS NW (56,36,18)": ["DE0 56AC", "DE0 36AC", "DE0 18AC"],
    "north DE (y>=52.1)": [i for i in de if b.y[i] >= 52.1],
}
for k, S in sets.items():
    S = set(S)
    L = n.lines[n.lines.bus0.isin(S) ^ n.lines.bus1.isin(S)]
    cap = (L.s_nom * L.s_max_pu)
    Lk = n.links[n.links.bus0.isin(S) ^ n.links.bus1.isin(S)]
    G = n.generators[n.generators.bus.isin(S)]
    cf = n.get_switchable_as_dense("Generator", "p_max_pu")[G.index].mean()
    res = G[G.carrier.isin(["onwind", "offwind-ac", "solar"])]
    print(f"\n{k}: buses {sorted(S)}")
    print(" lines out:", [(l.bus0, l.bus1, round(l.s_nom), l.s_max_pu) for _, l in L.iterrows()])
    print(" sum usable %.0f MW, thermal s_nom %.0f" % (cap.sum(), L.s_nom.sum()))
    print(" links:", [(l.bus0, l.bus1, l.p_nom) for _, l in Lk.iterrows()])
    print(" RES p_nom:", res.groupby("carrier").p_nom.sum().round(0).to_dict())
    print(" load mean MW: %.0f" % n.loads_t.p_set[n.loads.index[n.loads.bus.isin(S)]].sum(axis=1).mean())
for bus in ["DE0 44AC", "DE0 56AC", "DE0 37AC", "DE0 62AC", "DE0 36AC"]:
    G = n.generators[(n.generators.bus == bus) & n.generators.carrier.isin(["onwind", "offwind-ac", "solar"])]
    L = n.lines[(n.lines.bus0 == bus) | (n.lines.bus1 == bus)]
    print(bus, G.groupby("carrier").p_nom.sum().round(0).to_dict(), "lines", [(l.bus0, l.bus1, round(l.s_nom * l.s_max_pu)) for _, l in L.iterrows()])
