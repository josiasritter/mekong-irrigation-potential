"""Phase 4 post-processing (docs/plan.md §5; method in docs/postprocessing.md).

    python -m analysis.mekong_irrigation_potential.postprocess              # all steps
    python -m analysis.mekong_irrigation_potential.postprocess indicators   # one step (and --force)

Steps, in order; each skips outputs that are newer than their inputs unless --force:

1. seasons     Per run: one value per cell and crop year.
               <grid>/postprocess/seasons/<run_id>.nc
2. indicators  Per climate series, on its own grid: means (postprocess.period_statistic) over the reporting
               period, then G_ws, Y_ds, G_tot, I_ws, I_ds, I_tot, WP_exp, P_*, V_*.
               <grid>/postprocess/indicators/<series>.nc
3. ensemble    All NEX series moved to the 0.1 deg grid; NEX historical per GCM and
               median; future change per GCM; 4-GCM median change, sign agreement,
               8-member range; absolute future = 4-GCM median of NEX future.
               <data_root>/postprocess/ensemble/*.nc
4. regions     Area-weighted aggregation per province (GADM 4.1 level 1), country
               and basin, with the ensemble statistics computed on the aggregates.
               tables/regional_indicators.csv (ensemble statistics),
               tables/summary_basin_country.csv,
               <data_root>/postprocess/regional_indicators_members.csv (also per GCM)
5. promising   Ranks and quartile classes of G_tot and WP_exp; top provinces.
               <data_root>/postprocess/promising.nc, promising_class.tif,
               tables/promising_classes.csv, tables/top_provinces.csv

Ensemble median over the 4 GCMs = mean of the two middle members (np.nanmedian).
"""

import argparse
import os
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import requests
import xarray as xr

from .prepare_inputs import REPO_ROOT, grid_root, load_study, logged, static_dir, write_record
from .results import YIELD, load_run
from .run_matrix import build_runs, climate_series, complete_file

TABLES = REPO_ROOT / "tables"
SETUPS = ["RF_WS", "IR_WS", "IR_DS"]
SSPS = ["ssp245", "ssp585"]
PERIODS = ["near", "far"]

# Seasonal results kept per crop year: name -> (summary column, unit)
SEASON_COLUMNS = {
    "yield": (YIELD, "t ha-1"),
    "yield_potential": ("Yield potential (tonne/ha)", "t ha-1"),
    "irrigation": ("Seasonal irrigation (mm)", "mm"),
    "et": ("seasonal_et_mm", "mm"),
    "transpiration": ("seasonal_transpiration_mm", "mm"),
    "precipitation": ("seasonal_precip_mm", "mm"),
    "deep_percolation": ("deep_percolation_mm", "mm"),
    "runoff": ("runoff_mm", "mm"),
    "season_length_planned": ("season_length_days", "days"),
}

# Per-hectare indicators that are medians over the reporting period ("base") and
# the diagnostics kept next to them. Everything else is derived from these.
BASE = ["Y_RF_WS", "Y_IR_WS", "Y_ds", "I_ws", "I_ds"]
DIAG = [f"{v}_{s}" for s in SETUPS for v in
        ("ET", "PR", "DP", "RO", "failed", "truncated")]
UNITS = {
    "Y_RF_WS": "t ha-1", "Y_IR_WS": "t ha-1", "Y_ds": "t ha-1", "G_ws": "t ha-1", "G_tot": "t ha-1",
    "I_ws": "mm", "I_ds": "mm", "I_tot": "mm", "WP_exp": "kg m-3", "area_ha": "ha",
    "P_RF_WS": "t", "P_G_ws": "t", "P_Y_ds": "t", "P_G_tot": "t",
    "V_ws": "m3", "V_ds": "m3", "V_tot": "m3",
    **{d: ("fraction of seasons" if d.split("_")[0] in ("failed", "truncated") else "mm") for d in DIAG},
}
DESCRIPTION = {
    "Y_RF_WS": "wet-season yield, rainfed", "Y_IR_WS": "wet-season yield, irrigated",
    "Y_ds": "added dry-season crop yield, irrigated", "G_ws": "wet-season yield gain Y(IR_WS) - Y(RF_WS)",
    "G_tot": "total potential G_ws + Y_ds", "I_ws": "net irrigation, wet season",
    "I_ds": "net irrigation, dry season", "I_tot": "net irrigation, I_ws + I_ds",
    "WP_exp": "added production per added irrigation water, G_tot / (I_tot / 100)",
    "area_ha": "rainfed rice physical area, SPAM 2020",
    "P_RF_WS": "wet-season production, rainfed", "P_G_ws": "production gain, wet season",
    "P_Y_ds": "production of the added dry-season crop", "P_G_tot": "total production gain",
    "V_ws": "net irrigation volume, wet season", "V_ds": "net irrigation volume, dry season",
    "V_tot": "net irrigation volume, total",
}
INTENSIVE = BASE + DIAG + ["G_ws", "G_tot", "I_tot"]     # per hectare: area-weighted means
EXTENSIVE = ["P_RF_WS", "P_G_ws", "P_Y_ds", "P_G_tot", "V_ws", "V_ds", "V_tot"]   # sums


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def up_to_date(output, inputs):
    """True when ``output`` exists and is newer than every input."""
    output = Path(output)
    if not output.exists():
        return False
    newest = max(Path(p).stat().st_mtime for p in inputs)
    return output.stat().st_mtime >= newest


