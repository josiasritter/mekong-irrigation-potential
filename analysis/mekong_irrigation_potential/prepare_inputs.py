"""Phase 1 input preparation for the Mekong case (docs/plan.md §2).

Two model grids (configs/study.yaml, `grids`): AgERA5 runs at 0.1 deg, NEX-GDDP-CMIP6
runs at 0.25 deg, each with its own static inputs, mask and calendar under
<data_root>/<grid_dirs[res]>. Steps, each resumable (finished products are skipped
unless --force); static, mask and calendar run for every grid unless --res is given:

    python -m analysis.mekong_irrigation_potential.prepare_inputs static
        soil (SoilGrids), crop areas (SPAM 2020), MARC group-based rice calendar
        (groups 1 and 3, gap-filled and sequenced by geoaquacrop_preprocess)
    python -m analysis.mekong_irrigation_potential.prepare_inputs mask
        rainfed rice simulation mask from SPAM 2020 and the area-share threshold
    python -m analysis.mekong_irrigation_potential.prepare_inputs calendar
        wet season (MARC group 1) and dry season (MARC group 3) as PaddyRice1 /
        PaddyRice2; see docs/crop_calendar.md
    python -m analysis.mekong_irrigation_potential.prepare_inputs climate --source agera5
    python -m analysis.mekong_irrigation_potential.prepare_inputs climate --source nasanex \
        --gcm GFDL-ESM4 --scenario historical
        one climate series; years from configs/study.yaml unless --years is given
    python -m analysis.mekong_irrigation_potential.prepare_inputs climate --source nasanex --all \
        [--gcm ACCESS-CM2 MPI-ESM1-2-HR]
        every NEX series of the study (historical first, then futures), optionally
        only for the given GCMs

Run from the repository root. Every step writes a log to <data_root>/logs and a
JSON record (settings + code provenance) next to its outputs.
"""

import argparse
import contextlib
import json
import os
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import rioxarray  # noqa: F401  (registers .rio)
import xarray as xr
import yaml

from .provenance import REPO_ROOT, provenance

CLIMATE_VARS = ["MinTemp", "MaxTemp", "Precipitation", "ReferenceET"]
SOIL_DEPTHS = ["0-5", "5-15", "15-30", "30-60", "60-100", "100-200"]


# ---------------------------------------------------------------------------
# Settings and bookkeeping
# ---------------------------------------------------------------------------

def load_study(path=REPO_ROOT / "configs" / "study.yaml"):
    """Read the study settings and resolve the data root and domain paths."""
    with open(path) as fh:
        study = yaml.safe_load(fh)
    study["data_root"] = Path(os.path.expanduser(study["data_root"]))
    study["domain"] = str(REPO_ROOT / study["domain"])
    return study


def grids(study):
    """Model grid resolutions in use, e.g. [0.1, 0.25]."""
    return sorted(set(study["grids"].values()))


def grid_root(study, res):
    """Data folder of one model grid."""
    return study["data_root"] / study["grid_dirs"][res]


def static_dir(study, res):
    return grid_root(study, res) / "static"


def climate_dir(study, source, gcm, scenario):
    """Working folder of a climate series, on the grid of its source."""
    return grid_root(study, study["grids"][source]) / "climate" / source / gcm / scenario


def cell_area_ha(lat, res):
    """Area (ha) of a res x res degree cell centred at latitude ``lat`` (spherical Earth)."""
    radius_km = 6371.0072
    south, north = np.deg2rad(lat - res / 2), np.deg2rad(lat + res / 2)
    return radius_km ** 2 * np.deg2rad(res) * (np.sin(north) - np.sin(south)) * 100


class _Tee:
    """Write to several streams at once (console and log file)."""

    def __init__(self, *streams):
        self.streams = streams

    def write(self, text):
        for s in self.streams:
            s.write(text)
            s.flush()

    def flush(self):
        for s in self.streams:
            s.flush()


@contextlib.contextmanager
def logged(study, name, prefix="prepare"):
    """Copy everything printed (including the stage packages' output) to a log file."""
    log_dir = study["data_root"] / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / f"{prefix}_{name}_{datetime.now():%Y%m%d_%H%M%S}.log"
    with open(log_file, "w") as fh, contextlib.redirect_stdout(_Tee(sys.stdout, fh)), \
            contextlib.redirect_stderr(_Tee(sys.stderr, fh)):
        print(f"Log: {log_file}")
        yield


