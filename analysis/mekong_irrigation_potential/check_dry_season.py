"""Check: cells and seasons with dry-season yield below a threshold (docs/crop_calendar.md, known issue 1).

    python -m analysis.mekong_irrigation_potential.check_dry_season [--threshold 2]

For every IR_DS run (spin-up season dropped), prints the number of cells whose
mean yield is below the threshold, the share of seasons below it (area-weighted),
the lowest cell mean, and the area-weighted mean yield per latitude band.
"""

import argparse

import numpy as np
import pandas as pd

from .prepare_inputs import load_study
from .results import YIELD, load_run
from .run_matrix import build_runs

BANDS = [0, 14, 18, 22, 40]
BAND_LABELS = ["<14N", "14-18N", "18-22N", ">22N"]


def check(run_id, threshold, study):
    d = load_run(run_id, study)
    cell = d.groupby("cell_id").agg(Y=(YIELD, "mean"), A=("area_ha", "first"), y=("y", "first"))
    band = pd.cut(cell["y"], BANDS, labels=BAND_LABELS)
    row = dict(run=run_id,
               cells_below=int((cell["Y"] < threshold).sum()),
               seasons_below_pct=round(100 * np.average(d[YIELD] < threshold, weights=d["area_ha"]), 2),
               cell_min=round(cell["Y"].min(), 2),
               mean=round(np.average(cell["Y"], weights=cell["A"]), 2))
    for label, g in cell.groupby(band, observed=True):
        row[f"mean {label}"] = round(np.average(g["Y"], weights=g["A"]), 2)
    return row


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--threshold", type=float, default=2.0, help="t/ha")
    args = parser.parse_args(argv)

    study = load_study()
    rows = [check(r["run_id"], args.threshold, study) for r in build_runs(study) if r["setup"] == "IR_DS"]
    table = pd.DataFrame(rows).set_index("run")
    with pd.option_context("display.width", 200, "display.max_columns", 20):
        print(f"Dry-season yield (t/ha), threshold {args.threshold} t/ha")
        print(table.to_string())


if __name__ == "__main__":
    main()