def write_netcdf(ds, path):
    """Write compressed float32 NetCDF atomically (no half-written files)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    encoding = {v: {"zlib": True, "complevel": 4} for v in ds.data_vars}
    for v in ds.data_vars:
        if ds[v].dtype == np.float64:
            encoding[v]["dtype"] = "float32"
    tmp = path.with_suffix(".part")
    ds.to_netcdf(tmp, encoding=encoding)
    os.replace(tmp, path)


def write_csv(df, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, float_format="%.6g")
    print(f"  wrote {path}")


def grid_template(study, res):
    """Coordinates, mask and rainfed rice area of a model grid."""
    ds = xr.open_dataset(static_dir(study, res) / "processed" / "rainfed_rice_mask.nc").load()
    area = ds["area_ha"].where(ds["mask"] == 1)
    return ds["mask"] == 1, area.rename("area_ha")


def out_root(study, res=None):
    return (grid_root(study, res) if res else study["data_root"]) / "postprocess"


def series_runs(study):
    """{series id: {setup: run}} in run order."""
    out = {}
    for r in build_runs(study):
        out.setdefault(r["series"]["id"], {})[r["setup"]] = r
    return out


def season_file(study, run):
    return out_root(study, run["cell_resolution"]) / "seasons" / f"{run['run_id']}.nc"


def indicator_file(study, series_id, res):
    return out_root(study, res) / "indicators" / f"{series_id}.nc"


def ensemble_dir(study):
    return out_root(study) / "ensemble"


def weighted_quantile(values, weights, q):
    """Quantile ``q`` of ``values`` where each value counts with its weight (area)."""
    ok = np.isfinite(values) & np.isfinite(weights)
    v, w = values[ok], weights[ok]
    order = np.argsort(v)
    v, w = v[order], w[order]
    cum = (np.cumsum(w) - 0.5 * w) / w.sum()
    return float(np.interp(q, cum, v))


# ---------------------------------------------------------------------------
# 1. Per run: seasons per crop year
# ---------------------------------------------------------------------------

def build_seasons(study, run, force=False):
    """One NetCDF per run: every season of the reporting period on the run's grid."""
    out = season_file(study, run)
    if not force and up_to_date(out, [complete_file(run)]):
        print(f"  {run['run_id']}: up to date")
        return
    cfg = study["postprocess"]
    d = load_run(run["run_id"], study)
    mask, _ = grid_template(study, run["cell_resolution"])

    iy = pd.Index(mask.y.values.round(4)).get_indexer(d["y"])
    ix = pd.Index(mask.x.values.round(4)).get_indexer(d["x"])
    assert (iy >= 0).all() and (ix >= 0).all(), "season outside the model grid"
    assert not d.duplicated(["cell_id", "crop_year"]).any(), "two seasons in one crop year"
    years = np.sort(d["crop_year"].unique())
    it = np.searchsorted(years, d["crop_year"])

    planting = pd.to_datetime(d["planting_date"])
    harvest = pd.to_datetime(d["Harvest Date (YYYY/MM/DD)"])
    length = (harvest - planting).dt.days
    values = {name: (d[col].to_numpy(float), unit) for name, (col, unit) in SEASON_COLUMNS.items()}
    values["season_length"] = (length.to_numpy(float), "days")
    values["planting_doy"] = (planting.dt.day_of_year.to_numpy(float), "day of year")
    values["harvest_doy"] = (harvest.dt.day_of_year.to_numpy(float), "day of year")
    values["failed"] = ((d[YIELD] < cfg["failed_yield_t_ha"]).to_numpy(float), "1 = failed")
    values["truncated"] = ((length < d["season_length_days"]).to_numpy(float),
                           "1 = harvested before the planned season length")

    shape = (len(years), mask.sizes["y"], mask.sizes["x"])
    data_vars = {}
    for name, (vals, unit) in values.items():
        arr = np.full(shape, np.nan, dtype=np.float32)
        arr[it, iy, ix] = vals
        data_vars[name] = (("crop_year", "y", "x"), arr, {"units": unit})
    ds = xr.Dataset(data_vars, coords={"crop_year": years, "y": mask.y, "x": mask.x})

    per_cell = d.groupby("cell_id").size()
    first, last = run["series"]["years"]
    ds.attrs = {
        "run_id": run["run_id"], "setup": run["setup"], "climate_series": run["series"]["id"],
        "crop_years": f"{years[0]}-{years[-1]}",
        "crop_year_definition": f"wet season + following dry season; transplanting before DOY "
                                f"{cfg['crop_year_start_doy']} counts to the previous crop year",
        "simulated_years": f"{first}-{last} (first = spin-up, not reported)",
        "failed_definition": f"dry yield < {cfg['failed_yield_t_ha']} t/ha",
        "source": str(complete_file(run)),
    }
    write_netcdf(ds, out)
    print(f"  {run['run_id']}: crop years {years[0]}-{years[-1]}, {per_cell.size} cells, "
          f"{per_cell.min()}-{per_cell.max()} seasons per cell, "
          f"failed {np.nanmean(values['failed'][0]):.4f}, truncated {np.nanmean(values['truncated'][0]):.4f}")


