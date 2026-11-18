# Mekong case study: demand-side irrigation potential of rainfed rice land

Prompt for GitHub Copilot (agent mode). Read this whole file before writing code.

## 0. Context and ground rules

We are building a demonstration case for a scientific article presenting the
GeoAquaCrop toolchain (`pip install geoaquacrop`; repos:
https://github.com/aquacropos/geoaquacrop, `geoaquacrop_preprocess`,
`geoaquacrop_simulate`, `geoaquacrop_visualize`). The toolchain runs
AquaCrop-OSPy per grid cell using gridded global inputs.

Research question: **How much could rice production on today's rainfed rice land
in the Mekong basin increase if that land were irrigated, where is the gain
largest, how much irrigation water would it need, and how does this change
under future climate?** This is a demand-side (biophysical) potential: no
water-supply constraint is applied.

Rules for you (Copilot):

1. Inspect the installed packages and the repo code before writing anything.
   Several items below say "check how X is implemented". Report what you find
   and propose the minimal change before implementing it.
2. Do not change the public API of the stage packages without asking. New
   functionality goes into a separate analysis folder:
   `analysis/mekong_irrigation_potential/`.
3. Everything must be resumable: skip steps whose outputs already exist unless
   `--force` is given. Log to file. Write one YAML/JSON config per run.
4. Production runs must not write daily outputs (only seasonal summaries) unless
   explicitly enabled. Check how `geoaquacrop_simulate.run` controls this.
5. Use plain, well-commented Python. No notebooks for the pipeline itself
   (notebooks are fine for figures at the end).

## 1. Fixed settings

| Item | Value |
| --- | --- |
| Domain polygon | `/Users/ritterj1/PythonProjects/aquacropgrid-preproc/inputdata/mekong/basin_outline/mekong_jrc_outline.geojson` (EPSG:4326) |
| Grid resolution | 0.1° |
| Crop | Paddy rice. Season 1 = wet season; season 2 = dry season |
| Crop area mask | SPAM 2020 physical area, rainfed rice. Same mask for all periods and scenarios (today's rainfed land held constant). Simulate only cells with rainfed rice area > 100 ha (make the threshold a config value). |
| Aggregation weights | SPAM 2020 rainfed rice area per cell |
| Past climate (ensemble of two) | (a) AgERA5, 1996–2025; (b) NASA NEX-GDDP-CMIP6 `historical`, 1985–2014, one series per GCM |
| Future climate | NEX-GDDP-CMIP6, scenarios `ssp245` and `ssp585`, periods 2031–2060 and 2071–2100 |
| GCMs | ACCESS-CM2 (r1i1p1f1), GFDL-ESM4 (r1i1p1f1), MPI-ESM1-2-HR (r1i1p1f1), MRI-ESM2-0 (r1i1p1f1) — updated 2026-11-17, see docs/decisions.md |
| CO₂ | Transient. Historical: observed series. Future: scenario-specific SSP2-4.5 / SSP5-8.5 concentration series. See §2.4. |
| Reporting periods | `hist_agera5` 1996–2025; `hist_nex` 1985–2014; `near` 2031–2060; `far` 2071–2100 |

Three management setups, run separately:

| Run id | Season | Calendar | Irrigation |
| --- | --- | --- | --- |
| `RF_WS` | wet (season 1) | final calendar (§3) | rainfed |
| `IR_WS` | wet (season 1) | final calendar (§3) | irrigated |
| `IR_DS` | dry (season 2) | MARC season-2 dates (never adaptive) | irrigated |

Total production matrix: 21 climate series (1 AgERA5 + 4 NEX historical +
4 GCM × 2 SSP × 2 periods) × 3 setups = 63 runs of 30 years each.

## 2. Phase 1 — preprocessing

### 2.1 Static inputs (once)

Run `gac.preprocess.soil` and `gac.preprocess.crop_area` for the domain at
0.1°. Use SPAM 2020. Produce the simulation mask (`rainfed_rice_mask.nc`,
boolean + area in ha) from the rainfed rice physical area and the threshold.

### 2.2 Crop calendars (two candidates for the test in §3)

The default GGCMI calendar has been tested and does not work well here. Do
**not** use it.

- Candidate A: MARC regional rice calendar. A preprocessing script for MARC
  exists in `geoaquacrop_preprocess` — find it, run it on the 0.1° grid, and
  produce `cropcalendar_marc.nc` with planting DOY and season length for
  season 1 and season 2.
- Candidate B: adaptive planting using AquaCrop-OSPy's precipitation-threshold
  planting rule. **Check** whether `geoaquacrop_simulate` already exposes
  AquaCrop-OSPy's planting-date options (search for planting / sowing / rainfall
  threshold in the config and in `run_aquacrop.py`). If not, propose the
  smallest change that lets a run use: earliest planting date, latest planting
  date, cumulative-rainfall threshold and window length, per cell, taken from
  a calendar file. Use the MARC season-1 window as the search window.

