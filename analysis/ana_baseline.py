"""Quick diagnostics of the solved baseline weeks (not part of the workflow)."""

import pandas as pd
import pypsa

pd.set_option("display.width", 220)
pd.set_option("display.max_rows", 300)
pd.set_option("display.max_columns", 40)

R = "results/de-backcast-2025/backcast/weeks"

for w in ["2025-01-06", "2025-06-23"]:
    n = pypsa.Network(f"{R}/{w}/solved_market.nc")
    g = n.generators.copy()
    g["country"] = g.bus.map(n.buses.country)
    print("=====", w)
    if w == "2025-01-06":
        de = g[g.country == "DE"]
        print(
            de.groupby("carrier").agg(
                p_nom=("p_nom", "sum"),
                mc_min=("marginal_cost", "min"),
                mc_max=("marginal_cost", "max"),
                eff=("efficiency", "mean"),
                n=("p_nom", "size"),
            )
        )
        print("committable", g.committable.any())
        print("time-varying marginal cost:", n.generators_t.marginal_cost.shape)
        print("time-varying p_min_pu:", n.generators_t.p_min_pu.shape)
        su = n.storage_units
        print(su.groupby([su.bus.map(n.buses.country), "carrier"])[["p_nom", "max_hours"]].agg({"p_nom": "sum", "max_hours": "mean"}))
        print("links", n.links.carrier.value_counts().to_dict())
        print("lines s_max_pu", n.lines.s_max_pu.unique()[:5])
        print("other countries' mc by carrier")
        print(g.groupby(["country", "carrier"]).marginal_cost.agg(["min", "max"]).round(1).unstack(0).T.to_string())
    disp = n.generators_t.p.T.groupby([g.country, g.carrier]).sum().T / 1e3
    print("mean dispatch GW per country x carrier")
    print(disp.mean().unstack().round(2).fillna(""))
    de = g[g.country == "DE"]
    av = (
        n.get_switchable_as_dense("Generator", "p_max_pu")[de.index] * de.p_nom
    ).T.groupby(de.carrier).sum().T / 1e3
    print("DE availability GW\n", av.agg(["mean", "max"]).round(1))
    load = n.loads_t.p_set.T.groupby(n.loads.bus.map(n.buses.country)).sum().T / 1e3
    print("load GW\n", load.agg(["mean", "max", "min"]).round(1))
    # price setting technology in DE
    price = n.buses_t.marginal_price[n.buses.index[(n.buses.country == "DE") & (n.buses.carrier == "AC")]].mean(axis=1)
    print("DE price distribution", price.round(0).value_counts().head(15).to_dict())
    # net imports into DE zone via links/lines crossing border
    for c in ["Link", "Line"]:
        df = n.static(c)
        if df.empty:
            continue
        c0 = df.bus0.map(n.buses.country)
        c1 = df.bus1.map(n.buses.country)
        p0 = n.dynamic(c)["p0"]
        out = p0.loc[:, df.index[(c0.isin(["DE", "LU"])) & (~c1.isin(["DE", "LU"]))]].sum(axis=1)
        inn = p0.loc[:, df.index[(~c0.isin(["DE", "LU"])) & (c1.isin(["DE", "LU"]))]].sum(axis=1)
        net = (inn - out) / 1e3
        print(c, "net import DE GW mean/min/max", round(net.mean(), 2), round(net.min(), 1), round(net.max(), 1))

    # where does the grid run curtail?
    ng = pypsa.Network(f"{R}/{w}/solved_grid.nc")
    gg = ng.generators[ng.generators.carrier.isin(["onwind", "offwind-ac", "offwind-dc", "solar", "solar-hsat"])]
    gg = gg[gg.bus.map(ng.buses.country) == "DE"]
    av = ng.get_switchable_as_dense("Generator", "p_max_pu")[gg.index] * gg.p_nom
    cu = (av - ng.generators_t.p[gg.index]).clip(lower=0)
    print("grid run curtailment GWh by carrier", (cu.sum().groupby(gg.carrier).sum() / 1e3).round(0).to_dict())
    bus_cu = cu.sum().groupby(gg.bus).sum().sort_values(ascending=False) / 1e3
    xy = ng.buses.loc[bus_cu.index[:15], ["x", "y"]].round(1)
    print("top buses curtailment GWh\n", pd.concat([bus_cu.head(15).round(0), xy], axis=1))
    # storage behaviour
    su = n.storage_units_t.p.T.groupby([n.storage_units.bus.map(n.buses.country), n.storage_units.carrier]).sum().T / 1e3
    print("storage dispatch GW mean / max / min\n", su.agg(["mean", "max", "min"]).round(1).T)
    lines = ng.lines
    load = (ng.lines_t.p0.abs() / (lines.s_nom * lines.s_max_pu)).max()
    print("lines at limit (>99%) at least once:", int((load > 0.99).sum()), "of", len(lines))
