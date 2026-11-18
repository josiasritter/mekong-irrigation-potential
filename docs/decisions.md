# Decisions log

Decisions that change or refine docs/plan.md. Newest first.

## 2026-11-19

- **Mask:** rainfed rice > 1 % of the cell area (was > 100 ha), so the threshold means the same on both grids. 0.1°: 3,150 cells, 5.06 Mha (98.6 % of the basin's rainfed rice); 0.25°: 580 cells, 5.07 Mha (98.5 %).
- **Resolution:** two grids, following the climate data. AgERA5 runs at 0.1°, NEX-GDDP-CMIP6 (historical and future) at 0.25°. Each grid has its own static inputs, mask and calendar (`configs/study.yaml`: `grids`, `grid_dirs`). All simulations run locally.
- **Overlapping seasons removed** in geoaquacrop_preprocess (`ricecalendar_marc`, `groups=(1, 3)`, `min_fallow_days=7`). Empty cells take all seasons from one neighbour; missing seasons come from the nearest cell that has them; seasons that would overlap, or leave less than 7 days fallow, are moved by the fewest days (earlier or later). Result: no overlap and ≥ 7 days fallow in every cell. Details and numbers in docs/crop_calendar.md.
- **MARC's own data:** confirmed that observed groups 1 and 3 overlap in 8.1 % of the cells observing both (paper: groups estimated separately from sampled fields; Sect. 2.3, 3.4).

## 2026-11-18

- **Crop calendar simplified:** wet season = MARC group 1 (`PaddyRice1`), dry season = MARC group 3 (`PaddyRice2` in the study's calendar file; same AquaCrop crop). The local dry-season calendar is documented as an explored alternative in docs/crop_calendar.md (appendix) and selectable with `calendar.dry_season: local`.
- **Cold stress in the north accepted.** After the historical runs, check and map cells with dry-season yield < 2 t/ha.
- **Open (resolved 2026-11-19):** wet and dry seasons overlapped on 28.5 % of the rainfed rice area, mostly because of gap filling.
- **Resolution:** benchmark: 2.46 s (0.1°) vs 2.40 s (0.25°) per cell with 4 workers; run time scales with the cell count.

## 2026-11-17 (second round)

- **GCMs confirmed:** MPI-ESM1-2-HR (not "MRI-ESM1-2-HR").
- **Irrigation (D3):** AquaCrop net irrigation requirement at 100 % TAW, `irrigation_management={'irrigation_method': 4, 'NetIrrSMT': 100}`, for `IR_WS` and `IR_DS`. Report net irrigation, deep percolation and runoff; give gross demand as a range with literature efficiencies.
- **SPAM 2020 (D5):** V2r2. It downloads without credentials from a public Dropbox link and has the same structure as V1r0 (details in the geoaquacrop_preprocess PR). Basin rainfed rice: 5.16 Mha at the native grid (V1r0: 5.11 Mha).
- **Default grid of geoaquacrop_preprocess:** 0.1° (was 0.05°). Historical runs use 0.1°. Future-run resolution: see step1_code_inspection.md §F.
- **Wet/dry seasons from MARC:** local dry-season calendar (superseded 2026-11-18, see above). `PaddyRice3` was dropped from the simulate PR (reverted); geoaquacrop_preprocess offers `calendar_type='group'` (branch `feature/marc-group-calendar`).
- **SPAM aggregation bug:** crop areas were inflated when aggregating to the model grid (+36 % at 0.1°, +54 % at 0.25°). Fixed on `feature/spam2020-v2r2-default-0.1deg`. Basin rainfed rice is now 5.14 Mha (exact at the native 5′ grid: 5.16 Mha). Mask: 3,259 cells at 0.1° (> 100 ha).
- **Spin-up:** each run starts one year before its reporting period, and the first season is dropped.

## 2026-11-17

- **GCMs:** ACCESS-CM2, GFDL-ESM4, MPI-ESM1-2-HR, MRI-ESM2-0 (all r1i1p1f1). This replaces UKESM1-0-LL with ACCESS-CM2. All six ET₀ variables are complete in NEX-GDDP-CMIP6 for `historical`, `ssp245` and `ssp585`.
- **Crop calendar:** MARC for the wet season in the first production runs. The calendar test (plan §3) is deferred. A light validation of the MARC runs (plan §6, checks 1–3) decides whether adaptive planting is still tested.
- **Soil water at season start (D4):** keep the current assumption (reset to field capacity at each planting, `off_season=False`).
- **Stage versions:** geoaquacrop_simulate 0.2.0 and AquaCrop-OSPy 3.1.2. Preprocess changes P1–P3 merged upstream (geoaquacrop_preprocess PR #14).

## 2026-11-13

- Data root `~/data/mekong`, one preprocessing working directory per climate series (configs/study.yaml).
