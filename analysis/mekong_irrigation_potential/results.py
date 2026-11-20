"""Load the seasonal results of a production run (run_matrix.py).

    from analysis.mekong_irrigation_potential.results import load_run
    df = load_run("agera5_IR_DS")

One row per cell and season of the reporting period, with the cell's rainfed
rice area (SPAM 2020, `area_ha` in rainfed_rice_mask.nc) attached.

Crop year: a wet season and the dry season that follows it form one crop year,
named after the wet season's year. Seasons transplanted before the cutoff day
(configs/study.yaml, postprocess.crop_year_start_doy; 1 May) belong to the
previous crop year. On the study calendar, wet-season transplanting falls on
DOY 151-234 and dry-season transplanting on DOY 244-362 or 15.

Reporting period: crop years from the second simulated year to the last one.
The first simulated year is the spin-up. The dry season of the last crop year
would end after the simulation, so dry-season runs report one crop year fewer
(e.g. AgERA5: wet 1996-2025, dry 1996-2024).
"""

import json
import pickle
from pathlib import Path

import pandas as pd
import xarray as xr

from .prepare_inputs import load_study, static_dir
from .run_matrix import build_runs

YIELD = "Dry yield (tonne/ha)"


def run_info(run_id, study=None):
    """The run's entry from run_matrix.build_runs."""
    study = study or load_study()
    runs = {r["run_id"]: r for r in build_runs(study)}
    return runs[run_id]


def cell_area(study, res):
    """Rainfed rice area (ha) per mask cell, as a DataFrame with y, x, area_ha."""
    mask = xr.open_dataset(static_dir(study, res) / "processed" / "rainfed_rice_mask.nc")
    df = mask[["mask", "area_ha"]].to_dataframe().reset_index()
    return df.loc[df["mask"] == 1, ["y", "x", "area_ha"]]


def crop_year(planting, start_doy):
    """Crop year of each season from its transplanting date (see module docstring)."""
    planting = pd.to_datetime(planting)
    return planting.dt.year - (planting.dt.day_of_year < start_doy).astype(int)


def load_run(run_id, study=None, reporting_only=True):
    """Seasonal results of one run, with `crop_year` and `area_ha` added."""
    study = study or load_study()
    run = run_info(run_id, study)
    done = Path(run["settings"]["output_dir"]) / "run_complete.json"
    summary_file = json.loads(done.read_text())["summary_file"]
    with open(summary_file, "rb") as fh:
        df = pd.concat(pickle.load(fh), ignore_index=True)

    df["crop_year"] = crop_year(df["planting_date"], study["postprocess"]["crop_year_start_doy"])
    if reporting_only:
        first, last = run["series"]["years"]
        df = df[(df["crop_year"] > first) & (df["crop_year"] <= last)]

    area = cell_area(study, run["cell_resolution"])
    # coordinates are the grid's cell centres in both files; round to join safely
    for frame in (df, area):
        frame["y"], frame["x"] = frame["y"].round(4), frame["x"].round(4)
    df = df.merge(area, on=["y", "x"], how="left", validate="many_to_one")
    df["run_id"] = run_id
    return df.reset_index(drop=True)
