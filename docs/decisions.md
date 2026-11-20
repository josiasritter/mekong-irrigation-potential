# Decisions log

Decisions that change or refine docs/plan.md. Newest first.

## 2026-11-20

- **No calibration or bias correction.** All results stay uncalibrated water-limited potentials. Explored and discarded: per-year `scale` factors (cannot be carried into the future), the `calibrate` lever (CCx or WP pushed to implausible values; CCx changes the irrigation demand), and a calibrated baseline with relative NEX changes.
- **Validation in the paper is light:** the model / observed yield factor per country (median and range over provinces with ≥ 10,000 ha in-basin rainfed rice), wet season (RF_WS) and dry season (IR_DS) (`tables/validation_factors.csv`). The detailed checks stay in docs/validation.md.
- **Figures (plan §7)** as described in docs/figures.md. Choices not fixed by the plan:
  - map extent cropped to the rainfed rice cells (none north of 22.5°N);
  - plain lat/lon axes instead of cartopy;
  - dots for GCM disagreement, as in the High Plains figures;
  - bar error bars = 4-GCM range per SSP;
  - NEX historical shown next to AgERA5 (bars, matrix rows);
  - two added 4 × 6 matrix figures (yields; irrigation and yield gain per irrigation water) for all scenarios, A4.
- **Mean instead of median over the crop years** (plan §5 said medians), for all base indicators (`postprocess.period_statistic: mean`). Reason: the wet-season gain comes mostly from drought years, which the median-year value hides (basin `G_ws` 0.31 t/ha mean against 0.22 t/ha median). Using the mean for all variables keeps `G_ws = Y_IR_WS − Y_RF_WS`, and production and volumes become expected annual values. Dry-season values change by < 1 %. The ensemble statistic over the 4 GCMs stays the median.
- **Wording:** "low water cost" is replaced by "high yield gain per irrigation water" (class 3; ambiguous term).
- **Promising classes:** thresholds = top quarter of each scenario's own map (was: AgERA5 thresholds held fixed, which made most of the future area "high gain, low water cost").
- **Change maps** are NEX future − NEX historical of the same GCM (climate-input consistent).
- **Absolute future values = 4-GCM median of the NEX future runs** (replaces plan §5 "AgERA5 historical + median Δ"; option 1 of three).
  - Reason: the NEX baseline (1985–2014) is 11 years earlier than AgERA5 (1996–2025), so AgERA5 + Δ counted about 11 years of CO₂ rise and warming twice. Basin `P_G_tot`, SSP2-4.5 2071–2100: 44.5 Mt (AgERA5 + Δ) against 42.1 Mt (NEX).
  - Futures are compared with NEX historical; AgERA5 stays the historical reference.
  - Affected: future bars, the future rows of the matrix figures, the future promising panels (plus a NEX historical panel), `future_absolute` in the regional tables, and the top-10 change column (now relative to NEX historical).
  - Not affected: change maps, Δ, agreement, historical maps.
- **CO₂:** no fixed-CO₂ runs for now. The paper explains qualitatively that future yield gains come mainly from CO₂ fertilisation. A cheap check (1 GCM, ssp585 far, 3 runs) stays an option.
- **Ensemble median of the 4 GCMs:** the mean of the two middle members.
- **Post-processing (plan §5)** implemented as described in docs/postprocessing.md. Choices not fixed by the plan:
  - seasons grouped into crop years (wet season + following dry season; transplanting before 1 May → previous crop year); the dry season has 29 crop years per period, the wet season 30;
  - NEX indicators moved to the 0.1° grid (nearest 0.25° mask cell) for maps, ensemble statistics and aggregation;
  - absolute future = AgERA5 + median Δ per indicator (replaced later the same day by the 4-GCM median of the NEX future runs, see above);
  - regional ensemble statistics computed from regional aggregates of each member;
  - provinces = GADM 4.1 level 1, cells assigned by their centre;
  - "promising" classes from the top quartile (by area) of AgERA5 historical `G_tot` and `WP_exp`, thresholds fixed for the futures;
  - top-province ranking only for provinces with ≥ 10,000 ha rainfed rice;
  - season failed = dry yield < 0.1 t/ha; truncated = harvested before the planned season length.
- **Validation (plan §6), choices not fixed by the plan** (docs/validation.md):
  - observed yield per planted area where reported, because the model counts failed seasons; otherwise per harvested area;
  - compared as paddy at 14 % moisture (model dry matter ÷ 0.86; Thai OAE values converted from 15 %);
  - model province value = rainfed-rice-area-weighted mean of the in-basin simulated cells;
  - detrended r reported next to raw r;
  - country series only for years whose observed provinces hold ≥ 80 % of the in-basin rainfed rice area;
  - drought anomalies relative to a linear trend fitted without 2015, 2016, 2019, 2020;
  - reference GeoJSONs in harvest years (simulate convention): wet = crop year, dry = crop year + 1.
  - Thailand outside irrigation zones used as a rainfed sensitivity check.
  - Viet Nam: mùa = wet season; Laos: lowland rainfed = wet season, upland not compared.
- **Production column of geoaquacrop_simulate** (`production_tonnes`) not used. All runs simulate the same cells (rainfed rice mask), and their per-hectare yields and irrigation do not depend on SPAM areas. Only this convenience column does: it multiplies the yield by the SPAM area of the run's irrigation type, i.e. the cell's *irrigated* rice area for the IR runs. Our question needs today's *rainfed* area in all setups, so production and volumes are computed in post-processing from the rainfed rice area.

## 2026-11-19

- **Mask:** rainfed rice > 1 % of the cell area (was > 100 ha), so the threshold means the same on both grids. 0.1°: 3,150 cells, 5.06 Mha (98.6 % of the basin's rainfed rice); 0.25°: 580 cells, 5.07 Mha (98.5 %).
- **Resolution:** two grids, following the climate data. AgERA5 runs at 0.1°, NEX-GDDP-CMIP6 (historical and future) at 0.25°. Each grid has its own static inputs, mask and calendar (`configs/study.yaml`: `grids`, `grid_dirs`). All simulations run locally.
- **Overlapping seasons removed** in geoaquacrop_preprocess (`ricecalendar_marc`, `groups=(1, 3)`, `min_fallow_days=7`). Empty cells take all seasons from one neighbour; missing seasons come from the nearest cell that has them; seasons that would overlap, or leave less than 7 days fallow, are moved by the fewest days (earlier or later). Result: no overlap and ≥ 7 days fallow in every cell. Details and numbers in docs/crop_calendar.md.
- **MARC's own data:** confirmed that observed groups 1 and 3 overlap in 8.1 % of the cells observing both (paper: groups estimated separately from sampled fields; Sect. 2.3, 3.4).
- **Production runs complete:** all 63 runs, 0 failed cells (`run_complete.json` per run). The NASA THREDDS server failed with HTTP 503/504 for several hours on 2026-11-18; the NEX series that broke off were completed by a second download pass.
- **Dry-season check (< 2 t/ha):** no cell in any `IR_DS` run has a mean yield below 2 t/ha (`check_dry_season.py`). Lowest cell mean: 3.5 t/ha (AgERA5), 3.8–4.2 t/ha (NEX historical). Below 2 t/ha in at most 0.3 % of historical seasons. Details in docs/crop_calendar.md, known issue 1.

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
