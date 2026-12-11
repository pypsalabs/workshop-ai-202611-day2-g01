"""Compare model dispatch (market run) with measured German generation (Energy-Charts) in the training weeks."""
import json, pandas as pd, pypsa
pd.set_option("display.width", 200)
MAP = {"Fossil brown coal / lignite":"lignite","Fossil hard coal":"coal","Fossil gas":"gas","Fossil oil":"oil",
       "Biomass":"biomass","Wind offshore":"offwind","Wind onshore":"onwind","Solar":"solar","Hydro Run-of-River":"ror",
       "Cross border electricity trading":"net_import","Load":"load","Hydro pumped storage":"PHS_gen","Waste":"waste"}
CMAP = {"CCGT":"gas","OCGT":"gas","offwind-ac":"offwind","offwind-dc":"offwind"}
for w, f in [("2025-01-06","pp_2025-01-04.json"),("2025-06-23","pp_2025-06-21.json")]:
    d = json.load(open(f"analysis/data/{f}"))
    t = pd.to_datetime(d["unix_seconds"], unit="s")
    obs = pd.DataFrame({MAP[p["name"]]: p["data"] for p in d["production_types"] if p["name"] in MAP}, index=t).astype(float)
    obs = obs.groupby(obs.index.floor("h")).mean()
    n = pypsa.Network(f"results/de-backcast-2025/backcast/weeks/{w}/solved_market.nc")
    g = n.generators; de = g.index[g.bus.map(n.buses.country)=="DE"]
    mod = n.generators_t.p[de].T.groupby(g.carrier[de].replace(CMAP)).sum().T
    su = n.storage_units; sde = su.index[su.bus.map(n.buses.country)=="DE"]
    mod["PHS_gen"] = n.storage_units_t.p[sde].clip(lower=0).sum(axis=1)
    pr = pd.read_csv(f"results/de-backcast-2025/backcast/weeks/{w}/predictions.csv", index_col=0, parse_dates=True)
    idx = pr.index
    o = obs.reindex(idx)/1e3; m = mod.reindex(idx)/1e3
    cols = ["lignite","coal","gas","oil","biomass","waste","onwind","offwind","solar","ror","PHS_gen","net_import","load"]
    tab = pd.DataFrame({"obs_mean":o.reindex(columns=cols).mean(),"model_mean":m.reindex(columns=cols).mean(),
                        "obs_max":o.reindex(columns=cols).max(),"model_max":m.reindex(columns=cols).max()}).round(1)
    print("=====", w, "(GW, scored hours; model wind/solar = dispatched after market curtailment)"); print(tab)
    load = n.loads_t.p_set.T.groupby(n.loads.bus.map(n.buses.country)).sum().T["DE"].reindex(idx)/1e3
    print("model DE load mean", round(load.mean(),1), " obs load mean", round(o.load.mean(),1))
