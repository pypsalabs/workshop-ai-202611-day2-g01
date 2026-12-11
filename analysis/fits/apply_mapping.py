"""
Apply the fleet-level capacity-factor fits to a p_max_pu table (pure functions).

    from apply_mapping import load_wind_mapping, map_cf, map_solar

    m = load_wind_mapping("data/backcast/inputs/wind_cf_mapping.csv")
    de = n.generators.index[(n.generators.bus.map(n.buses.country) == "DE")
                            & n.generators.carrier.isin(["onwind", "offwind-ac", "offwind-dc", "offwind-float"])]
    n.generators_t.p_max_pu[de] = map_cf(n.generators_t.p_max_pu[de], m,
                                         carriers=n.generators.carrier[de], p_nom=n.generators.p_nom[de])

The curve maps the hourly German FLEET capacity factor of a group
(p_nom-weighted mean of p_max_pu over its generators) to a target fleet
capacity factor. Each hour the ratio target/model is applied to every
generator of the group, so the spatial pattern is kept; results are clipped
to [0, 1]. Fits: analysis/fits/fit_res_profiles.py, data/backcast/inputs/README_res_fits.md.
"""

import numpy as np
import pandas as pd

# generator carrier -> mapping group
CARRIER_GROUP = {
    "onwind": "onwind",
    "offwind-ac": "offwind",
    "offwind-dc": "offwind",
    "offwind-float": "offwind",
    "solar": "solar",
    "solar-hsat": "solar",
    "solar rooftop": "solar",
}


def load_wind_mapping(fn: str) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Read wind_cf_mapping.csv -> {group: (model_cf breakpoints, mapped_cf)}."""
    df = pd.read_csv(fn)
    return {
        c: (g.model_cf.to_numpy(float), g.mapped_cf.to_numpy(float))
        for c, g in df.sort_values(["carrier", "model_cf"]).groupby("carrier")
    }


def map_cf(
    p_max_pu_df: pd.DataFrame,
    mapping: dict[str, tuple[np.ndarray, np.ndarray]],
    carriers: pd.Series | None = None,
    p_nom: pd.Series | None = None,
    min_cf: float = 1e-3,
) -> pd.DataFrame:
    """
    Apply per-group fleet CF curves as an hourly ratio to every generator.

    p_max_pu_df : snapshots x generators (pass only the generators of ONE
        country, e.g. Germany, since the curve is fitted to the German fleet).
    mapping : {group: (model_cf, mapped_cf)} piecewise-linear, monotone
        breakpoints (see load_wind_mapping); groups: "onwind", "offwind", ...
    carriers : generator -> carrier; if None, the group is guessed from the
        column name (substring "offwind" / "onwind" / "solar").
    p_nom : generator -> p_nom used as weights for the fleet CF (default equal).
    min_cf : below this fleet CF the ratio is computed with min_cf in the
        denominator, which avoids huge ratios in near-calm hours.

    Returns a new DataFrame; columns of groups not in `mapping` are unchanged.
    """
    out = p_max_pu_df.copy()
    cols = p_max_pu_df.columns
    if carriers is None:
        guess = lambda c: next((k for k in ("offwind", "onwind", "solar") if k in c), None)
        group = pd.Series([guess(c) for c in cols], index=cols)
    else:
        group = carriers.reindex(cols).map(lambda c: CARRIER_GROUP.get(c, c))
    w = pd.Series(1.0, index=cols) if p_nom is None else p_nom.reindex(cols).astype(float)
    for g, (x, y) in mapping.items():
        sel = cols[(group == g).to_numpy() & (w > 0).to_numpy()]
        if len(sel) == 0:
            continue
        p = p_max_pu_df[sel].to_numpy(float)
        ww = w[sel].to_numpy()
        cf = p @ ww / ww.sum()
        target = np.interp(cf, x, y)
        ratio = target / np.maximum(cf, min_cf)
        out[sel] = np.clip(p * ratio[:, None], 0.0, 1.0)
    return out


def solar_scale(index: pd.DatetimeIndex, a: float, b: float) -> pd.Series:
    """Seasonal solar scale a + b*cos(2*pi*(dayofyear-172)/365.25) (solar_mapping.csv)."""
    return pd.Series(a + b * np.cos(2 * np.pi * (index.dayofyear - 172) / 365.25), index=index)


def map_solar(p_max_pu_df: pd.DataFrame, a: float, b: float = 0.0, cap: float = 1.0) -> pd.DataFrame:
    """
    Solar fit (solar_mapping.csv): per generator p' = min(s(t) * p, cap),
    s(t) = a + b*cos(2*pi*(dayofyear-172)/365.25); b=0 gives a constant scale.

    Recommended: a, b from solar_mapping.csv, cap 1 (a cap is not identifiable
    in the data: after scaling the fleet never comes near the inverter limit).
    Apply to German solar generators whose p_nom is module (DC) capacity.
    """
    s = solar_scale(pd.DatetimeIndex(p_max_pu_df.index), a, b).to_numpy()[:, None]
    return (p_max_pu_df * s).clip(lower=0.0, upper=cap)
