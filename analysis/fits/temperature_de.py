"""Daily mean German 2-m air temperature for 2025 (input for lever C1).

Source: ERA5 2-m temperature in the PyPSA-Eur 2025 cutout
(europe-2025-sarah3-era5.nc, field 'temperature', K, hourly, 0.3 deg grid).
Weighted by population (resources/de-backcast-2025/pop_layout_total.nc) over
cells whose centre lies in the German country shape, i.e. a heat-demand-
weighted temperature. Days are UTC days. Weather is a model input, so this
is allowed for any week, including 15-21 Sep 2025.

Usage: pixi run python -I analysis/fits/temperature_de.py
"""
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import xarray as xr
import shapely

ROOT = Path(__file__).resolve().parents[2]
CUTOUT = Path("/data/europe/raw/data/cutout/archive/v1.0/europe-2025-sarah3-era5.nc")
RES = ROOT / "resources/de-backcast-2025"
OUT = ROOT / "data/backcast/inputs/temperature_de_daily.csv"


def german_temperature_hourly(cutout=CUTOUT):
    shape = gpd.read_file(RES / "country_shapes.geojson").set_index("name").loc["DE", "geometry"]
    minx, miny, maxx, maxy = shape.bounds
    ds = xr.open_dataset(cutout)
    t = ds["temperature"].sel(x=slice(minx - 0.3, maxx + 0.3), y=slice(miny - 0.3, maxy + 0.3))
    pop = xr.open_dataarray(RES / "pop_layout_total.nc").sel(x=t.x, y=t.y)
    X, Y = np.meshgrid(t.x.values, t.y.values)
    inside = shapely.contains_xy(shape, X, Y)
    w = pop.values * inside
    w = xr.DataArray(w / w.sum(), coords=pop.coords, dims=pop.dims)
    hourly = (t.load() * w).sum(["x", "y"]) - 273.15
    return hourly.to_series().rename("T_C")


def german_temperature_daily(cutout=CUTOUT):
    h = german_temperature_hourly(cutout)
    return h.resample("D").mean().rename("T_daily_C")


if __name__ == "__main__":
    d = german_temperature_daily()
    d.index.name = "date"
    d.round(2).to_csv(OUT)
    print(d.describe())
    print(d.resample("MS").mean().round(1))
