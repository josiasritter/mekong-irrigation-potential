"""Production runs: every climate series x setup (docs/plan.md §4).

    python -m analysis.mekong_irrigation_potential.run_matrix --list
    python -m analysis.mekong_irrigation_potential.run_matrix                 # run all runs that are ready
    python -m analysis.mekong_irrigation_potential.run_matrix --wait 15       # ... and keep waiting for climate data
    python -m analysis.mekong_irrigation_potential.run_matrix --only nex_GFDL-ESM4_historical

21 climate series (AgERA5; 4 NEX GCMs x historical; 4 GCMs x 2 SSPs x 2 periods)
x 3 setups (RF_WS, IR_WS, IR_DS) = 63 runs. AgERA5 runs on the 0.1 deg grid, NEX
on the 0.25 deg grid (configs/study.yaml, `grids`).

Each run:
- writes its settings and code provenance to configs/runs/<run_id>.yaml;
- runs geoaquacrop_simulate into <grid folder>/runs/<run_id>/;
- writes run_complete.json there (runtime, cells, failed cells) when done.
A run is skipped when run_complete.json exists (unless --force) and waits when
its climate files are not there yet. Runs execute one at a time; the simulate
stage itself is parallel over cells (`workers` in configs/study.yaml).

Run from a terminal at the repository root, e.g. with
`caffeinate -i python -m analysis.mekong_irrigation_potential.run_matrix --wait 15`.
"""

import argparse
import json
import logging
import pickle
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import yaml

from .prepare_inputs import (CLIMATE_VARS, REPO_ROOT, calendar_dir, climate_dir, grid_root,
                             load_study, logged, static_dir)
from .provenance import provenance

CONFIG_DIR = REPO_ROOT / "configs" / "runs"


def climate_series(study):
    """All climate series in run order: AgERA5, NEX historical, NEX future."""
    series = [dict(id="agera5", source="agera5", gcm="obs", scenario="obs",
                   years=study["climate_series"]["agera5"]["years"], co2_scenario=None)]
    nex = study["climate_series"]["nasanex"]
    for gcm in nex["gcms"]:
        series.append(dict(id=f"nex_{gcm}_historical", source="nasanex", gcm=gcm,
                           scenario="historical", years=nex["historical"], co2_scenario=None))
    for gcm in nex["gcms"]:
        for ssp in nex["scenarios"]:
            for period, years in nex["periods"].items():
                series.append(dict(id=f"nex_{gcm}_{ssp}_{period}", source="nasanex", gcm=gcm,
                                   scenario=ssp, years=years, co2_scenario=ssp))
    return series


def build_runs(study):
    """One run per climate series and setup, with all simulate settings."""
    runs = []
    for s in climate_series(study):
        res = study["grids"][s["source"]]
        static = static_dir(study, res) / "processed"
        weather = climate_dir(study, s["source"], s["gcm"], s["scenario"]) / "processed"
        start, end = s["years"]
        for setup_id, setup in study["setups"].items():
            run_id = f"{s['id']}_{setup_id}"
            settings = dict(
                weather_path=str(weather),
                soil_path=str(static),
                pheno_path=str(calendar_dir(study, res)),
                spam_path=str(static),
                spam_file=str(static / f"spam{study['crop_mask']['spam_year']}_physical_area.nc"),
                cell_mask=str(static / "rainfed_rice_mask.nc"),
                start_date=f"{start}/01/01", end_date=f"{end}/12/31",
                crop=setup["crop"], irrigation=setup["irrigation"],
                co2_scenario=s["co2_scenario"],
                save_daily=False,
                max_workers=study["workers"],
                output_dir=str(grid_root(study, res) / "runs" / run_id),
            )
            if setup["irrigation"] == "irrigated":
                settings["irrigation_management"] = dict(study["irrigation_management"])
            runs.append(dict(run_id=run_id, series=s, setup=setup_id, cell_resolution=res,
                             settings=settings))
    return runs


