import pandas as pd, pypsa
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
for w in ["2025-01-06","2025-06-23"]:
    n = pypsa.Network(f"results/de-backcast-2025/backcast/weeks/{w}/solved_market.nc")
    b = n.buses[n.buses.carrier=="AC"]
    mp = n.buses_t.marginal_price[b.index].T.groupby(b.country).mean().T
    print(w, "mean price per country\n", mp.mean().round(1).to_dict())
    print("hours where DE price == max(neighbours)+-1:", int(((mp.drop(columns=["DE","LU"]).sub(mp.DE,axis=0)).abs().min(axis=1)<1).sum()), "of", len(mp))
    # cross-border lines utilisation
    l = n.lines; c0=l.bus0.map(n.buses.country); c1=l.bus1.map(n.buses.country)
    xb = l.index[(c0!=c1)]
    cap = (l.s_nom*l.s_max_pu)[xb]
    lo = (n.lines_t.p0[xb].abs()/cap)
    pair = c0[xb]+"-"+c1[xb]
    print("cross-border capacity GW by pair:", (cap.groupby(pair).sum()/1e3).round(1).to_dict())
    print("share of hours at limit by pair:", (lo>0.99).T.groupby(pair).any().T.mean().round(2).to_dict())
    print(mp.iloc[48:72:3].round(0))