def write_record(directory, name, settings, prefix="prepare"):
    """Write the settings and code provenance of a step next to its outputs."""
    directory.mkdir(parents=True, exist_ok=True)
    record = {"step": name, "settings": settings, "provenance": provenance()}
    with open(directory / f"{prefix}_{name}.json", "w") as fh:
        json.dump(record, fh, indent=2, default=str)


def cds_token():
    """CDS API key from ~/.cdsapirc (kept out of the repository)."""
    with open(os.path.expanduser("~/.cdsapirc")) as fh:
        return yaml.safe_load(fh)["key"]


# ---------------------------------------------------------------------------
# Steps
# ---------------------------------------------------------------------------

def prepare_static(study, res, force=False):
    """Soil, SPAM 2020 crop areas and the MARC rice calendar on one model grid."""
    import geoaquacrop as gac
    from geoaquacrop_preprocess.preprocess_tools import basegrid
    from geoaquacrop_preprocess.ricecalendar_marc import ricecalendar_marc

    wd = static_dir(study, res)
    processed = wd / "processed"
    cal = study["calendar"]
    spam_year = study["crop_mask"]["spam_year"]

    soil_files = [processed / f"soil_{d}.nc" for d in SOIL_DEPTHS]
    if force or not all(f.exists() for f in soil_files):
        gac.preprocess.soil(study["domain"], spam_year, spam_year,
                            cell_resolution=res, workingdirectory=str(wd))
    else:
        print("Soil: all layers present, skipping")

    # SPAM year is chosen from the period midpoint, so pass the SPAM year itself
    spam_file = processed / f"spam{spam_year}_physical_area.nc"
    if force or not spam_file.exists():
        if force and spam_file.exists():
            spam_file.unlink()          # the stage skips processing when the file exists
        gac.preprocess.crop_area(study["domain"], spam_year, spam_year,
                                 cell_resolution=res, workingdirectory=str(wd))
    else:
        print(f"Crop areas: {spam_file.name} present, skipping")

    marc_file = processed / "cropcalendar_marc" / "cropcalendar.nc"
    if force or not marc_file.exists():
        template = wd / "template_grid.nc"
        basegrid(study["domain"], res, str(template))
        ricecalendar_marc(study["domain"], str(wd), str(template), calendar_type="group",
                          groups=tuple(cal["marc_groups"]), min_fallow_days=cal["min_fallow_days"])
    else:
        print("MARC calendar present, skipping")

    write_record(wd, "static", {"domain": study["domain"], "cell_resolution": res,
                                "spam_year": spam_year, "marc_calendar": "group",
                                "marc_groups": cal["marc_groups"], "min_fallow_days": cal["min_fallow_days"]})


def prepare_mask(study, res, force=False):
    """Rainfed rice simulation mask: SPAM rainfed rice area above a share of the cell area.

    A share rather than a fixed area keeps the threshold equivalent on both grids.
    """
    wd = static_dir(study, res)
    cfg = study["crop_mask"]
    out = wd / "processed" / "rainfed_rice_mask.nc"
    if out.exists() and not force:
        print(f"{out} present, skipping")
        return

    with xr.open_dataset(wd / "processed" / f"spam{cfg['spam_year']}_physical_area.nc") as ds:
        area = ds[cfg["variable"]].load()
    share = area / cell_area_ha(area.y, res)
    mask = (share > cfg["min_area_fraction"]).fillna(False)

    result = xr.Dataset({
        "mask": mask.astype("uint8").assign_attrs(
            long_name=f"Simulated cells: {cfg['variable']} > {cfg['min_area_fraction']:.0%} of the cell area",
            flag_values=[0, 1]),
        "area_ha": area.where(mask).astype("float32").assign_attrs(
            units="ha", long_name="SPAM rainfed rice physical area per cell (aggregation weight)"),
    })
    result.attrs.update(source=f"SPAM {cfg['spam_year']} {cfg['variable']}",
                        threshold_area_fraction=cfg["min_area_fraction"], cell_resolution=res)
    result.to_netcdf(out)

    n, total = int(mask.sum()), float(area.where(mask).sum())
    print(f"Mask: {n} cells, {total / 1e6:.3f} Mha rainfed rice "
          f"({total / float(area.sum()):.1%} of the basin total {float(area.sum()) / 1e6:.3f} Mha)")
    write_record(wd, "mask", {**cfg, "cell_resolution": res, "cells": n, "area_mha": total / 1e6})


