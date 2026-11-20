# Mekong irrigation potential

Demonstration case for the GeoAquaCrop toolchain: how much rice production on today's rainfed rice land in the Mekong basin could increase under irrigation, where, at what irrigation water demand, and how this changes under future climate (demand-side potential, no water-supply constraint). The full study design is in [docs/plan.md](docs/plan.md).

## Layout

| Path | Content |
| --- | --- |
| `configs/study.yaml` | Study settings and `data_root` (the only machine-specific value) |
| `configs/<series>_<setup>.yaml` | One config per simulation run (written by the run driver) |
| `analysis/mekong_irrigation_potential/` | Pipeline code: preprocessing calls, run driver, post-processing |
| `inputs/` | Domain outline; `inputs/observed/` holds the validation tables (see its README) |
| `reports/`, `figures/`, `tables/` | Outputs for the paper |
| `docs/` | Plan, decisions log and method notes (crop calendar, post-processing, validation, figures) |
| `analysis/observed_data/` | Download and parsing scripts for the observed statistics (copies; absolute paths) |

Data (climate, static inputs, run outputs) lives outside git under `data_root`.

## Environment

```bash
conda env create -f environment.yml      # creates `mekonggac`
conda activate mekonggac
# stage packages with study-specific changes, as editable checkouts next to this repo:
pip install -e ../geoaquacrop_preprocess
pip install -e "../geoaquacrop_simulate[correction]"
```

Until the stage changes are released, `environment.yml` pins the PyPI versions. The editable installs above override them. Each run config records the exact stage commits (`analysis/mekong_irrigation_potential/provenance.py`).

Run long jobs from a terminal: `caffeinate -i python ...`.
