# Handover (latest session state)

Updated 2026-12-11 ~12:00. Read this first, then `workshop/MASTERPLAN.md` (plan, rules) and
`workshop/BACKCAST.md`. Overwrite this file at every handover (history in git).

Session ended because the API budget of the key ran out (agent for A6 aborted).

## Goal / rules (unchanged)

Backcast DE 2025, test week 15–21 Sep 2025. Tune on 11 weeks (`config/config.tuning.yaml`),
holdout `data/backcast/observed_holdout/` untouched until freeze. Test-week outcomes banned.
Run experiments: `pixi run python -I analysis/run_experiment.py <tag> --set tuning|screen --note "..."`.
Only one process runs snakemake; do not edit `workshop/calibration.py` while a run is going
(every solve re-imports it); snakemake deletes results/ outputs when a job starts — copy
networks to `/home/coder/snap/<tag>/` before starting a new run if agents need them.

## Experiment log (tuning set, 11 weeks; objective baseline = 1.0)

| tag | price MAE | curt MAE | objective |
|---|---|---|---|
| pkg2_all (start of this session) | 20.55 | 13.57 | 0.790 |
| E1_smax060 (+ German lines s_max_pu 0.6) | 20.55 | 12.37 | 0.743 |
| C1_chp (+ CHP must-run CCGT, coal by temperature) | 19.82 | 11.34 | 0.705 |
| C3_bids (+ RES bid segments) | 19.82 | 11.04 | 0.707 → switched off |
| C6_D4 (+ neighbour thermal D4, water value C6, PHS caps C6b) | 16.31 | 10.53 | 0.611 |
| **C2_lignite_floor** (+ lignite in must-run floor) | **15.32** | **10.60** | **0.582** |

Committed state = C2_lignite_floor (commit "Add lignite to the must-run floor (C2)").

## C3 re-test after C2 (done)

Screen set `C3_after_C2`: DE price identical to C2 (0 negative hours), curtailment slightly
different. In surplus hours the price sits exactly at 0: a zero-cost unit is marginal (likely
neighbours' wind/solar/ror bidding 0, or the 0-bid segment). C3 switched off again. To make
negative prices possible, neighbours' RES would need negative bids too (README_res_bids.md:
NL, BE, DK1, FR were negative in 72–90 % of German negative hours).

## Findings and next steps (in this order)

1. **A6: RES capacity by federal state** (biggest curtailment lever). Diagnosis
   (`analysis/diag/curt_*.py`, `curtailment_regions.png`): model onshore/solar per state is
   wrong (onshore BY 15.5 GW model vs ~2.6 real, SH 3.2 vs ~8.6, BB 4.6 vs ~8.9; solar NI 16 vs
   ~8.5 — numbers from an agent's memory, must be replaced by MaStR / Energy-Charts per
   state). Hence no SH→south bottleneck in the model; winter curtailment sits in Lower Saxony.
   Test with memory numbers (`analysis/diag/curt_test_states.py`): May curt MAE 17.1→9.3,
   Nov 17.1→11.1, Jan 18.0→21.7 (overshoot 433 vs 322 GWh) → refit E1 `s_max_pu_de` after A6
   (probably back towards 0.7). Implement: rescale German onwind/solar p_nom per state to
   real state shares, national totals kept, after `res_capacity_by_date`.
   Note: from Aug 2025 TenneT names offshore sites "UW …" without "OWP"; offshore is
   135/196 GWh in Nov, 141/196 in Dec.
2. Offshore connection limits (Büttel offshore never congested in model; node 56AC chokes
   Diele/Dörpen at 2.0 GW). Grid run also shifts cross-border exchange 1–2.4 GW vs market;
   fixing exchange to the market result would be closer to real (national) redispatch, needs
   a sequential market→grid solve.
3. Price peaks still missing (model max ~120 vs observed 250–400), Oct bias −13. Neighbour
   supply now scarcer (D4) but German spare CCGT/OCGT/storage cap the price. Candidates:
   start-up/scarcity markup on bids (needs a reason that holds for any week), hydro water
   value for CH/AT check.
4. Load shedding: DK2 (bus `DK1 0AC`, no Øresund link to SE4, 38 MW gas) Jan/Nov; PL in
   Jun/Aug after D4 (PL coal summer availability likely too low). Does not move the DE price
   (checked), fix with D2 external zones (`external_interconnectors.csv`) when time allows.
5. Net-position constraint for all Core zones (`analysis/fits/extra_netpos.py`,
   `README_netpos.md`): tested < 1 EUR/MWh, not used. DE>CH NTC 800 MW probably too small
   in winter (~1500 justified).

## Open decisions for the user (unchanged)

- RTE REMIT raw export `/tmp/dl_rte/x/` contains notice versions published after the test
  week's auction (filtered out); proposal: delete the raw file.
- Questions to organisers: weighting of the two scores; EEX futures allowed?