# ---------------------------------------------------------------------------
# 2. Per climate series: medians and indicators
# ---------------------------------------------------------------------------

def derive(base, area):
    """Indicators of plan §5 from the per-hectare medians and the cell area."""
    ds = base.copy()
    ds["area_ha"] = area
    ds["G_ws"] = ds["Y_IR_WS"] - ds["Y_RF_WS"]
    ds["G_tot"] = ds["G_ws"] + ds["Y_ds"]
    ds["I_tot"] = ds["I_ws"] + ds["I_ds"]
    ds["WP_exp"] = (ds["G_tot"] * 100 / ds["I_tot"]).where(ds["I_tot"] > 0)   # t/ha per (mm/100) = kg/m3
    ds["P_RF_WS"] = ds["Y_RF_WS"] * area
    ds["P_G_ws"] = ds["G_ws"] * area
    ds["P_Y_ds"] = ds["Y_ds"] * area
    ds["P_G_tot"] = ds["G_tot"] * area
    ds["V_ws"] = ds["I_ws"] * 10 * area          # 1 mm on 1 ha = 10 m3
    ds["V_ds"] = ds["I_ds"] * 10 * area
    ds["V_tot"] = ds["I_tot"] * 10 * area
    for v in ds.data_vars:
        ds[v].attrs = {"units": UNITS.get(v, ""), "description": DESCRIPTION.get(v, ds[v].attrs.get("description", ""))}
    return ds


def build_indicators(study, series_id, runs, force=False):
    """Medians over the reporting period per cell, then the indicators."""
    res = runs["RF_WS"]["cell_resolution"]
    out = indicator_file(study, series_id, res)
    inputs = [season_file(study, runs[s]) for s in SETUPS]
    if not force and up_to_date(out, inputs):
        print(f"  {series_id}: up to date")
        return
    _, area = grid_template(study, res)
    seasons = {s: xr.open_dataset(season_file(study, runs[s])) for s in SETUPS}
    # per-cell statistic over the crop years (decision 2026-11-20: mean, so G_ws is the mean
    # yearly gain and production / volumes are expected annual values; plan: median)
    stat = study["postprocess"]["period_statistic"]
    med = {s: getattr(ds, stat)("crop_year", skipna=True) for s, ds in seasons.items()}
    share = {s: ds[["failed", "truncated"]].mean("crop_year", skipna=True) for s, ds in seasons.items()}

    base = xr.Dataset({
        "Y_RF_WS": med["RF_WS"]["yield"], "Y_IR_WS": med["IR_WS"]["yield"], "Y_ds": med["IR_DS"]["yield"],
        "I_ws": med["IR_WS"]["irrigation"], "I_ds": med["IR_DS"]["irrigation"],
    })
    for s in SETUPS:
        base[f"ET_{s}"] = med[s]["et"].assign_attrs(description=f"{stat} seasonal ET, {s}")
        base[f"PR_{s}"] = med[s]["precipitation"].assign_attrs(description=f"{stat} seasonal precipitation, {s}")
        base[f"DP_{s}"] = med[s]["deep_percolation"].assign_attrs(description=f"{stat} deep percolation, {s}")
        base[f"RO_{s}"] = med[s]["runoff"].assign_attrs(description=f"{stat} runoff, {s}")
        base[f"failed_{s}"] = share[s]["failed"].assign_attrs(description=f"share of failed seasons, {s}")
        base[f"truncated_{s}"] = share[s]["truncated"].assign_attrs(description=f"share of truncated seasons, {s}")
    ds = derive(base, area)
    ds.attrs = {"climate_series": series_id, "cell_resolution": res,
                "statistic": f"{stat} over the crop years of the reporting period, per cell; "
                             "indicators computed from the medians (plan §5)",
                **{f"crop_years_{s}": seasons[s].attrs["crop_years"] for s in SETUPS}}
    write_netcdf(ds, out)
    w = area.values
    print(f"  {series_id}: G_ws {np.nansum(ds['P_G_ws']) / np.nansum(w):.2f}, "
          f"Y_ds {np.nansum(ds['P_Y_ds']) / np.nansum(w):.2f}, "
          f"G_tot {np.nansum(ds['P_G_tot']) / np.nansum(w):.2f} t/ha (area-weighted); "
          f"I_tot {np.nansum(ds['V_tot']) / np.nansum(w) / 10:.0f} mm")


# ---------------------------------------------------------------------------
# 3. Ensemble on the 0.1 deg grid
# ---------------------------------------------------------------------------

def nearest_cells(source_mask, target_mask):
    """For every target mask cell, the nearest source mask cell (indices, distance in km)."""
    from scipy.spatial import cKDTree

    def points(mask):
        yy, xx = np.meshgrid(mask.y.values, mask.x.values, indexing="ij")
        sel = mask.values
        lat, lon = yy[sel], xx[sel]
        # local equirectangular projection (km), good enough within the basin
        return np.argwhere(sel), np.c_[lat * 111.2, lon * 111.2 * np.cos(np.deg2rad(lat))]

    src_idx, src_xy = points(source_mask)
    tgt_idx, tgt_xy = points(target_mask)
    dist, nearest = cKDTree(src_xy).query(tgt_xy)
    return src_idx[nearest], tgt_idx, dist


