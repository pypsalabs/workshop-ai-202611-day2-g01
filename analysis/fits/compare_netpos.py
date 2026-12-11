"""Compare the test solves of test_netpos.py against the observed tuning weeks."""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
EC = ROOT / "analysis/data/external/energy_charts"
lim = pd.read_csv(ROOT / "data/backcast/inputs/border_limits_hourly.csv.gz", index_col=0, parse_dates=True)
cbet = pd.read_csv(EC / "cbet_de.csv", index_col=0, parse_dates=True).resample("h").mean()
NB = ["AT", "BE", "CH", "CZ", "DK1", "DK2", "FR", "NL", "PL"]
po = {z: pd.read_csv(EC / f"price_{z}.csv", index_col=0, parse_dates=True).iloc[:, 0].resample("h").mean() for z in NB}
modes = sys.argv[2:] if len(sys.argv) > 2 else ["base", "netpos"]
for week in sys.argv[1].split(","):
    obs = pd.read_csv(ROOT / f"data/backcast/observed_tuning/{week}.csv", index_col=0, parse_dates=True)
    o = obs.price_eur_mwh
    hp = o > 120
    co = pd.concat([(po[z].reindex(o.index) - o).abs() < 0.5 for z in NB], axis=1)
    co.columns = NB
    print(f"\n=== {week}  observed: mean {o.mean():.1f} std {o.std():.1f}; coupled any {co.any(axis=1).mean():.2f}; "
          f"CH {co.CH.mean():.2f} FR {co.FR.mean():.2f}; high-price h {hp.sum()}, obs net import there {cbet.reindex(o.index[hp])['sum'].mean()*1e3:.0f}")
    for mode in modes:
        d = pd.read_csv(f"/tmp/netpos_{week}_{mode}.csv", index_col=0, parse_dates=True).reindex(o.index)
        p = d.DE
        cm = pd.concat([(d[z] - p).abs() < 0.5 for z in NB if z in d], axis=1)
        cm.columns = [z for z in NB if z in d]
        l = lim.reindex(o.index)
        binding = {z: ((d[f"np_{z}"] >= l[f"maxNetPos_{z}"] - 1) | (d[f"np_{z}"] <= l[f"minNetPos_{z}"] + 1)).mean()
                   for z in ["DE", "FR", "NL", "AT", "BE"]}
        print(f"{mode:7s} MAE {(p-o).abs().mean():5.2f}  bias {(p-o).mean():+6.2f}  std {p.std():5.1f}  "
              f"MAE(hp) {(p-o)[hp].abs().mean():5.1f}  import(hp) {d.DE_import[hp].mean():6.0f}  "
              f"coupled any {cm.any(axis=1).mean():.2f} CH {cm.CH.mean():.2f} FR {cm.FR.mean():.2f}  "
              f"shed MWh {d.shed.sum():.0f}  np at limit " + " ".join(f"{k}{v:.2f}" for k, v in binding.items()))
