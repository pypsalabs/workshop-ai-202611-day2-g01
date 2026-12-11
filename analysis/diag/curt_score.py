"""Curtailment metric (as compute_metrics.py) for a re-solved grid network vs the snapshot market run."""
import sys

import pandas as pd
import pypsa

CARR = ["solar", "solar-hsat", "onwind", "offwind-ac", "offwind-dc", "offwind-float"]


def curt(n):
    g = n.generators.index[n.generators.carrier.isin(CARR) & (n.generators.bus.map(n.buses.country) == "DE")]
    av = n.get_switchable_as_dense("Generator", "p_max_pu")[g] * n.generators.p_nom[g]
    return (av - n.generators_t.p[g]).clip(lower=0).sum(axis=1), (av - n.generators_t.p[g]).clip(lower=0)


week, fn = sys.argv[1], sys.argv[2]
g = pypsa.Network(fn)
m = pypsa.Network(f"/home/coder/snap/C6_D4/{week}/solved_market.nc")
start = pd.Timestamp(week).tz_localize("Europe/Berlin").tz_convert("UTC").tz_localize(None)
cg, per = curt(g)
cm, _ = curt(m)
model = (cg - cm).clip(lower=0)[g.snapshots >= start]
obs = pd.read_csv(f"data/backcast/observed_tuning/{week}.csv", index_col=0, parse_dates=True).curtailment_mw
obs = obs.reindex(model.index)
day = model.index.tz_localize("UTC").tz_convert("Europe/Berlin").date
d = pd.DataFrame({"m": model, "o": obs}).groupby(day).sum() / 1e3
print(f"{week} {fn.split('/')[-1]}: model {model.sum()/1e3:.0f} GWh, observed {obs.sum()/1e3:.0f}, daily MAE {(d.m-d.o).abs().mean():.1f}")
e = per[g.snapshots >= start].T.groupby([g.generators.bus, g.generators.carrier]).sum().T.sum() / 1e3
print(" grid-run curtailment by bus/carrier GWh:", e[e > 3].round(0).sort_values(ascending=False).to_dict())
