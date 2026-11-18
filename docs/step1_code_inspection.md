# Step 1: code inspection, answers to the plan's "check" items

> Record of step 1. Later decisions supersede parts of it, e.g. the mask, grids, irrigation method, SPAM version and crop calendar; see docs/decisions.md and docs/crop_calendar.md.

Revision 2 (2026-11-17). Versions:

| Package | Version | Commit / source |
| --- | --- | --- |
| geoaquacrop_simulate | 0.2.0 | `82f5b26` |
| aquacrop (AquaCrop-OSPy) | 3.1.2 | PyPI |
| geoaquacrop_preprocess | 0.1.4 + branch `feature/nasanex-historical` | `05b3e60` |
| geoaquacrop (façade) | 0.1.2 | PyPI |

The first revision (2026-11-13, simulate 0.1.2 and aquacrop 3.1.0) raised the issues marked "fixed upstream" below.

A fresh `pip install geoaquacrop` resolves to simulate 0.2.0 and aquacrop 3.1.2. The façade pins only lower bounds, and simulate 0.2.0 requires `aquacrop>=3.1.2`. An existing environment needs `pip install -U geoaquacrop_simulate aquacrop`. The façade forwards keyword arguments, so the new options work through `gac.simulate.run` and `gac.preprocess.weather`.

## A. Status of the issues

| # | Issue | Status |
| --- | --- | --- |
| 1 | Seasonal precipitation/ET/WP summed over all seasons and repeated on every row | **Fixed upstream** (simulate 0.2.0) |
| 2 | No daily-output switch | **Partly fixed** (0.2.0 `save_daily=False` skips the file). Workers still return every cell's daily frames to the parent; about 3 MB per 30-year cell, or about 9 GB for 3,000 cells on a 16 GB Mac. Still open: S2 |
| 3 | CO₂ after 2009 from SRES A1B | **Fixed upstream** (aquacrop 3.1.2: Mauna Loa observations to 2025; simulate 0.2.0 `co2_scenario='ssp245'\|'ssp585'` for later years). The planned `co2_path` and study CO₂ files are no longer needed |
| 4 | Planting rule not exposed | **Fixed upstream** (0.2.0 `adaptive_planting={...}` for all cells; the actual sowing date is reported per season). A per-cell latest date is still not possible. Not needed while the calendar test is deferred |
| 5 | Irrigation settings fixed | **Fixed upstream** (0.2.0 `irrigation_management={...}` passes any AquaCrop `IrrigationManagement` setting). The default is still `SMT=[80, 80, 80, 0]`; see §C |
| 6 | Noon time stamps on NEX data make every cell fail | **Fixed upstream** (0.2.0); also normalised in preprocessing by P2 |
| 7 | NEX historical cannot be requested | **Fixed by P1** (branch, PR pending) |
| 8 | 360-day download fails; noleap loses 29 Feb | **Fixed by P2** (branch, PR pending) |
| 9 | Interrupted downloads accepted as complete | **Fixed by P3** (branch, PR pending) |
| 10 | No crop mask: every basin cell is simulated | Open: S4 |
| 11 | SPAM year from the simulation midpoint (SPAM 2010 for both historical periods) | Open: S4 |
| 12 | Deep percolation and runoff not in the seasonal summary | Open: S3 (needed for D3 with `save_daily=False`) |
| 13 | AquaCrop: adaptive planting shifts season 0 but not its harvest date | Open upstream (still in 3.1.2, `core.py`). Only matters with adaptive planting |

The other answers from revision 1 still hold:
- MARC script exists and its output is readable by the simulate stage.
- NEX downloads are spatial subsets of about 4.5 MB per variable-year, so about 17 GB for the full matrix.
- AquaCrop-OSPy no longer uses numba, so there is no per-worker compile on macOS.
- Soil water is reset to FC at each planting.
- The weather file name must match the simulation years.

## B. geoaquacrop_preprocess changes (implemented)

Branch `feature/nasanex-historical`, commit `05b3e60`. Pushed upstream: no (see the summary for the PR step).

