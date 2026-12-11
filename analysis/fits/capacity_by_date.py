"""
A5: installed capacity in Germany by date, 2025 (daily), from Energy-Charts
(MaStR based) monthly installed capacity.

Source: analysis/data/external/energy_charts/installed_power_de_monthly.csv.
The monthly value is the stock at the END of the month: 2024-12 solar DC
(100.818 GW) and 2025-12 (118.168 GW) equal the end-2024 / end-2025 values of
data/backcast/fleet_2025_reference.csv (100.816 / 118.164). So each value is
placed at the first instant of the following month and capacity is linearly
interpolated in between (daily values at 12:00 UTC).

Installed capacity is known before the auction -> allowed for every week.

scale_vs_model = gw / capacity in the model network (annual mean of end-2024
and end-2025, as set by the baseline fleet adjustment):
solar 109.5 (module = DC, same definition as Energy-Charts "Solar DC"),
onwind 65.9, offwind 9.5. Batteries: not in the model -> empty.

Output: data/backcast/inputs/capacity_by_date_de.csv (date, carrier, gw, scale_vs_model)
"""
import pandas as pd

SRC = "analysis/data/external/energy_charts/installed_power_de_monthly.csv"
OUT = "data/backcast/inputs/capacity_by_date_de.csv"
COLS = {
    "solar": "Solar DC",  # model solar p_nom is module (DC) capacity
    "solar_ac": "Solar AC",
    "onwind": "Wind onshore",
    "offwind": "Wind offshore",
    "battery_power": "Battery storage (power)",
    "battery_energy_gwh": "Battery storage (capacity)",
}
MODEL_GW = {"solar": 109.5, "solar_ac": None, "onwind": 65.9, "offwind": 9.5,
            "battery_power": None, "battery_energy_gwh": None}

m = pd.read_csv(SRC, index_col="month")
m = m.loc["2024-11":"2026-01" if "2026-01" in m.index else "2025-12"]
# stock at end of month -> timestamp = first instant of next month
t = pd.to_datetime(m.index + "-01") + pd.offsets.MonthBegin(1)
m.index = t
days = pd.date_range("2025-01-01 12:00", "2025-12-31 12:00", freq="D")
grid = m.index.union(days)
interp = m.reindex(grid).interpolate(method="time").loc[days]

rows = []
for carrier, col in COLS.items():
    s = interp[col]
    ref = MODEL_GW[carrier]
    rows.append(pd.DataFrame({
        "date": s.index.strftime("%Y-%m-%d"),
        "carrier": carrier,
        "gw": s.round(3).values,
        "scale_vs_model": (s / ref).round(4).values if ref else float("nan"),
    }))
out = pd.concat(rows, ignore_index=True)
out.to_csv(OUT, index=False)
piv = out.pivot(index="date", columns="carrier", values="gw")
print(piv.iloc[[0, 5, 31, 59, 90, 120, 151, 174, 181, 212, 243, 257, 260, 273, 304, 334, 364]])
print("annual mean:", piv.mean().round(3).to_dict())
