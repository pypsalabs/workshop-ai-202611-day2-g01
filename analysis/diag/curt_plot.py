"""Figure: observed vs model TSO curtailment per region, winter and spring/summer tuning weeks."""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(next(p for p in [Path.cwd(), *Path.cwd().parents]
                            if (p / "workshop/plotstyle").is_dir()) / "workshop/plotstyle"))
import studystyle as st

st.use()
obs = pd.read_csv("analysis/diag/curt_obs_sites_classified.csv")
mod = pd.read_csv("analysis/diag/curt_model_regions.csv")
ORDER = ["Offshore Büttel", "Offshore Ems/Jade", "Offshore Baltic", "SH+HH", "Lower Saxony",
         "50Hertz NE", "South/West"]
LABEL = ["Offshore\nvia Büttel", "Offshore via\nDiele/Dörpen/\nEmden", "Offshore\nBaltic",
         "Onshore\nSH + HH", "Onshore Lower\nSaxony + N-NRW", "Onshore\n50Hertz", "South\n/ West"]
SETS = {"Jan, Feb, Nov, Dec weeks": ["2025-01-06", "2025-02-10", "2025-11-10", "2025-12-08"],
        "Apr, May, Jun, Aug weeks": ["2025-04-07", "2025-05-12", "2025-06-23", "2025-08-11"]}
fig, axes = plt.subplots(2, 1, figsize=(7.2, 5.6), sharex=True)
x = np.arange(len(ORDER))
for ax, (title, weeks) in zip(axes, SETS.items()):
    o = obs[obs.week.isin(weeks)].groupby("region").gwh.sum().reindex(ORDER).fillna(0)
    m = mod[mod.week.isin(weeks)].groupby("region").gwh.sum().reindex(ORDER).fillna(0)
    st.bars(ax, x - 0.2, o.values, color="#222222", width=0.38)
    st.bars(ax, x + 0.2, m.values, color="#0072B2", width=0.38)
    ax.set_title(f"TSO curtailment in Germany by region, 2025, GWh: {title} "
                 f"(observed {o.sum():.0f}, model {m.sum():.0f})", loc="left", fontsize=9)
    ax.set_ylim(0, max(o.max(), m.max()) * 1.15)
st.legend_squares(axes[0], [("#222222", "Observed (netztransparenz, by site)"),
                            ("#0072B2", "Model (grid minus market run)")], loc="upper right")
axes[1].set_xticks(x, LABEL, fontsize=7.5)
fig.savefig("analysis/diag/curtailment_regions.png", dpi=300)