def _marc_raw_dir(study, res):
    """Folder holding the unzipped MARC v1.0 files (downloaded by the static step)."""
    hits = list((static_dir(study, res) / "rawdata" / "cropcalendar" / "marc_rice").rglob(
        "1_Transplanting_Harvest_Group.nc"))
    if not hits:
        raise SystemExit("MARC group calendar not found; run the static step first")
    return hits[0].parent


def calendar_dir(study, res):
    """Folder of the calendar used by the runs, e.g. processed/cropcalendar_group3."""
    return static_dir(study, res) / "processed" / f"cropcalendar_{study['calendar']['dry_season']}"


def prepare_calendar(study, res, force=False):
    """Wet- and dry-season calendars as PaddyRice1 / PaddyRice2 (docs/crop_calendar.md).

    ``calendar.dry_season`` in configs/study.yaml selects the dry season:
    'group3' (used) or 'local' (explored alternative, docs/crop_calendar.md
    appendix).
    """
    if study["calendar"]["dry_season"] == "local":
        return _prepare_calendar_local(study, res, force)
    if study["calendar"]["dry_season"] != "group3":
        raise SystemExit("calendar.dry_season must be 'group3' or 'local'")

    wd = static_dir(study, res)
    out_dir = calendar_dir(study, res)
    out = out_dir / "cropcalendar.nc"
    if out.exists() and not force:
        print(f"{out} present, skipping")
        return

    marc = xr.open_dataset(wd / "processed" / "cropcalendar_marc" / "cropcalendar.nc")
    if marc.attrs.get("calendar_type") != "group" or \
            sorted(np.atleast_1d(marc.attrs.get("groups", [1, 2, 3])).tolist()) != [1, 3]:
        raise SystemExit("cropcalendar_marc is not MARC's group calendar for groups 1 and 3; "
                         "rerun the static step with --force")

    # geoaquacrop_simulate reads PaddyRice1 and PaddyRice2: store MARC group 3
    # (dry season) under the PaddyRice2 names. Both seasons use AquaCrop's PaddyRice.
    # The two groups were gap-filled and sequenced together by the preprocessing,
    # so they never overlap in a cell.
    layers = {}
    for tech in ("rf", "ir"):
        for name, group, label in (("PaddyRice1", 1, "wet season, MARC group 1 (Jul-Oct)"),
                                   ("PaddyRice2", 3, "dry season, MARC group 3 (Nov-Feb)")):
            layers[f"{name}_{tech}_planting"] = marc[f"PaddyRice{group}_rf_planting"].assign_attrs(
                units="day of year", long_name=f"Transplanting day, {label}")
            layers[f"{name}_{tech}_growing_season_length"] = marc[f"PaddyRice{group}_rf_growing_season_length"].assign_attrs(
                units="days", long_name=f"Transplanting to harvest, {label}")
    layers["PaddyRice1_calendar_source"] = marc["PaddyRice1_calendar_source"]
    layers["PaddyRice2_calendar_source"] = marc["PaddyRice3_calendar_source"]
    result = xr.Dataset(layers)
    result.attrs.update(
        title="Wet- and dry-season rice calendar for the Mekong case",
        source="MARC v1.0 group-based rice calendar (Zhao et al. 2024, ESSD 16, 3893), "
               "processed by geoaquacrop_preprocess.ricecalendar_marc(calendar_type='group')",
        method="PaddyRice1 = MARC group 1 (transplanting Jul-Oct); PaddyRice2 = MARC group 3 "
               "(transplanting Nov-Feb), gap-filled and sequenced so the two seasons never overlap "
               f"(min. {study['calendar']['min_fallow_days']} days fallow). See docs/crop_calendar.md.")
    out_dir.mkdir(parents=True, exist_ok=True)
    result.rio.write_crs(4326).to_netcdf(out)
    print(f"Calendar written to {out}")
    calendar_summary(study, res)
    write_record(wd, "calendar", study["calendar"])