def climate_ready(run):
    """True when the four climate files of the run's period exist."""
    start, end = run["series"]["years"]
    weather = Path(run["settings"]["weather_path"])
    return all((weather / f"{v}{start}{end}.nc").exists() for v in CLIMATE_VARS)


def complete_file(run):
    return Path(run["settings"]["output_dir"]) / "run_complete.json"


def execute(run):
    """Run one simulation and record its outcome."""
    import geoaquacrop as gac

    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    record = {k: run[k] for k in ("run_id", "series", "setup", "cell_resolution", "settings")}
    record["provenance"] = provenance()
    with open(CONFIG_DIR / f"{run['run_id']}.yaml", "w") as fh:
        yaml.safe_dump(record, fh, sort_keys=False)

    # geoaquacrop_simulate configures logging once per process; reset it so
    # every run writes to its own log file
    for handler in logging.getLogger().handlers[:]:
        logging.getLogger().removeHandler(handler)

    print(f"[{datetime.now():%Y-%m-%d %H:%M}] start {run['run_id']}", flush=True)
    t0 = time.perf_counter()
    summary_file, _ = gac.simulate.run(**run["settings"])
    seconds = time.perf_counter() - t0

    with open(summary_file, "rb") as fh:
        summary = pd.concat(pickle.load(fh), ignore_index=True)
    cells = summary["cell_id"].nunique()
    failed = int(summary.loc[summary["error"].notna(), "cell_id"].nunique()) if "error" in summary else 0
    outcome = dict(run_id=run["run_id"], finished=datetime.now().isoformat(timespec="seconds"),
                   seconds=round(seconds, 1), cells=int(cells), failed_cells=failed,
                   summary_file=str(summary_file), provenance=record["provenance"])
    complete_file(run).write_text(json.dumps(outcome, indent=2))
    print(f"[{datetime.now():%Y-%m-%d %H:%M}] done  {run['run_id']}: {cells} cells, "
          f"{failed} failed, {seconds / 3600:.2f} h", flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--list", action="store_true", help="Show the runs and their status")
    parser.add_argument("--only", nargs="+", default=[],
                        help="Run ids or prefixes to run, e.g. agera5 nex_GFDL-ESM4_historical")
    parser.add_argument("--wait", type=float, metavar="MINUTES",
                        help="Keep checking for newly available climate data every MINUTES")
    parser.add_argument("--max-wait-hours", type=float, default=72,
                        help="Stop waiting after this long without any run becoming ready")
    parser.add_argument("--force", action="store_true", help="Rerun completed runs")
    args = parser.parse_args(argv)

    study = load_study()
    runs = [r for r in build_runs(study)
            if not args.only or any(r["run_id"].startswith(p) for p in args.only)]

    if args.list:
        for r in runs:
            status = ("done" if complete_file(r).exists() else
                      "ready" if climate_ready(r) else "waiting for climate")
            print(f"{r['run_id']:45s} {r['cell_resolution']:>5} deg  {status}")
        return

    with logged(study, "run_matrix"):
        done = set() if args.force else {r["run_id"] for r in runs if complete_file(r).exists()}
        idle_since = time.time()
        while True:
            pending = [r for r in runs if r["run_id"] not in done]
            ready = [r for r in pending if climate_ready(r)]
            for run in ready:
                try:
                    execute(run)
                except Exception as error:          # keep going with the other runs
                    print(f"[{datetime.now():%Y-%m-%d %H:%M}] FAILED {run['run_id']}: {error!r}", flush=True)
                done.add(run["run_id"])
                idle_since = time.time()
            pending = [r for r in runs if r["run_id"] not in done]
            if not pending:
                print("All runs finished.")
                return
            if args.wait is None:
                print(f"{len(pending)} runs wait for climate data; rerun later or use --wait.")
                return
            if time.time() - idle_since > args.max_wait_hours * 3600:
                print(f"No new climate data for {args.max_wait_hours} h; stopping with {len(pending)} runs pending.")
                return
            time.sleep(args.wait * 60)


if __name__ == "__main__":
    main()