- **P1** `climate_source='auto'|'agera5'|'nasanex'` in `run()` and `weather()`. `'auto'` is unchanged. One `select_climate_source()` serves validation and the run. Forcing `'agera5'` outside 1979 to last year raises.
- **P2** NCSS requests use `temporal=all`. Without any time parameter, NCSS returned one day, and an explicit 31 Dec gives HTTP 400 for 360-day models. Then `noleap`/`360_day` series are converted to the standard calendar per year, before ET₀:
  - inserted days: P = 0 (annual totals kept); other variables linear in time;
  - cells without data stay NaN, so the spatial gap-fill still works;
  - output attributes record the source calendar and the experiments used (`historical`, `ssp585`, `historical+ssp585`).
- **P3** NEX yearly files, AgERA5 zips, merged AgERA5 yearly files and `download_url()` write to `<file>.part` and move into place only on success.
- Tests: 142 passed offline (baseline 116 + 26 new).
- Live check: GFDL-ESM4 (`noleap`) and UKESM1-0-LL (`360_day`) for 2000 via `climate_source='nasanex'` give 366 days, 29 Feb present, stamps at midnight, no gaps inside the domain, plausible means.

GCM calendars in NEX-GDDP-CMIP6 (measured):

| GCM | Calendar |
| --- | --- |
| ACCESS-CM2 | `proleptic_gregorian` |
| GFDL-ESM4 | `noleap` |
| MPI-ESM1-2-HR | `proleptic_gregorian` |
| MRI-ESM2-0 | `proleptic_gregorian` |

All four have complete `tasmax, tasmin, pr, rsds, hurs, sfcWind` for `historical`, `ssp245` and `ssp585`.

## C. D3: irrigation options

### How AquaCrop-OSPy irrigates
- **Method 1 (soil-moisture threshold):** when root-zone depletion exceeds `(100 − SMT)%` of TAW in the current growth stage, it refills the root zone to field capacity, up to `MaxIrr` (25 mm/day).
- **Method 4 (net irrigation requirement):** keeps the root zone at `NetIrrSMT`% of TAW every day by adding exactly the deficit after ET. This is AquaCrop's mode for estimating net irrigation requirements (FAO AquaCrop manual, "net irrigation requirement").
- **Bunds** (`FieldMngt(bunds=True, z_bund=...)`) store water above the soil surface. Rain or irrigation above field capacity ponds instead of running off, then infiltrates or percolates.
- In every method the reported `Seasonal irrigation (mm)` is net (AppEff 100 %).

### Single-cell test
AquaCrop-OSPy's Hyderabad PaddyRice example climate, ClayLoam soil, 2000–2010, plantings on 1 Jul (wet) and 1 Dec (dry). These are illustrative magnitudes, not Mekong values. Seasonal means; DP = deep percolation, RO = runoff.

| Variant | Wet: yield t/ha | Wet: irr mm | Wet: DP / RO mm | Dry: yield t/ha | Dry: irr mm | Dry: DP / RO mm |
| --- | --- | --- | --- | --- | --- | --- |
| rainfed | 5.64 | 0 | 121 / 232 | 0.22 | 0 | 0 / 0 |
| M1 SMT [80,80,80,0] (current default) | 6.79 | 149 | 178 / 259 | **6.02** | 283 | 8 / 6 |
| M1 SMT [100,100,100,0] | 6.80 | 187 | 189 / 282 | 6.12 | 287 | 10 / 9 |
| M1 SMT 100 all stages | 6.84 | 243 | 201 / 297 | 6.82 | 404 | 13 / 12 |
| **M4 NetIrrSMT 100** | **6.84** | **216** | 170 / 309 | **6.82** | **390** | 6 / 13 |
| M4 NetIrrSMT 80 | 6.76 | 145 | 143 / 279 | 6.73 | 346 | 1 / 8 |
| bunds 0.2 m + M1 SMT100 | 6.81 | 183 | 459 / 5 | 6.12 | 287 | 18 / 0 |
| bunds 0.2 m + 10 mm/day ponding | 6.84 | 1040 | 1300 / 7 | 6.82 | 1040 | 678 / 0 |