### 2.3 Climate

AgERA5 for 1996–2025: standard `gac.preprocess.weather` call with CDS token.

NEX-GDDP-CMIP6: the preprocessing selects the climate source by year
automatically (past → AgERA5, future → NEX). We need NEX **historical**
(1985–2014) as well. **Check** how the source is chosen and add an explicit
override (e.g. `climate_source='nasanex'`) so that `historical` 1985–2014 can
be fetched for each GCM. For the GCMs listed, confirm in the NCCS THREDDS
catalogue that all variables needed for ET0 (tasmax, tasmin, pr, rsds, hurs,
sfcWind) exist for both `historical` and the two SSPs; if a variable is
missing for a model, stop and report.

**Check** whether the NEX download fetches global files or subsets to the
domain (OPeNDAP / NetCDF-subset). If global, estimate the volume for 600
model-years × 6 variables and tell me before starting; we will then run the
download on a machine with fast network and ≥3 TB scratch. Downloads must be
resumable per file.

Output naming: `processed/climate/<source>/<gcm>/<scenario>/<var><start>-<end>.nc`
with `source ∈ {agera5, nasanex}`; for AgERA5 use `gcm=obs`, `scenario=obs`.

### 2.4 CO₂

**Check** what CO₂ series AquaCrop-OSPy and `geoaquacrop_simulate` use for
years beyond the observed record (default Mauna Loa file). For future runs we
need scenario-specific annual mean concentrations for SSP2-4.5 and SSP5-8.5
(Meinshausen et al. 2020; the ISIMIP3b `co2` files are a convenient source).
Add a `co2_path` run option if it does not exist, and write the two CO₂ files
to `analysis/mekong_irrigation_potential/inputs/co2_<scenario>.csv` in the
format AquaCrop-OSPy expects.

## 3. Phase 2 — crop calendar test (AgERA5 only)

Purpose: decide the wet-season calendar used in all production runs.

Runs: `RF_WS` with Candidate A and with Candidate B, AgERA5, 2010–2020
(11 seasons), full rainfed-rice mask. Daily output may be on here if useful.

Compare:

1. Province-level correlation of modelled wet-season yield anomalies
   (detrended) with observed wet-season rice yield anomalies (data from §6).
   Report Pearson r and RMSE per province and basin-wide, area-weighted.
2. Share of cells × years with failed, truncated or zero-yield seasons.
3. Planting-date plausibility: distribution of simulated planting DOY vs MARC
   DOY and, if available, EO-derived transplanting dates (see §6).
4. Mean yield level vs observed (bias).

Write a short Markdown report with maps and tables
(`reports/calendar_test.md`). Then stop and ask me which setup to use. Also
test and report a hybrid: adaptive planting constrained to the MARC season-1
window (earliest/latest date from MARC). Expected outcome is the hybrid, but
decide on the numbers.

## 4. Phase 3 — production runs

For each of the 21 climate series and the 3 setups, write one run config
(`configs/<series>_<setup>.yaml`) and run `gac.simulate.run`. Implement a
driver `run_matrix.py` that:

- builds the list of 63 runs from the settings in §1,
- skips completed runs (summary file present and complete),
- runs sequentially or over N workers (configurable; the simulate stage is
  already parallel over cells, so default to one run at a time),
- records runtime per run, so we can extrapolate HPC needs after the first.

Irrigation: **check** how `irrigation='irrigated'` is implemented in
`geoaquacrop_simulate` (which AquaCrop-OSPy IrrMethod, thresholds, max
irrigation per event, and whether it reports seasonal irrigation in mm). For
paddy rice we want full irrigation that removes water stress; report seasonal
net irrigation (mm) and, if the engine provides it, deep percolation, so
gross requirement can be discussed. Do not change the method without asking.

Dry-season crop (`IR_DS`): use MARC season-2 planting dates even if the
adaptive rule is chosen for the wet season. Use the same mask (today's
rainfed rice cells).

## 5. Phase 4 — post-processing

Build `postprocess.py` producing one NetCDF per (climate series, setup) with
per-cell, per-year: yield (t/ha), seasonal irrigation (mm), ET (mm),
precipitation in season (mm), planting DOY, harvest DOY, season failed flag.

Then per cell and per 30-year reporting period, compute medians over the
30 years, and from them:

