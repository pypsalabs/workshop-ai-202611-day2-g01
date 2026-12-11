"""What runs north of the congestion while the grid run curtails (May, June, Jan)."""
import pandas as pd
import pypsa
import sys

SNAP = "/home/coder/snap/C6_D4"
h = pd.read_csv("analysis/diag/curt_model_bus_hourly.csv.gz", index_col=[0, 1], parse_dates=[1])
NORTH = None
for w in sys.argv[1:]:
    g = pypsa.Network(f"{SNAP}/{w}/solved_grid.nc")
    m = pypsa.Network(f"{SNAP}/{w}/solved_market.nc")
    b = g.buses
    north = b.index[(b.country == "DE") & (b.carrier == "AC") & (b.y >= 52.1) & (b.x < 11.0)]
    hw = h.loc[w]
    tot = hw.sum(axis=1)
    hrs = tot.index[tot > 500]
    print(f"\n== {w}: {len(hrs)} h with model curtailment > 0.5 GW, mean {tot[hrs].mean():.0f} MW")
    price = m.buses_t.marginal_price["DE0 56AC"].loc[hrs]
    print("market price in those hours: mean %.1f, share <=1 EUR: %.2f" % (price.mean(), (price <= 1).mean()))
    gn = g.generators
    for name, n in (("grid", g), ("market", m)):
        G = n.generators[n.generators.bus.isin(north)]
        p = n.generators_t.p.loc[hrs, G.index].T.groupby(G.carrier).sum().T.mean()
        pmin = (n.get_switchable_as_dense("Generator", "p_min_pu").loc[hrs, G.index] * G.p_nom).T.groupby(G.carrier).sum().T.mean()
        print(name, "north gen MW (mean):", p.round(0)[p.abs() > 50].to_dict())
        print(name, "north p_min floor MW:", pmin.round(0)[pmin > 50].to_dict())
        su = n.storage_units[n.storage_units.bus.isin(north)]
        if len(su):
            print(name, "north storage p MW:", n.storage_units_t.p.loc[hrs, su.index].sum(axis=1).mean().round(0))
        # curtailment by carrier, whole DE
    # where curtailed in grid run, by carrier and bus
    G = g.generators[g.generators.carrier.isin(["solar", "solar-hsat", "onwind", "offwind-ac"]) & (g.generators.bus.map(b.country) == "DE")]
    av = g.get_switchable_as_dense("Generator", "p_max_pu").loc[hrs, G.index] * G.p_nom
    c = (av - g.generators_t.p.loc[hrs, G.index]).clip(lower=0)
    cc = c.T.groupby([G.bus, G.carrier]).sum().T.sum() / 1e3
    print("grid-run curtailment GWh in these hours by bus/carrier:", cc[cc > 2].round(0).sort_values(ascending=False).to_dict())
    hour = pd.Series(hrs.hour).value_counts().sort_index()
    print("UTC hour histogram:", hour.to_dict())
    # cross-border flows into north buses (lines/links with one end abroad)
    L = g.lines[(g.lines.bus0.isin(north) | g.lines.bus1.isin(north))]
    L = L[L.bus0.map(b.country) != L.bus1.map(b.country)]
    for name, n in (("grid", g), ("market", m)):
        imp = 0
        for comp, df, p0 in (("lines", n.lines, n.lines_t.p0), ("links", n.links, n.links_t.p0)):
            x = df[(df.bus0.map(n.buses.country) != df.bus1.map(n.buses.country))]
            x = x[(x.bus0.map(n.buses.country) == "DE") | (x.bus1.map(n.buses.country) == "DE")]
            if not len(x):
                continue
            sign = pd.Series([-1 if b0.startswith("DE") else 1 for b0 in x.bus0], index=x.index)
            imp += (p0.loc[hrs, x.index] * sign).sum(axis=1).mean()
        print(name, "DE net import MW:", round(imp))