def remap(ds, src, tgt, template):
    """Copy the base variables of a NEX series onto the 0.1 deg grid (nearest mask cell)."""
    out = {}
    for v in BASE + DIAG:
        arr = np.full(template.shape, np.nan, dtype=np.float32)
        arr[tgt[:, 0], tgt[:, 1]] = ds[v].values[src[:, 0], src[:, 1]]
        out[v] = (("y", "x"), arr, ds[v].attrs)
    return xr.Dataset(out, coords={"y": template.y, "x": template.x})


def build_ensemble(study, force=False):
    """NEX series on the AgERA5 grid, changes per GCM and their ensemble statistics."""
    res_a, res_n = study["grids"]["agera5"], study["grids"]["nasanex"]
    series = {s["id"]: s for s in climate_series(study)}
    nex = [s for s in series.values() if s["source"] == "nasanex"]
    inputs = [indicator_file(study, s["id"], res_n) for s in nex] + [indicator_file(study, "agera5", res_a)]
    out_dir = ensemble_dir(study)
    if not force and up_to_date(out_dir / "future_absolute.nc", inputs):
        print("  ensemble: up to date")
        return

    mask_a, area_a = grid_template(study, res_a)
    mask_n, _ = grid_template(study, res_n)
    src, tgt, dist = nearest_cells(mask_n, mask_a)
    inside = dist <= res_n / 2 * 111.2 * np.sqrt(2)
    print(f"  0.1 deg mask cells: {len(tgt)}; nearest 0.25 deg mask cell: median {np.median(dist):.1f} km, "
          f"max {dist.max():.1f} km; {100 * (~inside).mean():.1f} % take a neighbouring 0.25 deg cell")

    def load(series_id):
        ds = xr.open_dataset(indicator_file(study, series_id, res_n))
        return derive(remap(ds, src, tgt, mask_a), area_a)

    gcms = list(study["climate_series"]["nasanex"]["gcms"])
    hist = xr.concat([load(f"nex_{g}_historical") for g in gcms], dim=pd.Index(gcms, name="gcm"))
    fut = xr.concat([
        xr.concat([
            xr.concat([load(f"nex_{g}_{ssp}_{p}") for g in gcms], dim=pd.Index(gcms, name="gcm"))
            for p in PERIODS], dim=pd.Index(PERIODS, name="period"))
        for ssp in SSPS], dim=pd.Index(SSPS, name="ssp"))
    variables = [v for v in hist.data_vars if v != "area_ha"]
    delta = (fut[variables] - hist[variables])

    # 4 members: np.nanmedian averages the two middle values
    median = delta.median("gcm", skipna=True)
    agree = (np.sign(delta) == np.sign(median)).where(np.isfinite(delta)).sum("gcm", min_count=1)
    lo = delta.min(["ssp", "gcm"], skipna=True)
    hi = delta.max(["ssp", "gcm"], skipna=True)
    rng = xr.concat([lo, hi], dim=pd.Index(["min", "max"], name="bound"))

    # absolute values (decision 2026-11-20, replaces AgERA5 + median change): 4-GCM median of
    # each base indicator of the NEX runs, then the indicators derived from these medians, so
    # that G_ws = Y_IR_WS - Y_RF_WS etc. hold on the maps. NEX historical (1985-2014) is the
    # matching baseline; AgERA5 (1996-2025) stays the historical reference.
    hist_median = derive(hist[BASE + DIAG].median("gcm", skipna=True), area_a)
    absolute = derive(fut[BASE + DIAG].median("gcm", skipna=True), area_a)

    note = (f"NEX indicators moved from the {res_n} deg grid to the {res_a} deg grid: each {res_a} deg "
            f"mask cell takes the values of the nearest {res_n} deg mask cell; production and volumes "
            f"use the {res_a} deg rainfed rice area")
    for name, ds, desc in [
        ("nex_historical", hist, "NEX-GDDP-CMIP6 historical per GCM"),
        ("nex_historical_median", hist_median, "4-GCM median of NEX historical per base indicator (mean of the two "
                                               "middle members); other indicators derived from these medians"),
        ("nex_future", fut, "NEX-GDDP-CMIP6 future per SSP, period and GCM"),
        ("delta", delta, "change per GCM: future(GCM, SSP, period) - historical(GCM)"),
        ("delta_median", median, "4-GCM median change (mean of the two middle members)"),
        ("delta_agreement", agree, "number of GCMs whose change has the sign of the median change"),
        ("delta_range", rng, "range of the change over the 8 members (4 GCMs x 2 SSPs) per period"),
        ("future_absolute", absolute, "4-GCM median of NEX future per base indicator (mean of the two middle "
                                      "members); other indicators derived from these medians"),
    ]:
        for v in ds.data_vars:
            ds[v].attrs = {"units": UNITS.get(v, ""), "description": DESCRIPTION.get(v, "")}
        ds.attrs = {"content": desc, "regridding": note}
        write_netcdf(ds, out_dir / f"{name}.nc")
    write_record(out_dir, "ensemble", {"gcms": gcms, "ssps": SSPS, "periods": PERIODS,
                                       "median": "mean of the two middle members of 4",
                                       "regridding": note}, prefix="postprocess")
    print(f"  wrote {out_dir}")


