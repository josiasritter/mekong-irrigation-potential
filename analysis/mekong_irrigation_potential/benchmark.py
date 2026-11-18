"""Time geoaquacrop_simulate on a random sample of mask cells.

Used to choose the grid resolution and to extrapolate run times
(docs/step1_code_inspection.md). Example, from the repository root:

    python -m analysis.mekong_irrigation_potential.benchmark \
        --res 0.25 --climate climate/nasanex/GFDL-ESM4/historical \
        --years 1984 2014 --cells 200 --setup IR_DS
"""

import argparse
import json
import time
from pathlib import Path

import numpy as np
import xarray as xr

from .prepare_inputs import calendar_dir, grid_root, load_study


def sample_mask(mask_file, n, out_file, seed=1):
    """Write a mask with ``n`` randomly chosen cells of ``mask_file`` set."""
    with xr.open_dataset(mask_file) as ds:
        mask = ds["mask"].load()
    idx = np.flatnonzero(mask.values.ravel() == 1)
    chosen = np.random.default_rng(seed).choice(idx, size=min(n, idx.size), replace=False)
    sample = np.zeros(mask.size, dtype="uint8")
    sample[chosen] = 1
    xr.Dataset({"mask": (mask.dims, sample.reshape(mask.shape))},
               coords=mask.coords).to_netcdf(out_file)
    return int(chosen.size), int(idx.size)


def main(argv=None):
    import geoaquacrop as gac

    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--res", type=float, required=True, help="model grid, e.g. 0.1 or 0.25")
    parser.add_argument("--climate", required=True, help="climate series folder under the grid's data folder")
    parser.add_argument("--years", type=int, nargs=2, required=True)
    parser.add_argument("--cells", type=int, default=200)
    parser.add_argument("--setup", default="IR_DS")
    parser.add_argument("--workers", type=int)
    args = parser.parse_args(argv)

    study = load_study()
    root = grid_root(study, args.res)
    static = root / "static" / "processed"
    setup = study["setups"][args.setup]
    out = root / "benchmark" / f"{args.setup}_{args.cells}cells"
    out.mkdir(parents=True, exist_ok=True)

    n, total = sample_mask(static / "rainfed_rice_mask.nc", args.cells, out / "sample_mask.nc")
    options = dict(weather_path=str(root / args.climate / "processed"),
                   soil_path=str(static),
                   pheno_path=str(calendar_dir(study, args.res)),
                   spam_path=str(static),
                   spam_file=str(static / f"spam{study['crop_mask']['spam_year']}_physical_area.nc"),
                   cell_mask=str(out / "sample_mask.nc"),
                   start_date=f"{args.years[0]}/01/01", end_date=f"{args.years[1]}/12/31",
                   crop=setup["crop"], irrigation=setup["irrigation"],
                   save_daily=False, max_workers=args.workers or study["workers"],
                   output_dir=str(out))
    if setup["irrigation"] == "irrigated":
        options["irrigation_management"] = study["irrigation_management"]

    t0 = time.perf_counter()
    summary_file, _ = gac.simulate.run(**options)
    elapsed = time.perf_counter() - t0

    import pickle
    import pandas as pd
    with open(summary_file, "rb") as fh:
        df = pd.concat(pickle.load(fh), ignore_index=True)
    failed = int(df["error"].notna().sum()) if "error" in df else 0
    result = {"cells": n, "mask_cells": total, "years": args.years, "setup": args.setup,
              "workers": options["max_workers"], "seconds": round(elapsed, 1),
              "seconds_per_cell": round(elapsed / n, 2), "failed_cells": failed,
              "summary_mb": round(Path(summary_file).stat().st_size / 1e6, 2),
              "mean_yield_t_ha": round(float(df["Dry yield (tonne/ha)"].mean()), 2),
              "mean_irrigation_mm": round(float(df["Seasonal irrigation (mm)"].mean()), 1)}
    (out / "benchmark.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