Water-limited potential (AquaCrop "yield potential"): 6.88 t/ha wet, 6.85 t/ha dry.

### What this shows
1. **The current default is not stress-free.** It never irrigates in the late stage (`SMT=0`), so the dry-season crop loses about 12 % yield (Tr/TrPot 0.91). That would bias `Y_ds`, and so `G_tot`, low. In the wet season, rain usually covers the late stage and the loss is small.
2. **A stress-free setting reproduces the potential.**
   - M1 with SMT 100 in all stages and M4 with NetIrrSMT 100 both give the potential yield.
   - M4 needs 4–11 % less water. Method 1 refills to FC at the start of the day, anticipating that day's ET, so it overshoots slightly and adds percolation and runoff.
   - M4 is the method designed for net irrigation requirement.
3. **Bunds and ponding mostly change where water goes, not net demand.**
   - With bunds and threshold irrigation, net irrigation and yield barely change; runoff becomes percolation.
   - With maintained ponding, irrigation is set by an assumed ponding depth or percolation rate (1,040 mm here, mostly percolation), not by crop demand. Percolation under puddled paddies depends on puddling and hardpan, which 0.1° SoilGrids textures do not resolve, so the number would be largely an assumption.
4. **Diminishing returns.** M4 at 80 % TAW gives 1–2 % less yield with 11–33 % less water. This could serve as a "deficit" sensitivity case.

### Recommendation
Your intuition is right: for a potential estimate, use a stress-free threshold.
- **Production runs:** `IR_WS` and `IR_DS` with `irrigation_management={'irrigation_method': 4, 'NetIrrSMT': 100}`. Yields are then the water-unconstrained potential, and irrigation is the net irrigation requirement (NIR) in the FAO sense. This needs no code change.
- **Reporting:**
  - NIR, plus deep percolation and runoff per season (S3);
  - gross requirement as NIR / efficiency for a literature range of paddy efficiencies, as a bracket rather than a simulated number.
- **Sensitivity (optional):**
  - AquaCrop-default-like M1 SMT [80, 80, 80, 0], to show how much `G_tot` depends on the definition;
  - M4 at 80 %, a near-potential case with less water.
- **Bunds and ponding:** not for production numbers; at most a discussion point. They would also need a new simulate option, since field management is not exposed.

## D. D5: SPAM 2020 version

- The code downloads **SPAM2020 V1r0** physical area (Dropbox). The yield URL points to V2r0.
- The latest release on Harvard Dataverse (doi:10.7910/DVN/SWPENT, dataset version 6.0, May 2026) is **SPAM2020 V2r2**: `spam2020V2r2_global_physical_area.geotiff.zip`, 66 MB.
- Dataverse requires a guestbook form (name, e-mail, institution) before any download, and mapspam.info refuses scripted requests (HTTP 403). The comparison is therefore not done yet.
- V1r0 reference structure, for the comparison:
  - 138 GeoTIFFs = 46 crops × technologies A/I/R;
  - names `spam2020_v1r0_global_A_<CROP>_<TECH>.tif`, which the code parses as `layer[-10:-6]` = crop and `layer[-5:-4]` = technology;
  - 4320×2160 at 5′, EPSG:4326, float32, NaN nodata, ha per pixel;
  - global `RICE_R` total 46.79 Mha.
- A download URL the tool can use without a guestbook is also needed for the preprocess PR. A Dataverse link would break the automated download for every user.

## E. Remaining simulate proposals

All additive, defaults unchanged, not implemented, awaiting approval:
- **S2:** with `save_daily=False`, workers return `daily=None` after the enrichers. This is needed for 30-year runs on the Mac.
- **S3:** per-season `deep_percolation_mm` and `runoff_mm` enrichers. Needed for the irrigation reporting in §C.
- **S4:** `cell_mask` (NetCDF + variable; only `True` cells are simulated) and `spam_file` (explicit SPAM file, overriding the midpoint rule).
- **S5:** per-cell latest planting date. Deferred with the calendar test.
