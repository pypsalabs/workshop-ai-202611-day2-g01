# D1b: Core net-position limits for all Core zones, and the slack of the border limits

Built 2026-12-11. Data: `border_limits_hourly.csv.gz` (JAO Core maxBEX and
maxNetPos/minNetPos for DE, AT, BE, CZ, FR, NL, PL, hourly 2025, ex ante, allowed for
every week). Observed comparisons use Energy-Charts `cbet_de.csv` (commercial
exchanges, + = import into DE) for 2025 **without September**. Nothing of the test week
was opened. Scripts: `analysis/fits/netpos_slack.py` (b, c), `netpos_model_check.py`
(model net positions in the pkg2_all snapshots), `extra_netpos.py` (hook),
`test_netpos.py` + `compare_netpos.py` (re-solve tests).

## Findings

**(c) Slack.** High-price hours (DE > 120 EUR/MWh, 1685 h): observed DE net import is
6.3 GW on average (p90 11.4 GW), Core part 2.3 GW. The D1 limits allow 23.0 GW of
imports (Core maxBEX scaled to minNetPos_DE 16.4 GW + CH 4.0 + DK 2.6). In the model the
DE Core net position **never** hits minNetPos_DE (0 % of hours in Oct and Nov), so the model's
excess imports (13.5 GW against 7.3 GW observed in high-price hours of 13 Oct) do not
come from the limits being too loose at the margin. They are imports that the model
chooses because neighbours offer flat, cheap energy. By border (week of 13 Oct, mean
MW, model vs observed): CH>DE +2980 vs +85, AT>DE +340 vs -1430, NL>DE +2600 vs +1230, PL
-1100 vs -390. The model has no NO/SE links, which carry 1.3 GW of observed imports.

**(a) Other Core zones.** Without a limit, FR exceeds its Core maxNetPos (export) in
28-98 % of the hours of each tuning week (mean excess 0.1-1.3 GW), AT in 0-47 %, NL
(import) in 0-19 %. The others stay inside.

**(b) Switzerland.** The model limits are CH>DE 4000 MW and DE>CH 800 MW (Swissgrid 2026 NTC
used as a proxy). Observed CH>DE reaches 4000 MW but only in 1-11 % of the hours per month
(winter 1-2 %), so the 4000 MW limit is not too large. The model's DE-CH coupling
(27-57 % vs 2-4 % observed) comes from Swiss hydro with cost 0 and a cyclic window
(see C6, `README_hydro.md`), not from the limit. DE>CH 800 MW is **too small**. Observed
exports are above 1000 MW in 17-56 % of the hours from October to March, with a maximum of
2.3 GW. That is a lower bound on the real NTC. Raising DE>CH to about 1500 MW in winter is
justified, but it acts on low-price hours.

## Implementation

**Exact (hook)** `analysis/fits/extra_netpos.py`. For each Core zone z and hour t:
`minNetPos_z <= sum(flows of z on " border" links to Core zones) <= maxNetPos_z`. Non-Core
links (CH, DK, NL-DK1) are left out of the sum. The hook first runs the memory steps of
`data/custom_extra_functionality.py`. To use it, set this in the config:

```yaml
solving:
  options:
    custom_extra_functionality: analysis/fits/extra_netpos.py
```

**Approximation (lever)** in `lever_border_limits`. Apply D1's DE scaling to every Core zone:
each link a>b is limited to `maxBEX_a>b * min(f_exp_a, f_imp_b)`, with
`f_exp_z = min(1, maxNetPos_z / sum_c maxBEX_z>c)`. This box is tighter than the exact
constraint. To use it, replace the `f_exp/f_imp` block and `limit()` with:

```python
    cols = [c for c in hourly.columns if ">" in c]
    f_exp, f_imp = {}, {}
    for z in core + ["DE_LU"]:
        k = "DE" if z == "DE_LU" else z
        f_exp[z] = np.minimum(1.0, hourly[f"maxNetPos_{k}"] / sum(hourly[c] for c in cols if c.split(">")[0] == z)).values
        f_imp[z] = np.minimum(1.0, -hourly[f"minNetPos_{k}"] / sum(hourly[c] for c in cols if c.split(">")[1] == z)).values

    def limit(a, b):
        lim = border_limit_series(n, a, b, hourly, static)
        if lim is None:
            return None
        if a in f_exp and b in f_imp:
            lim = lim * np.minimum(f_exp[a], f_imp[b])
        return lim
```

## Test results (pkg2_all market snapshots re-solved with HiGHS, scored hours)

| Week | Variant | MAE | bias | std (obs) | import, h > 120 (obs) | DE coupled to any neighbour (obs) |
|---|---|---|---|---|---|---|
| 13 Oct | base | 27.27 | -14.3 | 6.4 (54.1) | 13.5 GW (7.3) | 0.98 (0.81) |
| | hook | 27.23 | -14.3 | 6.4 | 13.5 GW | 0.98 |
| | scaled | 26.45 | -14.2 | 6.8 | 12.8 GW | 0.90 |
| 10 Nov | base | 16.89 | +8.0 | 5.9 (26.1) | 10.2 GW (5.8) | 0.92 (0.35) |
| | hook | 16.86 | +8.0 | 5.9 | 10.1 GW | 0.92 |
| | scaled | 16.56 | +7.3 | 5.9 | 10.5 GW | 0.98 |

Both changes are week-independent and use ex-ante data only. They are correct, but the
gain is small. They do not fix the flat price. The flatness comes from the price-setting
supply in the neighbours, mainly CH and AT hydro or PHS with cost 0 that sits on cyclic
storage, together with DK. Tighter box limits cannot fix that. The next steps are C6 water
values for CH and AT, and, if the domain itself should be tightened, the JAO Core final
flow-based parameters (PTDF and RAM of the presolved CNECs per hour, published before the
auction and allowed) instead of the maxBEX box. The 506 MWh of shedding in the week of
10 Nov is unchanged. It is all at bus `DK1 0AC` (the DK2 zone, mean price 281 EUR/MWh), not in Germany.