def calendar_summary(study, res):
    """Print, for the simulation mask, the origin of the dates and a check that
    wet and dry seasons never overlap (area-weighted by rainfed rice)."""
    from geoaquacrop_preprocess.ricecalendar_marc import _conflict
    wd = static_dir(study, res)
    cal = xr.open_dataset(calendar_dir(study, res) / "cropcalendar.nc")
    with xr.open_dataset(wd / "processed" / "rainfed_rice_mask.nc") as m:
        on = (m["mask"] == 1).values
        w = m["area_ha"].fillna(0).values[on]
    labels = {1: "observed", 2: "observed, shifted", 3: "filled", 4: "filled, shifted"}
    for crop, season in (("PaddyRice1", "wet"), ("PaddyRice2", "dry")):
        src = cal[f"{crop}_calendar_source"].values[on]
        shares = ", ".join(f"{labels[c]} {w[src == c].sum() / w.sum():.1%}" for c in labels)
        print(f"{res} deg, {season} season: {shares}")
    a = [cal[f"PaddyRice{k}_rf_{v}"].values[on] for k in (1, 2) for v in ("planting", "growing_season_length")]
    clash = _conflict(a[0], a[1], a[2], a[3], 0)
    print(f"{res} deg: cells with overlapping wet and dry seasons: {int(clash.sum())} "
          f"(of {on.sum()}); cells without a dry-season date: {int(np.isnan(a[2]).sum())}")


