"""Classify observed curtailment sites into regions/technology (name-based)."""
import pandas as pd

r = pd.read_csv("analysis/diag/curt_obs_sites.csv")
SOUTH_AVA = ["Twistetal", "Dipperz", "Gießen", "Elsen"]


def classify(name, tso):
    if "OWP" in name and tso == "50Hertz":
        return "Offshore Baltic", "offwind"
    # TenneT renamed its offshore converter sites from Aug 2025: "OWP UW X" -> "UW X"
    if "OWP" in name or name in ("UW Büttel", "UW Diele", "UW Dörpen-West", "UW Emden-Ost"):
        site = ("Büttel" if "Büttel" in name else "Diele/Dörpen" if ("Diele" in name or "Dörpen" in name)
                else "Emden")
        return ("Offshore Büttel" if "Büttel" in name else "Offshore Ems/Jade"), "offwind"
    sol = "PV" in name or "PHOTOVOLTAIK" in name
    if name.startswith("BAG"):  # Bavarian NWAK clusters: mostly PV (no tech in data)
        return "South/West", "solar*"
    if name.startswith("AMP") or name.startswith("TTG") or any(s in name for s in SOUTH_AVA):
        return "South/West", "solar" if sol else "onwind"
    if name.startswith("50H"):
        return "50Hertz NE", "solar" if sol else "onwind"
    if name.startswith("SHN") or name.startswith("WP ") and "Emsland" not in name or "Büttel" in name:
        return "SH+HH", "onwind"
    return "Lower Saxony", "onwind"


r[["region", "tech"]] = [classify(a, b) for a, b in zip(r.BETROFFENE_ANLAGE, r.ANWEISENDER_UENB)]
r["gwh"] = r.mwh_w / 1e3
r.to_csv("analysis/diag/curt_obs_sites_classified.csv", index=False)
print(r.pivot_table(index="week", columns=["region", "tech"], values="gwh", aggfunc="sum").round(0).fillna(0).to_string())
# offshore North Sea by connection point
o = r[r.region.str.startswith("Offshore") & (r.region != "Offshore Baltic")].copy()
o["cp"] = o.BETROFFENE_ANLAGE.str.replace("OWP ", "").str.replace("UW ", "")
print(o.pivot_table(index="week", columns="cp", values="gwh", aggfunc="sum").round(0).fillna(0).to_string())
