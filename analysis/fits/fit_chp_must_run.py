"""Lever C1: fit the CHP must-run floor of German fossil plants vs daily temperature.

Model per carrier (hourly floor, GW):  P_mr(T) = a + c * max(0, T0 - T)
with T the daily mean German temperature (data/backcast/inputs/temperature_de_daily.csv,
from analysis/fits/temperature_de.py). a, c from a linear quantile regression
(tau = 0.05) on hourly Energy-Charts public net generation 2025; T0 by grid search
(minimum pinball loss). All of September is excluded. Leave-one-month-out (LOMO)
validation over the 11 remaining months.

Usage: pixi run python -I analysis/fits/fit_chp_must_run.py
"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm
import warnings

warnings.filterwarnings("ignore", module="statsmodels")

ROOT = Path(__file__).resolve().parents[2]
EC = ROOT / "analysis/data/external/energy_charts"
INP = ROOT / "data/backcast/inputs"
FIG = ROOT / "analysis/fits/figures/chp_must_run.png"
sys.path.insert(0, str(ROOT / "workshop/plotstyle"))
import studystyle as st  # noqa: E402

TAU = 0.05
T0_GRID = np.arange(8.0, 22.01, 0.5)
CARRIERS = {  # Energy-Charts column -> label, model carriers
    "Fossil gas": ("gas", "CCGT"),
    "Fossil hard coal": ("hard coal", "coal"),
    "Fossil brown coal / lignite": ("lignite", "lignite"),
}


def load():
    g = pd.read_csv(EC / "public_power_de.csv", index_col=0, parse_dates=True)
    p = pd.read_csv(EC / "price_DE-LU.csv", index_col=0, parse_dates=True)["price_eur_mwh"]
    p = p.resample("h").mean()  # quarter-hourly from Oct 2025 -> hourly
    g = g.resample("h").mean()
    t = pd.read_csv(INP / "temperature_de_daily.csv", index_col=0, parse_dates=True)["T_daily_C"]
    df = g[list(CARRIERS)].div(1e3)  # GW
    df["price"] = p.reindex(df.index)
    df["T"] = t.reindex(df.index.floor("D")).values
    df = df[df.index.month != 9]  # project rule: no September in fits
    return df.dropna(subset=["T"])


def hinge(T, T0):
    return np.maximum(0.0, T0 - T)


def fit(y, T):
    best = None
    for T0 in T0_GRID:
        X = sm.add_constant(hinge(T, T0))
        r = sm.QuantReg(y, X).fit(q=TAU)
        res = y - r.predict(X)
        loss = np.mean(np.maximum(TAU * res, (TAU - 1) * res))
        if best is None or loss < best[0]:
            best = (loss, T0, r.params[0], r.params[1])
    _, T0, a, c = best
    return dict(a=a, c=max(c, 0.0), T0=T0)


def predict(prm, T):
    return prm["a"] + prm["c"] * hinge(T, prm["T0"])


def main():
    df = load()
    rows, lomo_rows, curves = [], [], {}
    for col, (label, model_carrier) in CARRIERS.items():
        d = df[[col, "T", "price"]].dropna()
        y, T = d[col].values, d["T"].values
        prm = fit(y, T)
        pred = predict(prm, T)
        cover = np.mean(y < pred)
        # cross-check: median generation in hours with price < 20 EUR/MWh
        low = d[d.price < 20]
        # LOMO
        err, cov = [], []
        for m in sorted(set(d.index.month)):
            tr, te = d[d.index.month != m], d[d.index.month == m]
            pm = fit(tr[col].values, tr["T"].values)
            pt = predict(pm, te["T"].values)
            obs_q = te[col].quantile(TAU)
            err.append(np.mean(pt) - obs_q)  # mean predicted floor vs observed monthly p05
            cov.append(np.mean(te[col].values < pt))
            lomo_rows.append(dict(carrier=label, month=m, obs_p05=obs_q, pred_mean_floor=np.mean(pt),
                                  share_hours_below=np.mean(te[col].values < pt),
                                  a=pm["a"], c=pm["c"], T0=pm["T0"]))
        err = np.array(err)
        rows.append(dict(carrier=label, model_carrier=model_carrier, a_GW=round(prm["a"], 3),
                         c_GW_per_K=round(prm["c"], 3), T0_C=prm["T0"], quantile=TAU,
                         floor_at_0C=round(predict(prm, np.array([0.0]))[0], 2),
                         floor_at_15C=round(predict(prm, np.array([15.0]))[0], 2),
                         share_hours_below_in_sample=round(cover, 3),
                         lomo_mae_monthly_p05_GW=round(np.mean(np.abs(err)), 2),
                         lomo_bias_GW=round(np.mean(err), 2),
                         lomo_share_below_min=round(min(cov), 3), lomo_share_below_max=round(max(cov), 3),
                         n_hours=len(d), n_hours_price_lt20=len(low)))
        # binned view for the figure
        bins = np.arange(-4, 28, 2)
        b = pd.cut(d["T"], bins)
        q = d.groupby(b, observed=True)[col].quantile(TAU)
        lowb = low.groupby(pd.cut(low["T"], bins), observed=True)[col].median()
        nlow = low.groupby(pd.cut(low["T"], bins), observed=True)[col].size()
        curves[label] = (d, q, lowb[nlow >= 10], prm)
        print(label, prm, f"cover={cover:.3f}", "LOMO err", np.round(err, 2))

    out = pd.DataFrame(rows)
    out.to_csv(INP / "chp_must_run.csv", index=False)
    pd.DataFrame(lomo_rows).round(3).to_csv(ROOT / "analysis/fits/cache/chp_must_run_lomo.csv", index=False)
    print(out.T)

    # figure
    st.use()
    colors = {"gas": st.color("CCGT"), "hard coal": st.color("coal"), "lignite": st.color("lignite")}
    fig, axes = plt.subplots(1, 3, figsize=(8.4, 3.2), sharey=True)
    Tg = np.linspace(-4, 27, 200)
    for ax, (label, (d, q, lowb, prm)) in zip(axes, curves.items()):
        col = [k for k, v in CARRIERS.items() if v[0] == label][0]
        dd = d.resample("D").agg({col: "min", "T": "first"})
        ax.scatter(dd["T"], dd[col], s=4, color=st.NEUTRAL, linewidths=0, label="daily minimum")
        mid = [iv.mid for iv in q.index]
        ax.plot(mid, q.values, "o", ms=3.5, color="#222222")
        ax.plot(Tg, predict(prm, Tg), color="#0072B2", lw=1.6)
        ax.set_title(f"{label}: {prm['a']:.2f} + {prm['c']:.2f}·max(0, {prm['T0']:.1f} − T)", loc="left", fontsize=8, fontweight="normal")
        ax.set_xlabel("daily mean temperature in Germany, °C")
    fig.suptitle("Must-run floor of German fossil plants vs temperature, 2025 (no Sep), GW",
                 x=0.01, ha="left", fontweight="bold")
    st.legend_squares(axes[0], [(st.NEUTRAL, "daily minimum"), ("#222222", "5 % quantile per 2 °C bin"),
                                ("#0072B2", "fit (hourly 5 % quantile)")])
    fig.savefig(FIG, dpi=300)


if __name__ == "__main__":
    main()