def _prepare_calendar_local(study, res, force=False):
    """Wet- and local dry-season rice calendars (explored alternative, not used).

    Wet season (PaddyRice1): MARC group 1, transplanting Jul-Oct, as processed
    by geoaquacrop_preprocess (calendar_type='group').

    Dry season (PaddyRice2), decided on MARC's native 0.5 degree grid:
      1. MARC group 3 (transplanting Nov-Feb) where MARC observes it;
      2. otherwise MARC group 2 (Mar-Jun) where observed and transplanted no
         later than ``group2_latest_transplant_doy``;
      3. otherwise the transplanting/harvest pair of the nearest 0.5 degree
         cell with a crop from step 1 or 2.
    The result is resampled (nearest) to the model grid and clipped to the
    domain, as geoaquacrop_preprocess does for MARC.
    """
    import scipy.ndimage as ndi
    import geopandas as gpd
    from geoaquacrop_preprocess.preprocess_tools import ensure_xy_dims, safe_clip

    wd = static_dir(study, res)
    cfg = study["calendar"]
    out_dir = calendar_dir(study, res)
    out = out_dir / "cropcalendar.nc"
    if out.exists() and not force:
        print(f"{out} present, skipping")
        return

    # --- MARC group calendar on its native grid, around the domain ---------
    domain = gpd.read_file(study["domain"])
    xmin, ymin, xmax, ymax = domain.total_bounds
    buf = cfg["search_buffer_deg"]
    raw = xr.open_dataset(_marc_raw_dir(study, res) / "1_Transplanting_Harvest_Group.nc")
    raw = raw.sel(lat=slice(ymax + buf, ymin - buf), lon=slice(xmin - buf, xmax + buf))

    def group(k):
        t = raw[f"Transplanting_{k}_Group"].values.astype("float64")
        h = raw[f"Harvest_{k}_Group"].values.astype("float64")
        valid = (t > 0) & (h > 0)           # MARC stores "no crop" as NaN or 0
        return t, h, valid

    t2, h2, obs2 = group(2)
    t3, h3, obs3 = group(3)
    obs2 &= t2 <= cfg["group2_latest_transplant_doy"]

    # Steps 1 and 2: observed dry-season crop, group 3 first
    transplant = np.where(obs3, t3, np.where(obs2, t2, np.nan))
    harvest = np.where(obs3, h3, np.where(obs2, h2, np.nan))
    source = np.where(obs3, 3, np.where(obs2, 2, 0)).astype("int8")

    # Step 3: copy the pair from the nearest observed cell (grid distance)
    observed = source > 0
    dist, (iy, ix) = ndi.distance_transform_edt(~observed, return_indices=True)
    filled = ~observed
    transplant[filled] = transplant[iy[filled], ix[filled]]
    harvest[filled] = harvest[iy[filled], ix[filled]]
    source[filled] = 10 * source[iy[filled], ix[filled]]          # 30 / 20: filled from group 3 / 2
    res_deg = abs(float(raw.lat[1] - raw.lat[0]))
    lat_km = 111.32 * res_deg
    dist_km = dist * lat_km                                       # grid steps -> km (north-south scale)

    length = np.mod(harvest - transplant, 365)
    length[length == 0] = np.nan

    native = xr.Dataset(
        {"planting": (("lat", "lon"), transplant), "length": (("lat", "lon"), length),
         "source": (("lat", "lon"), source.astype("float32")),
         "fill_km": (("lat", "lon"), np.where(filled, dist_km, 0.0))},
        coords={"lat": raw.lat, "lon": raw.lon})
    native = ensure_xy_dims(native).rio.write_crs(4326)

    # --- To the model grid: nearest neighbour, then clip to the domain ------
    template = xr.open_dataset(wd / "template_grid.nc")
    template.rio.write_crs(4326, inplace=True)
    dry = safe_clip(native.rio.reproject_match(template), domain)
    dry_plant = np.round(dry["planting"]).where(lambda d: d != 60, 61)   # 29 Feb -> 1 Mar, as the stage does

    wet = xr.open_dataset(wd / "processed" / "cropcalendar_marc" / "cropcalendar.nc")
    if wet.attrs.get("calendar_type") != "group":
        raise SystemExit("cropcalendar_marc is not MARC's group calendar; rerun the static step")

    layers = {}
    for tech in ("rf", "ir"):
        layers[f"PaddyRice1_{tech}_planting"] = wet["PaddyRice1_rf_planting"]
        layers[f"PaddyRice1_{tech}_growing_season_length"] = wet["PaddyRice1_rf_growing_season_length"]
        layers[f"PaddyRice2_{tech}_planting"] = dry_plant.astype("float32").assign_attrs(
            units="day of year", long_name="Transplanting day, local dry season")
        layers[f"PaddyRice2_{tech}_growing_season_length"] = np.round(dry["length"]).astype("float32").assign_attrs(
            units="days", long_name="Transplanting to harvest, local dry season")
    layers["dry_season_source"] = dry["source"].astype("float32").assign_attrs(
        long_name="Origin of the dry-season dates",
        flag_values=[3, 2, 30, 20],
        flag_meanings="marc_group3_observed marc_group2_observed filled_from_group3 filled_from_group2")
    layers["dry_season_fill_distance_km"] = dry["fill_km"].astype("float32").assign_attrs(
        units="km", long_name="Distance to the MARC cell the dry-season dates were copied from (0 if observed)")

    result = xr.Dataset(layers)
    result.attrs.update(
        title="Wet- and local dry-season rice calendar for the Mekong case",
        source="MARC v1.0 group-based rice calendar (Zhao et al. 2024, ESSD 16, 3893)",
        method=("PaddyRice1 (wet): MARC group 1 (transplanting Jul-Oct). PaddyRice2 (dry): on the 0.5 deg "
                "MARC grid, group 3 (Nov-Feb) where observed, else group 2 (Mar-Jun) where observed and "
                f"transplanted by day {cfg['group2_latest_transplant_doy']}, else the pair of the nearest "
                "cell with such a crop; nearest-neighbour to the model grid. See docs/crop_calendar.md."))
    out_dir.mkdir(parents=True, exist_ok=True)
    result.rio.write_crs(4326).to_netcdf(out)

    # --- Summary over the simulation mask, weighted by rainfed rice area ----
    with xr.open_dataset(wd / "processed" / "rainfed_rice_mask.nc") as m:
        w = m["area_ha"].fillna(0).load()
        on = (m["mask"] == 1).load()
    total = float(w.where(on).sum())
    labels = {3: "group 3 observed", 2: "group 2 observed", 30: "filled from group 3", 20: "filled from group 2"}
    for code, label in labels.items():
        sel = on & (result["dry_season_source"] == code)
        print(f"Dry season, {label}: {int(sel.sum())} cells, {float(w.where(sel).sum()) / total:.1%} of rainfed rice area")
    fill = result["dry_season_fill_distance_km"].where(on & (result["dry_season_source"] >= 20))
    print(f"Fill distance (filled cells): median {float(fill.median()):.0f} km, 95th pct {float(fill.quantile(0.95)):.0f} km")
    write_record(wd, "calendar", cfg)