# ---------------------------------------------------------------------------
# 4. Regional aggregation
# ---------------------------------------------------------------------------

def provinces(study):
    """GADM 4.1 level-1 polygons of the basin countries (downloaded once)."""
    import geopandas as gpd

    cfg = study["postprocess"]["regions"]
    folder = study["data_root"] / "regions" / "gadm41"
    folder.mkdir(parents=True, exist_ok=True)
    frames = []
    for iso in cfg["countries"]:
        path = folder / f"gadm41_{iso}_1.json.zip"
        if not path.exists():
            url = cfg["source"].format(iso=iso)
            print(f"  downloading {url}")
            r = requests.get(url, timeout=300)
            r.raise_for_status()
            tmp = path.with_suffix(".part")
            tmp.write_bytes(r.content)
            os.replace(tmp, path)
        with zipfile.ZipFile(path) as z:
            name = [n for n in z.namelist() if n.endswith(".json")][0]
        frames.append(gpd.read_file(f"zip://{path}!{name}"))
    gdf = pd.concat(frames, ignore_index=True)
    gdf["COUNTRY"] = gdf["GID_0"].map(cfg["countries"])
    return gpd.GeoDataFrame(gdf[["GID_0", "COUNTRY", "GID_1", "NAME_1", "VARNAME_1", "geometry"]],
                            crs=frames[0].crs)


def cell_regions(study):
    """Province of every 0.1 deg mask cell: the province containing the cell centre,
    or the nearest province for centres outside all polygons (coast, borders)."""
    import geopandas as gpd

    out = out_root(study) / "cell_regions.csv"
    if out.exists():
        return pd.read_csv(out)
    mask, area = grid_template(study, study["grids"]["agera5"])
    df = area.to_dataframe().reset_index().dropna(subset=["area_ha"])
    pts = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df["x"], df["y"]), crs="EPSG:4326")
    prov = provinces(study)
    joined = gpd.sjoin(pts, prov, how="left", predicate="within").drop(columns="index_right")
    joined = joined[~joined.index.duplicated()]
    missing = joined["GID_1"].isna()
    if missing.any():
        utm = "EPSG:32648"
        near = gpd.sjoin_nearest(pts[missing].to_crs(utm), prov.to_crs(utm), how="left",
                                 distance_col="distance_m").drop(columns="index_right")
        near = near[~near.index.duplicated()]
        for c in ["GID_0", "COUNTRY", "GID_1", "NAME_1"]:
            joined.loc[missing, c] = near[c]
        joined["assigned_by"] = np.where(missing, "nearest", "within")
        joined.loc[missing, "distance_km"] = near["distance_m"] / 1000
        print(f"  {missing.sum()} cell centres outside all provinces, assigned to the nearest "
              f"(max {near['distance_m'].max() / 1000:.1f} km, {df.loc[missing, 'area_ha'].sum() / 1e3:.1f} kha)")
    else:
        joined["assigned_by"] = "within"
    table = pd.DataFrame(joined.drop(columns="geometry"))
    write_csv(table, out)
    return table


def aggregate(fields, cells, level):
    """Area-weighted regional values of one member. ``fields``: Dataset on the 0.1 deg grid."""
    yi = pd.Index(fields.y.values.round(4)).get_indexer(cells["y"].round(4))
    xi = pd.Index(fields.x.values.round(4)).get_indexer(cells["x"].round(4))
    keys = {"basin": pd.Series("Mekong basin", index=cells.index),
            "country": cells["COUNTRY"], "province": cells["GID_1"]}[level]
    area = cells["area_ha"].to_numpy()
    rows = {}
    for v in INTENSIVE + EXTENSIVE:
        vals = fields[v].values[yi, xi]
        if v in EXTENSIVE:
            rows[v] = pd.Series(np.where(np.isfinite(vals), vals, 0)).groupby(keys.values).sum()
        else:
            ok = np.isfinite(vals)
            num = pd.Series(np.where(ok, vals * area, 0)).groupby(keys.values).sum()
            den = pd.Series(np.where(ok, area, 0)).groupby(keys.values).sum()
            rows[v] = num / den.replace(0, np.nan)
    df = pd.DataFrame(rows)
    df["area_ha"] = pd.Series(area).groupby(keys.values).sum()
    df["WP_exp"] = df["P_G_tot"] * 1000 / df["V_tot"].replace(0, np.nan)     # t / m3 -> kg / m3
    return df


