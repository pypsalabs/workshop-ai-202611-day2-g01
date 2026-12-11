"""Summary figure of the price diagnosis (pkg2_all, 11 tuning weeks)."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "workshop/plotstyle"))
import studystyle as st
st.use()
d = pd.read_csv(ROOT / "analysis/diag/price_diag_hourly.csv", index_col=0, parse_dates=True)
loc = d.index.tz_localize("UTC").tz_convert("Europe/Berlin"); d["h"] = loc.hour
summer = d.week.isin(["2025-04-07", "2025-05-12", "2025-06-23", "2025-07-14", "2025-08-11"])
OBS, MOD = "#222222", "#0072B2"
fig, axs = plt.subplots(2, 2, figsize=(11.2, 6.8))
# a: mean daily profile
ax = axs[0, 0]
for m, lab, ls in [(summer, "Apr-Aug", "-"), (~summer, "Jan-Mar, Oct-Dec", "--")]:
    x = d[m]
    ax.plot(x.price_obs.groupby(x.h).mean(), color=OBS, lw=1.4, ls=ls)
    ax.plot(x.price_model.groupby(x.h).mean(), color=MOD, lw=1.4, ls=ls)
    ax.annotate(f"observed, {lab}", (23, x.price_obs[x.h == 23].mean()), xytext=(4, 0), textcoords="offset points", fontsize=7.5, va="center")
    ax.annotate(f"model, {lab}", (23, x.price_model[x.h == 23].mean()), xytext=(4, -8 if ls == "-" else 6), textcoords="offset points", fontsize=7.5, va="center")
ax.set_xlim(0, 31); ax.set_xticks(range(0, 24, 3))
ax.set_title("Mean day-ahead price DE-LU by local hour, EUR/MWh", loc="left")
# b: std per week
ax = axs[0, 1]
g = d.groupby("week"); x = np.arange(g.ngroups)
ax.bar(x - 0.2, g.price_obs.std(), 0.38, color=OBS, linewidth=0, zorder=2)
ax.bar(x + 0.2, g.price_model.std(), 0.38, color=MOD, linewidth=0, zorder=2)
ax.set_xticks(x, [w[5:] for w in g.groups])
st.legend_squares(ax, [(OBS, "observed"), (MOD, "model")], loc="upper right")
ax.set_title("Hourly price standard deviation per tuning week, EUR/MWh", loc="left")
# c: dispatch error by technology and price band
ax = axs[1, 0]
techs = [("lignite", "Lignite"), ("hard coal", "Coal"), ("gas", "Gas"), ("hydro", "Hydro"), ("pumped storage", "Storage"),
         ("wind onshore", "Onshore wind"), ("wind offshore", "Offshore wind"), ("solar", "Solar"), ("net import", "Other")]
band = pd.cut(d.price_obs, [-1e9, 40, 120, 1e9], labels=["observed price < 40", "40-120", "> 120"])
diff = pd.DataFrame({t: (d[f"m_{t}"] - d[f"o_{t}"]).groupby(band, observed=True).mean() / 1e3 for t, _ in techs})
w = 0.8 / len(diff.columns)
for i, (t, grp) in enumerate(techs):
    col = st.NEUTRAL if t == "net import" else st.GROUPS[grp]
    ax.bar(np.arange(3) + (i - 4) * w, diff[t], w, color=col, linewidth=0, zorder=2)
ax.axhline(0, color="#222222", lw=0.8)
ax.set_xticks(range(3), diff.index)
st.legend_squares(ax, [(st.NEUTRAL if t == "net import" else st.GROUPS[g], t) for t, g in techs], loc="lower left", ncol=3, fontsize=7.5)
ax.set_ylim(-11, 9)
ax.set_title("German dispatch, model minus observed, by price band, GW", loc="left")
# d: coupling share
ax = axs[1, 1]
Z = ["AT", "BE", "CH", "CZ", "DK1", "DK2", "FR", "NL", "PL"]
cm = pd.concat([(d[f"p_{z}"] - d.p_DE).abs() < 0.5 for z in Z], axis=1).any(axis=1).groupby(d.week).mean() * 100
co = pd.concat([(d[f"po_{z}"] - d.price_obs).abs() < 0.5 for z in Z], axis=1).any(axis=1).groupby(d.week).mean() * 100
ax.bar(x - 0.2, co, 0.38, color=OBS, linewidth=0, zorder=2)
ax.bar(x + 0.2, cm, 0.38, color=MOD, linewidth=0, zorder=2)
ax.set_xticks(x, [w[5:] for w in g.groups]); ax.set_ylim(0, 115)
st.legend_squares(ax, [(OBS, "observed"), (MOD, "model")], loc="upper right", ncol=2)
ax.set_title("Hours with DE price equal to a neighbour (±0.5 EUR), %", loc="left")
fig.savefig(ROOT / "analysis/diag/price_diagnosis.png", dpi=300)