```
G_ws   = Y(IR_WS) − Y(RF_WS)                 # wet-season yield gain, t/ha
Y_ds   = Y(IR_DS)                            # added dry-season crop, t/ha
G_tot  = G_ws + Y_ds                         # total potential, t/ha/year
I_ws   = Irr(IR_WS)                          # mm
I_ds   = Irr(IR_DS)                          # mm
I_tot  = I_ws + I_ds                         # mm/year
WP_exp = G_tot / (I_tot / 100)               # t per 1000 m3 of added irrigation, i.e. kg/m3
P_*    = yield × SPAM rainfed rice area      # production, t
```

Keep `G_ws` and `Y_ds` separate in every table and figure: the first is the
water-stress effect, the second a cropping-intensity effect.

Ensemble handling:

- NEX historical: one value per GCM; report the 4-GCM median as the NEX
  historical baseline, and AgERA5 separately. Never average AgERA5 with NEX.
- Future change for each GCM and SSP: Δ = future(GCM, SSP, period) −
  historical(GCM). Report the 4-GCM median Δ per SSP and the number of GCMs
  agreeing on the sign; also the 8-member (4 GCM × 2 SSP) range.
- Absolute future values for maps: AgERA5 historical + median Δ.

Aggregations (area-weighted): per country (CN, MM, LA, TH, KH, VN), per
province (GADM level 1, clipped to the basin), basin total. Output as CSV.

"Most promising areas": rank cells by `G_tot` and by `WP_exp`; also a simple
two-way classification (high gain / low water cost etc., quartile-based).
Produce a GeoTIFF/NetCDF stack and a CSV of the top-N provinces.

## 6. Phase 5 — validation and reference data

Collect into `inputs/observed/` with a README documenting source, URL,
download date and licence for each:

- Thailand: Office of Agricultural Economics (OAE), province-level area,
  production, yield for major (wet-season) rice and second (off-season) rice,
  as many years as available (also on data.go.th).
- Cambodia: MAFF annual reports and Census of Agriculture 2013 / 2023,
  wet-season and dry-season rice by province (Open Development Cambodia
  mirrors several tables).
- Viet Nam: General Statistics Office (GSO), rice area/production/yield by
  province and season (winter–spring, summer–autumn, autumn–winter / mùa).
- Laos: Lao Statistics Bureau statistical yearbooks, wet/dry season rice by
  province.
- National totals: FAOSTAT.
- Calendars / phenology for the calendar test: MARC itself, RiceAtlas (IRRI),
  and any published MODIS/Sentinel-based rice transplanting-date product for
  the Mekong.

Use `gac.simulate.build_reference` to turn the province tables into the
reference GeoJSON the simulate stage expects (one for wet-season, one for
dry-season yields).

Validation checks:

1. `RF_WS` (AgERA5, 1996–2025) vs observed wet-season yields: province-level
   bias, r, RMSE; time-series plots for the largest rice provinces.
2. Modelled wet-season irrigated-minus-rainfed gap vs observed
   (second-season − wet-season) yield difference by province. Treat this as a
   plausibility check only: the observed split is a proxy, and dry-season
   yields are higher for radiation and variety reasons too.
3. Drought years (2015–16, 2019–20): does `RF_WS` reproduce the observed
   yield dips?

Do not apply yield bias-correction in the production runs by default; keep it
as an optional step (`correction.method='scale'`, `scale_mode='local'`) and
report results both ways only if I ask.

## 7. Phase 6 — figures and tables for the paper

Minimum set (matplotlib/cartopy, 0.1° maps clipped to the basin, consistent
colour scales across periods):

1. Study domain: rainfed rice area (SPAM 2020), countries, main river.
2. Calendar test summary (one figure).
3. Historical (AgERA5) maps: `Y(RF_WS)`, `G_ws`, `Y_ds`, `G_tot`, `I_tot`,
   `WP_exp`.
4. Future change maps for `G_tot` and `I_tot`: near/far × ssp245/ssp585,
   with hatching where fewer than 3 of 4 GCMs agree on sign.
5. Country-level bars: production gain split into `G_ws` and `Y_ds`
   contributions, historical and future, with ensemble range.
6. "Most promising areas" map (gain vs water cost classes) and top-10
   province table.
7. Validation figure (modelled vs observed province yields; drought years).

Save figures as PDF and PNG under `figures/`, tables as CSV under `tables/`.

## 8. Order of work and checkpoints

1. Inspect code; answer every "check" item above in one message; propose any
   code changes. **Stop.**
2. Static inputs, calendars, AgERA5 climate, CO₂ files.
3. Calendar test and report. **Stop**, I pick the setup.
4. AgERA5 production runs (3 runs); first timing estimate → extrapolate to
   the full matrix and tell me whether HPC is needed.
5. NEX downloads (possibly on another machine), NEX runs.
6. Post-processing, validation, figures.