def build_regions(study, force=False):
    """Regional tables: every member aggregated, then ensemble statistics on the aggregates."""
    out = TABLES / "regional_indicators.csv"
    edir = ensemble_dir(study)
    inputs = [edir / "nex_historical.nc", edir / "nex_future.nc",
              indicator_file(study, "agera5", study["grids"]["agera5"])]
    if not force and up_to_date(out, inputs):
        print("  regions: up to date")
        return
    cells = cell_regions(study)
    agera = xr.open_dataset(inputs[2])
    hist = xr.open_dataset(inputs[0])
    fut = xr.open_dataset(inputs[1])
    gcms = list(hist.gcm.values)
    names = cells.drop_duplicates("GID_1").set_index("GID_1")[["GID_0", "COUNTRY", "NAME_1"]]

    records = []
    for level in ["basin", "country", "province"]:
        a = aggregate(agera, cells, level)
        h = {g: aggregate(hist.sel(gcm=g), cells, level) for g in gcms}
        f = {(s, p, g): aggregate(fut.sel(ssp=s, period=p, gcm=g), cells, level)
             for s in SSPS for p in PERIODS for g in gcms}
        variables = list(a.columns)

        def emit(df, statistic, gcm="", ssp="", period=""):
            long = df[variables].stack().rename("value").reset_index()
            long.columns = ["region", "variable", "value"]
            records.append(long.assign(level=level, statistic=statistic, gcm=gcm, ssp=ssp, period=period))

        emit(a, "agera5")
        for g in gcms:
            emit(h[g], "nex_historical", gcm=g)
        emit(pd.concat(h.values()).groupby(level=0).median(), "nex_historical_median")
        for s in SSPS:
            for p in PERIODS:
                d = {g: f[(s, p, g)] - h[g] for g in gcms}
                for g in gcms:
                    emit(f[(s, p, g)], "nex_future", g, s, p)
                    emit(d[g], "delta", g, s, p)
                stack = np.stack([d[g][variables].to_numpy() for g in gcms])
                med = pd.DataFrame(np.nanmedian(stack, axis=0), index=a.index, columns=variables)
                agree = pd.DataFrame((np.sign(stack) == np.sign(med.to_numpy())).sum(axis=0),
                                     index=a.index, columns=variables)
                emit(med, "delta_median", ssp=s, period=p)
                emit(agree, "delta_agreement", ssp=s, period=p)
                # absolute future: 4-GCM median of the regional NEX future values
                fstack = np.stack([f[(s, p, g)][variables].to_numpy() for g in gcms])
                absolute = pd.DataFrame(np.nanmedian(fstack, axis=0), index=a.index, columns=variables)
                absolute["area_ha"] = a["area_ha"]
                absolute["WP_exp"] = absolute["P_G_tot"] * 1000 / absolute["V_tot"].replace(0, np.nan)
                emit(absolute, "future_absolute", ssp=s, period=p)
        for p in PERIODS:
            stack = np.stack([(f[(s, p, g)] - h[g])[variables].to_numpy() for s in SSPS for g in gcms])
            emit(pd.DataFrame(np.nanmin(stack, axis=0), index=a.index, columns=variables), "delta_min8", period=p)
            emit(pd.DataFrame(np.nanmax(stack, axis=0), index=a.index, columns=variables), "delta_max8", period=p)

    table = pd.concat(records, ignore_index=True)
    table["country"] = np.where(table["level"] == "province", table["region"].map(names["COUNTRY"]),
                                np.where(table["level"] == "country", table["region"], ""))
    table["region_name"] = np.where(table["level"] == "province", table["region"].map(names["NAME_1"]),
                                    table["region"])
    table["unit"] = table["variable"].map(UNITS)
    cols = ["level", "country", "region", "region_name", "variable", "unit", "statistic", "gcm", "ssp", "period", "value"]
    # every member (per GCM) under data_root; the ensemble statistics in tables/ (tracked in git)
    write_csv(table[cols], out_root(study) / "regional_indicators_members.csv")
    write_csv(table.loc[table["gcm"] == "", cols].drop(columns="gcm"), out)
    write_summary(table)


SUMMARY_VARS = {   # variable: (label, factor) for the compact basin/country table
    "area_ha": ("rainfed rice area (Mha)", 1e-6),
    "Y_RF_WS": ("Y(RF_WS) (t/ha)", 1), "G_ws": ("G_ws (t/ha)", 1), "Y_ds": ("Y_ds (t/ha)", 1),
    "G_tot": ("G_tot (t/ha)", 1), "P_RF_WS": ("P_RF_WS (Mt)", 1e-6), "P_G_ws": ("P_G_ws (Mt)", 1e-6),
    "P_Y_ds": ("P_Y_ds (Mt)", 1e-6), "P_G_tot": ("P_G_tot (Mt)", 1e-6),
    "I_ws": ("I_ws (mm)", 1), "I_ds": ("I_ds (mm)", 1), "I_tot": ("I_tot (mm)", 1),
    "V_tot": ("V_tot (km3)", 1e-9), "WP_exp": ("WP_exp (kg/m3)", 1),
}


