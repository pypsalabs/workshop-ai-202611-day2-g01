"""Test lever: German onwind/solar p_nom redistributed to state totals (grid run re-solve).

National p_nom and the hourly national available power per carrier are kept, so
the market run (one German node) is unchanged; only the grid run is re-solved.
State targets: approximate end-2024 MaStR/WindGuard values in GW (from memory,
to be replaced by a MaStR extract before use in calibrate()).
Usage: curt_test_states.py <week> [out_tag] [s_max_pu_de]
"""
import sys

import geopandas as gpd
import pandas as pd
import pypsa

TARGET = {
    "onwind": {"NI": 12.5, "BB": 8.9, "SH": 8.6, "NW": 7.8, "ST": 5.4, "RP": 4.0, "MV": 3.8,
               "HE": 2.7, "BY": 2.6, "TH": 1.9, "BW": 1.8, "SN": 1.4, "SL": 0.5, "HB": 0.2,
               "HH": 0.1, "BE": 0.01},
    "solar": {"BY": 25.0, "BW": 10.7, "NW": 10.5, "NI": 8.5, "BB": 6.8, "ST": 4.9, "RP": 4.0,
              "HE": 3.8, "SN": 3.7, "MV": 3.6, "SH": 3.0, "TH": 2.6, "SL": 0.9, "BE": 0.4,
              "HH": 0.1, "HB": 0.1},
}
NAMES = {"DEF": "SH", "DE9": "NI", "DE6": "HH", "DE5": "HB", "DE8": "MV", "DE4": "BB", "DE3": "BE",
         "DEE": "ST", "DED": "SN", "DEG": "TH", "DEA": "NW", "DE7": "HE", "DEB": "RP", "DEC": "SL",
         "DE1": "BW", "DE2": "BY"}
SNAP = "/home/coder/snap/C6_D4"


def weights():
    reg = gpd.read_file("resources/de-backcast-2025/onshore_regions.geojson").set_index("name")
    reg = reg[reg.index.str.startswith("DE")].to_crs(3035)
    nuts = gpd.read_file("resources/de-backcast-2025/nuts3_shapes.geojson")
    nuts = nuts[nuts["index"].astype(str).str.startswith("DE")].copy()
    nuts["state"] = nuts["index"].astype(str).str[:3].map(NAMES)
    st = nuts.dissolve("state").to_crs(3035).reset_index()[["state", "geometry"]]
    ov = gpd.overlay(reg.reset_index(), st, how="intersection")
    ov["a"] = ov.area
    ov["w"] = ov.a / ov.groupby("name").a.transform("sum")
    return ov.pivot_table(index="name", columns="state", values="w", aggfunc="sum").fillna(0)


def apply(n, W):
    pmax = n.generators_t.p_max_pu
    for carrier, tgt in TARGET.items():
        g = n.generators[(n.generators.carrier == carrier) & n.generators.bus.str.startswith("DE0")]
        tgt = pd.Series(tgt)
        # model p_nom per state (area-weighted)
        pn_bus = g.groupby("bus").p_nom.sum()
        Wb = W.reindex(pn_bus.index).fillna(0)
        model_state = Wb.mul(pn_bus, axis=0).sum()
        f_state = (tgt / tgt.sum() * pn_bus.sum()) / model_state
        f_bus = (Wb * f_state.reindex(Wb.columns).fillna(1)).sum(axis=1)
        old_av = (pmax[g.index] * g.p_nom).sum(axis=1)
        new_pnom = g.p_nom * g.bus.map(f_bus)
        new_pnom *= g.p_nom.sum() / new_pnom.sum()
        new_av = (pmax[g.index] * new_pnom).sum(axis=1)
        ratio = (old_av / new_av).fillna(1)
        n.generators.loc[g.index, "p_nom"] = new_pnom
        pmax.loc[:, g.index] = pmax[g.index].mul(ratio, axis=0).clip(upper=1)
        print(carrier, "state factors", f_state.round(2).to_dict(), "| avail ratio range",
              round(ratio.min(), 3), round(ratio.max(), 3))


if __name__ == "__main__":
    week = sys.argv[1]
    tag = sys.argv[2] if len(sys.argv) > 2 else "states"
    n = pypsa.Network(f"{SNAP}/{week}/solved_grid.nc")
    if tag != "base":
        apply(n, weights())
    if len(sys.argv) > 3:  # optional s_max_pu of German AC lines
        de = n.buses.country == "DE"
        idx = n.lines.index[n.lines.bus0.map(de) & n.lines.bus1.map(de)]
        n.lines.loc[idx, "s_max_pu"] = float(sys.argv[3])
    n.optimize(solver_name="highs", transmission_losses=2,
               solver_options={"solver": "ipm", "run_crossover": "on", "threads": 4})
    n.export_to_netcdf(f"/home/coder/snap/test_{tag}_{week}_grid.nc")