def climate_years(study, source, scenario):
    """Default years of a series, including the one-year spin-up."""
    if source == "agera5":
        return study["climate_series"]["agera5"]["years"]
    nex = study["climate_series"]["nasanex"]
    if scenario == "historical":
        return nex["historical"]
    raise SystemExit("Give --years for a future scenario, e.g. --years 2030 2060")


def prepare_climate(study, source, gcm=None, scenario=None, years=None, force=False):
    """One climate series: AgERA5 observations or one NEX-GDDP-CMIP6 GCM/scenario."""
    import geoaquacrop as gac

    if source == "agera5":
        gcm, scenario, member = "obs", "obs", None
    else:
        members = study["climate_series"]["nasanex"]["gcms"]
        if gcm not in members or scenario is None:
            raise SystemExit(f"--gcm must be one of {list(members)} and --scenario is required")
        member = members[gcm]
    start, end = years or climate_years(study, source, scenario)

    wd = climate_dir(study, source, gcm, scenario)
    outputs = [wd / "processed" / f"{v}{start}{end}.nc" for v in CLIMATE_VARS]
    if all(f.exists() for f in outputs) and not force:
        print(f"{source}/{gcm}/{scenario} {start}-{end}: all files present, skipping")
        return

    res = study["grids"][source]
    kwargs = dict(cell_resolution=res, workingdirectory=str(wd), climate_source=source)
    if source == "agera5":
        kwargs["api_token"] = cds_token()
    else:
        kwargs.update(nasanex_model=gcm, nasanex_ensemble=member, nasanex_scenario=scenario)
    gac.preprocess.weather(study["domain"], start, end, **kwargs)

    write_record(wd, f"climate_{start}_{end}",
                 {"source": source, "gcm": gcm, "member": member, "scenario": scenario,
                  "years": [start, end], "cell_resolution": res})


def prepare_all_nex(study, gcms=None, force=False):
    """Every NEX-GDDP-CMIP6 series of the study: historical for all GCMs first, then
    the futures. Each series is skipped when complete, so this can be rerun."""
    nex = study["climate_series"]["nasanex"]
    gcms = gcms or list(nex["gcms"])
    jobs = [(gcm, "historical", nex["historical"]) for gcm in gcms]
    jobs += [(gcm, ssp, years) for gcm in gcms for ssp in nex["scenarios"]
             for years in nex["periods"].values()]
    for gcm, scenario, years in jobs:
        try:
            prepare_climate(study, "nasanex", gcm, scenario, years, force)
        except Exception as error:      # one failing series must not stop the others
            print(f"FAILED nasanex {gcm} {scenario} {years}: {error!r}", flush=True)


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=["static", "mask", "calendar", "climate"])
    parser.add_argument("--source", choices=["agera5", "nasanex"])
    parser.add_argument("--gcm", nargs="+", help="GCM(s); several only with --all")
    parser.add_argument("--all", action="store_true", help="All NEX series of the study (climate --source nasanex)")
    parser.add_argument("--scenario", choices=["historical", "ssp245", "ssp585"])
    parser.add_argument("--years", type=int, nargs=2, metavar=("START", "END"))
    parser.add_argument("--res", type=float, help="Only this grid (static, mask, calendar)")
    parser.add_argument("--force", action="store_true", help="Redo finished products")
    args = parser.parse_args(argv)

    study = load_study()
    gcm_label = "-".join(args.gcm) if args.gcm else ("all" if args.all else "obs")
    name = args.step if args.step != "climate" else \
        f"climate_{args.source}_{gcm_label}_{args.scenario or ('all' if args.all else 'obs')}"
    with logged(study, name):
        if args.step in ("static", "mask", "calendar"):
            step = {"static": prepare_static, "mask": prepare_mask, "calendar": prepare_calendar}[args.step]
            for res in ([args.res] if args.res else grids(study)):
                step(study, res, args.force)
        else:
            if args.source is None:
                parser.error("climate needs --source")
            if args.all:
                if args.source != "nasanex":
                    parser.error("--all is for --source nasanex")
                prepare_all_nex(study, args.gcm, args.force)
            else:
                if args.gcm and len(args.gcm) > 1:
                    parser.error("several --gcm only with --all")
                prepare_climate(study, args.source, args.gcm[0] if args.gcm else None,
                                args.scenario, args.years, args.force)


if __name__ == "__main__":
    main()