def write_summary(table):
    """Basin and countries: historical values, median changes, agreement and 8-member range."""
    t = table[table["level"].isin(["basin", "country"]) & table["variable"].isin(SUMMARY_VARS)].copy()
    t["factor"] = t["variable"].map({k: f for k, (_, f) in SUMMARY_VARS.items()})
    t.loc[t["statistic"] != "delta_agreement", "value"] *= t["factor"]
    t["column"] = np.select(
        [t["statistic"].isin(["agera5", "nex_historical_median"]),
         t["statistic"].isin(["delta_median", "delta_agreement"]),
         t["statistic"].isin(["delta_min8", "delta_max8"])],
        [t["statistic"],
         t["statistic"].str.replace("delta_", "") + "_" + t["ssp"] + "_" + t["period"],
         t["statistic"].str.replace("delta_", "") + "_" + t["period"]],
        default="")
    t = t[t["column"] != ""]
    wide = t.pivot_table(index=["region", "variable"], columns="column", values="value", aggfunc="first")
    order = (["agera5", "nex_historical_median"]
             + [f"median_{s}_{p}" for s in SSPS for p in PERIODS]
             + [f"agreement_{s}_{p}" for s in SSPS for p in PERIODS]
             + [f"{b}8_{p}" for p in PERIODS for b in ("min", "max")])
    wide = wide.reindex(columns=order).reset_index()
    wide["label"] = wide["variable"].map({k: lab for k, (lab, _) in SUMMARY_VARS.items()})
    region_order = {"Mekong basin": 0}
    wide["r"] = wide["region"].map(region_order).fillna(1)
    wide["v"] = wide["variable"].map({k: i for i, k in enumerate(SUMMARY_VARS)})
    wide = wide.sort_values(["r", "region", "v"]).drop(columns=["r", "v"])
    write_csv(wide[["region", "variable", "label"] + order], TABLES / "summary_basin_country.csv")


# ---------------------------------------------------------------------------
# 5. Most promising areas
# ---------------------------------------------------------------------------

CLASSES = {1: "high gain, high gain per water", 2: "high gain", 3: "high gain per water", 4: "other"}


def build_promising(study, force=False):
    """Ranks and quartile classes of G_tot and WP_exp; thresholds from AgERA5 historical."""
    import rioxarray  # noqa: F401  (registers .rio)

    cfg = study["postprocess"]
    edir = ensemble_dir(study)
    agera_file = indicator_file(study, "agera5", study["grids"]["agera5"])
    out = out_root(study) / "promising.nc"
    inputs = [agera_file, edir / "future_absolute.nc", edir / "nex_historical_median.nc",
              TABLES / "regional_indicators.csv"]
    if not force and up_to_date(out, inputs):
        print("  promising: up to date")
        return
    agera = xr.open_dataset(agera_file)
    absolute = xr.open_dataset(edir / "future_absolute.nc")
    area = agera["area_ha"]

    scenarios = {"historical_agera5": agera,
                 "historical_nex": xr.open_dataset(edir / "nex_historical_median.nc")}
    for s in SSPS:
        for p in PERIODS:
            scenarios[f"{s}_{p}"] = absolute.sel(ssp=s, period=p, drop=True)

    # thresholds: area-weighted quantiles of each scenario's own map (decision 2026-11-20;
    # fixed AgERA5 thresholds made the futures mostly "high" because of the CO2-driven rise)
    w = area.values.ravel()
    q = cfg["promising_quantile"]
    layers, thresholds = [], []
    for name, ds in scenarios.items():
        edges = {v: [weighted_quantile(ds[v].values.ravel(), w, k) for k in (0.25, 0.5, 0.75)]
                 for v in ("G_tot", "WP_exp")}
        high = {v: weighted_quantile(ds[v].values.ravel(), w, q) for v in ("G_tot", "WP_exp")}
        thresholds.append(high)
        print(f"  {name}: thresholds (area-weighted, q={q}): G_tot >= {high['G_tot']:.2f} t/ha, "
              f"WP_exp >= {high['WP_exp']:.2f} kg/m3")
        g, wp = ds["G_tot"], ds["WP_exp"]
        valid = np.isfinite(g) & np.isfinite(wp) & np.isfinite(area)
        cls = xr.where(g >= high["G_tot"], xr.where(wp >= high["WP_exp"], 1, 2),
                       xr.where(wp >= high["WP_exp"], 3, 4)).where(valid)
        layer = xr.Dataset({
            "G_tot": g, "WP_exp": wp,
            "quartile_G_tot": xr.apply_ufunc(np.digitize, g, kwargs={"bins": edges["G_tot"]}).where(valid) + 1,
            "quartile_WP_exp": xr.apply_ufunc(np.digitize, wp, kwargs={"bins": edges["WP_exp"]}).where(valid) + 1,
            "class": cls,
        })
        for v in ("G_tot", "WP_exp"):
            flat = pd.Series(ds[v].where(valid).values.ravel())
            layer[f"rank_{v}"] = (("y", "x"), flat.rank(ascending=False, method="min").to_numpy()
                                  .reshape(g.shape).astype(np.float32))
        layers.append(layer)
    stack = xr.concat(layers, dim=pd.Index(list(scenarios), name="scenario"))
    stack["area_ha"] = area
    for v, unit in [("G_tot", "t ha-1"), ("WP_exp", "kg m-3")]:
        stack[f"threshold_{v}"] = ("scenario", [t[v] for t in thresholds],
                                   {"units": unit, "description": f"area-weighted quantile {q} of {v} in this scenario"})
    stack.attrs = {
        "classes": "; ".join(f"{k} = {v}" for k, v in CLASSES.items()),
        "high_gain": f"G_tot >= threshold_G_tot: top {100 * (1 - q):.0f} % of the rainfed rice area of the same scenario",
        "high_gain_per_water": f"WP_exp >= threshold_WP_exp: top {100 * (1 - q):.0f} % of the rainfed rice area of the same scenario",
        "quartiles": "quartile_* use the area-weighted quartiles of the same scenario",
        "rank": "1 = largest value; per scenario",
        "future": "historical_nex and futures: 4-GCM median of the NEX runs; thresholds per scenario",
    }
    write_netcdf(stack, out)
    tif = stack["class"].fillna(0).astype(np.uint8).rename({"scenario": "band"})
    tif = tif.rio.write_crs("EPSG:4326").rio.set_spatial_dims(x_dim="x", y_dim="y").rio.write_nodata(0)
    tif.attrs["long_name"] = list(scenarios)
    tif.rio.to_raster(out_root(study) / "promising_class.tif")
    print(f"  wrote {out} and promising_class.tif (bands: {', '.join(scenarios)})")

    # class areas per scenario, basin and country
    cells = cell_regions(study)
    yi = pd.Index(stack.y.values.round(4)).get_indexer(cells["y"].round(4))
    xi = pd.Index(stack.x.values.round(4)).get_indexer(cells["x"].round(4))
    rows = []
    for name in scenarios:
        c = stack["class"].sel(scenario=name).values[yi, xi]
        for region, sel in [("Mekong basin", np.ones(len(cells), bool))] + \
                [(k, (cells["COUNTRY"] == k).to_numpy()) for k in sorted(cells["COUNTRY"].unique())]:
            total = cells.loc[sel, "area_ha"].sum()
            for k, label in CLASSES.items():
                a = cells.loc[sel & (c == k), "area_ha"].sum()
                rows.append(dict(scenario=name, region=region, class_id=k, class_name=label,
                                 area_kha=a / 1e3, share_of_area=a / total if total else np.nan))
    classes = pd.DataFrame(rows)
    write_csv(classes, TABLES / "promising_classes.csv")
    basin = classes[(classes["region"] == "Mekong basin") & (classes["scenario"] == "historical_agera5")]
    print("  AgERA5 historical, basin: " + "; ".join(
        f"{r.class_name} {100 * r.share_of_area:.1f} %" for r in basin.itertuples()))

    # top provinces (AgERA5 historical): by production gain and by water productivity
    reg = pd.read_csv(TABLES / "regional_indicators.csv")
    prov = reg[(reg["level"] == "province") & (reg["statistic"] == "agera5")]
    wide = prov.pivot_table(index=["region", "region_name", "country"], columns="variable",
                            values="value").reset_index()
    hist_cls = stack["class"].sel(scenario="historical_agera5").values[yi, xi]
    share1 = cells.assign(c1=np.where(hist_cls == 1, cells["area_ha"], 0)).groupby("GID_1")[["c1", "area_ha"]].sum()
    wide["share_area_class1"] = wide["region"].map(share1["c1"] / share1["area_ha"])
    basin_gain = wide["P_G_tot"].sum()
    wide["share_of_basin_P_G_tot"] = wide["P_G_tot"] / basin_gain
    eligible = wide[wide["area_ha"] >= cfg["top_min_area_ha"]]
    keep = ["region", "region_name", "country", "area_ha", "G_ws", "Y_ds", "G_tot", "P_G_tot",
            "share_of_basin_P_G_tot", "I_tot", "V_tot", "WP_exp", "share_area_class1"]
    tops = []
    for by in ["P_G_tot", "WP_exp"]:
        top = eligible.sort_values(by, ascending=False).head(cfg["top_n"])[keep].copy()
        top.insert(0, "rank", range(1, len(top) + 1))
        top.insert(0, "ranked_by", by)
        tops.append(top)
    write_csv(pd.concat(tops), TABLES / "top_provinces.csv")
    print(f"  provinces ranked: {len(eligible)} of {len(wide)} (>= {cfg['top_min_area_ha']:.0f} ha rainfed rice)")


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

STEPS = ["seasons", "indicators", "ensemble", "regions", "promising"]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", nargs="?", choices=STEPS + ["all"], default="all")
    parser.add_argument("--force", action="store_true", help="Redo outputs that are up to date")
    args = parser.parse_args(argv)
    study = load_study()
    steps = STEPS if args.step == "all" else [args.step]
    with logged(study, args.step, prefix="postprocess"):
        runs = series_runs(study)
        missing = [r["run_id"] for s in runs.values() for r in s.values() if not complete_file(r).exists()]
        if missing:
            raise SystemExit(f"Runs not complete: {missing}")
        for step in steps:
            print(f"== {step}")
            if step == "seasons":
                for s in runs.values():
                    for r in s.values():
                        build_seasons(study, r, args.force)
            elif step == "indicators":
                for sid, s in runs.items():
                    build_indicators(study, sid, s, args.force)
            elif step == "ensemble":
                build_ensemble(study, args.force)
            elif step == "regions":
                build_regions(study, args.force)
            elif step == "promising":
                build_promising(study, args.force)
        write_record(out_root(study), args.step, {"steps": steps, **study["postprocess"]}, prefix="postprocess")


if __name__ == "__main__":
    main()
