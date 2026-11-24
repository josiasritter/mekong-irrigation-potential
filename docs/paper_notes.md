# Mekong case study: notes for drafting the paper section

Everything needed to write the Mekong demonstration case, in one place.
- Numbers come from **docs/paper_numbers.md**, which is generated from the result tables. Rerun `python -m analysis.mekong_irrigation_potential.paper_numbers` after any change; do not copy numbers from elsewhere.
- This file holds the narrative, the definitions and the choices.
- Details live in the method notes (docs/postprocessing.md, validation.md, crop_calendar.md, figures.md) and in the decisions log (docs/decisions.md).

State: 2026-11-23. Analysis commit `4d25837` plus the relative-increase table and these notes.

---

## 1. Question and framing

**Research question.** How much could rice production on today's rainfed rice land in the Mekong basin increase if that land were irrigated? Where is the gain largest, how much irrigation water would it need, and how does this change under future climate?

**Framing for the text:**
- **Demand-side, biophysical potential.** No water-supply constraint, no land or labour constraint.
- **Today's rainfed land, held constant.** SPAM 2020 rainfed rice is kept for all periods and scenarios.
- **Water-limited potential yields.** The simulated yields are 2–4 times farm yields (§6), so the paper should not report absolute production in tonnes. Report:
  - per-hectare gains as potentials;
  - relative production increases (% of rainfed production), which are robust to the level bias;
  - irrigation depths and volumes (net requirement of a full canopy, an upper bound);
  - spatial patterns and rankings.
- **Two pathways to more production,** kept separate in every table and figure:
  - the wet-season gain `G_ws` is the water-stress effect: irrigating the existing wet-season crop;
  - the dry-season crop `Y_ds` is the cropping-intensity effect: adding a second, irrigated crop.

## 2. Study area and simulated land

- **Domain:** Mekong basin outline (JRC), `inputs/mekong_jrc_outline.geojson`.
- **Simulated cells:** rainfed rice physical area (SPAM 2020 V2r2) covers more than 1 % of the cell.
  - AgERA5 grid (0.1°): 3,150 cells, 5.06 Mha, 98.6 % of the basin's rainfed rice.
  - NEX grid (0.25°): 580 cells, 5.07 Mha.
- **Country shares of the simulated area:** Thailand 55 %, Cambodia 35 %, Laos 9 %, Viet Nam 1 %, Myanmar 0.3 %, China < 0.01 % (paper_numbers §1).
  - China's in-basin rice is mostly irrigated in SPAM, and its rainfed rice lies mostly in cells below the threshold.
  - No rainfed rice cell lies north of 22.5°N.
- **Aggregation:** provinces are GADM 4.1 level 1. Each cell is assigned to the province containing its centre. Weights are the SPAM 2020 rainfed rice area.

## 3. Data

| Input | Source, version | Use |
| --- | --- | --- |
| Historical climate | AgERA5 (Copernicus CDS), daily, 0.1°, 1995–2025 | reference historical run |
| Climate model data | NEX-GDDP-CMIP6 v2.0 (NASA; Thrasher et al. 2022), daily, 0.25° | historical 1984–2014; SSP2-4.5 and SSP5-8.5, 2030–2060 and 2070–2100 |
| GCMs | ACCESS-CM2, GFDL-ESM4, MPI-ESM1-2-HR, MRI-ESM2-0 (all r1i1p1f1) | all six ET₀ variables are complete for all three experiments |
| Reference ET₀ | FAO-56 Penman–Monteith, computed in geoaquacrop_preprocess | both climate sources |
| Soil | ISRIC SoilGrids, 6 layers 0–200 cm, via geoaquacrop_preprocess | soil hydraulic properties |
| Crop area | SPAM 2020 V2r2 (IFPRI), rainfed rice physical area | mask and weights |
| Crop calendar | MARC v1.0, Monsoon Asia Rice Calendar (Zhao et al. 2024, ESSD 16, 3893; doi:10.17595/20230728.001), groups 1 and 3 | transplanting and harvest dates |
| CO₂ | AquaCrop-OSPy's Mauna Loa observations to 2025, then the SSP2-4.5 / SSP5-8.5 pathway of each run | transient CO₂ |
| Regions | GADM 4.1 level 1 | aggregation |
| Observed yields | Thailand OAE; Cambodia MAFF; Laos LSB; Viet Nam NSO (formerly GSO); FAOSTAT | validation (§6); sources, dates and licences in `inputs/observed/README.md` and `sources_*.md` |

**Licences:** FAOSTAT is CC BY 4.0. The national statistics state no licence and are redistributed only as derived tables, with citations.

## 4. Model setup

**Engine:** AquaCrop-OSPy 3.1.2 through geoaquacrop_simulate 0.2.0 (commit `4f49186`). Inputs from geoaquacrop_preprocess 0.1.4 (commit `5af9daf`). Each run config records these (`configs/runs/*.yaml`, field `provenance`).

**Crop:** AquaCrop's default PaddyRice parameters, unchanged and uncalibrated: WP 19 g/m², CCx 0.95, HI₀ 0.43, AquaCrop's default cold and heat stress at pollination.

**Setups** (same cells, same crop, different calendar and water):

| Setup | Season | Calendar | Water |
| --- | --- | --- | --- |
| RF_WS | wet | MARC group 1 (transplanting Jul–Oct) | rainfed |
| IR_WS | wet | MARC group 1 | irrigated |
| IR_DS | dry | MARC group 3 (transplanting Nov–Feb) | irrigated |

**Irrigation:** AquaCrop net irrigation requirement (`irrigation_method 4`, `NetIrrSMT 100`). The root zone is kept at field capacity (100 % of total available water), so the crop is free of water stress.
- Seasonal net irrigation is reported. Deep percolation and runoff are kept as diagnostics.

**Soil water** is reset to field capacity at each transplanting (`off_season=False`).

**Calendar:**
- MARC gives one transplanting and harvest date per 0.5° cell and season, from Sentinel-1/2 imagery of 2019–2020. MARC does not separate rainfed from irrigated rice.
- Groups 1 and 3 are gap-filled and sequenced in geoaquacrop_preprocess, so the two seasons never overlap in a cell and leave at least 7 days fallow.
- MARC's own groups 1 and 3 overlap in 8 % of the cells that observe both (docs/crop_calendar.md).

**Runs:**
- **Climate series:** 21 = 1 AgERA5 + 4 NEX historical + 4 GCMs × 2 SSPs × 2 periods.
- **Total:** 21 series × 3 setups = 63 runs, 30 years each plus one spin-up year (dropped).
- **Reporting periods:** AgERA5 1996–2025; NEX historical 1985–2014; 2031–2060; 2071–2100.
- **Grids:** each climate source runs on its native grid (AgERA5 0.1°, NEX 0.25°), with its own static inputs, mask and calendar.
- **Completion:** all 63 runs finished with 0 failed cells, run locally (4 workers).

## 5. From runs to indicators

**Crop years.** A crop year is a wet season plus the following dry season; transplanting before 1 May counts to the previous crop year. Per period: 30 wet seasons and 29 dry seasons.

**Per cell:** the **mean** over the crop years of the reporting period. The plan said medians; the mean is used because the wet-season gain comes mostly from drought years (basin `G_ws`: 0.31 t/ha as mean, 0.22 t/ha as median). Then:

| Indicator | Definition | Unit |
| --- | --- | --- |
| `G_ws` | Y(IR_WS) − Y(RF_WS) | t/ha (dry matter) |
| `Y_ds` | Y(IR_DS) | t/ha |
| `G_tot` | `G_ws + Y_ds` | t/ha per year |
| `I_ws`, `I_ds`, `I_tot` | net irrigation; `I_tot = I_ws + I_ds` | mm (per season / per year) |
| `WP_exp` | `G_tot / I_tot`: yield gain per irrigation water | kg/m³ |
| `V_*` | `I × area` | m³ (reported as km³) |
| relative increase | Σ(`G_ws` × area) / Σ(`Y_RF_WS` × area) and Σ(`Y_ds` × area) / Σ(`Y_RF_WS` × area) over the region's cells (area = SPAM 2020 rainfed rice); per GCM, then median and range | % |

**Climate ensemble:**
- **Changes:** for each GCM, Δ = future run − historical run of the same GCM. The 4-GCM median is the mean of the two middle members.
  - Sign agreement: number of GCMs with the sign of the median.
  - Range: over the 8 members (4 GCMs × 2 SSPs).
- **Absolute future values:** the 4-GCM median of the NEX future runs, compared with NEX historical. AgERA5 is the historical reference.
  - The plan's "AgERA5 + Δ" was dropped because the two historical baselines are 11 years apart, which counted part of the CO₂ and warming twice.
- **Grid:** NEX results are moved to the 0.1° grid by nearest 0.25° mask cell (96 % of cells lie inside their 0.25° cell).
- **Regional values:** each GCM is aggregated first; the median and range are taken over the regional values.

**Most promising areas.** Classes from the top quarter of the rainfed rice area by `G_tot` ("high gain") and by `WP_exp` ("high gain per irrigation water"), computed separately for each scenario.
- Class 1 = both, 2 = high gain only, 3 = high gain per water only, 4 = other.
- The quarter is a relative ranking, not an agronomic threshold.

## 6. Validation (keep light in the paper)

**What was compared.** Wet season: RF_WS (AgERA5) against observed wet-season yields per province and crop year.
- Observed yield is per **planted** area where reported (the model counts failed seasons).
- Everything is compared as paddy at 14 % moisture.
- Dry season: IR_DS against observed dry-season (irrigated) yields.

**For the paper: the model / observed factor per country** (paper_numbers §5; provinces with ≥ 10,000 ha in-basin rainfed rice):
- **Wet season:** pooled factor 3.1 for the basin; Thailand 3.7, Cambodia 2.5, Laos 2.1, Viet Nam 1.5 (one province). Province range 1.5–4.4.
- **Dry season:** basin 2.3; province range 1.5–3.1.
- **Interpretation:** the expected gap between AquaCrop's water-limited yield and farm yields. Nutrients, pests, varieties and management are not modelled, and these limits are large on the sandy soils of NE Thailand and Cambodia.
- **Not caused by irrigated rice in the statistics:** outside Thai irrigation zones observed wet-season yields are the same (2.10 vs 2.12 t/ha).

**Optional sentences** (details in docs/validation.md):
- Year-to-year variation is reproduced moderately to well: detrended r = 0.60 (Thailand), 0.42 (Laos, Viet Nam). Cambodia has too few years.
- The 2019 drought is reproduced: Thailand −13 % modelled against −12 % observed.
- The 2015–16 El Niño shows in the statistics as reduced planting, not as lower yield per planted area; the model, which plants every season, shows no dip either.

**No calibration or bias correction** (decision 2026-11-20). Per-year scaling cannot be carried into the future, and calibrating a crop parameter would distort the irrigation demand.

## 7. Results: storyline and where the numbers are

All numbers: paper_numbers.md, section in brackets.

**R1. Potential today (AgERA5, §2).**
- `G_tot` ≈ 7.1 t/ha per year, about 96 % of it from the dry-season crop (`Y_ds` 6.75 t/ha).
- The wet-season gain is small on average (0.31 t/ha, +4.8 % of rainfed wet-season production; NEX historical +2.9 %): wet-season rainfall usually suffices.
- The wet-season gain is concentrated where wet-season rain is lowest: western Battambang (rain shadow of the Cardamom Mountains, about 350–390 mm), and parts of NE Thailand and the Viet Nam Central Highlands.
- Net irrigation is 438 mm per year (67 mm wet, 371 mm dry), 22 km³ per year for the basin. The highest demand is in NE Thailand (`I_tot` > 500 mm).
- Yield gain per irrigation water: 1.6 kg/m³ basin-wide. It is highest in northern Laos and parts of Cambodia, and lowest in NE Thailand.

**R2. Relative production increase per country (§4).**
- Irrigating today's rainfed land would roughly **double** its production: +104 % (NEX historical) / +109 % (AgERA5) basin-wide; Thailand about +104 %, Cambodia +105 %, Laos +99 %, Viet Nam +113 %.
- **Viet Nam:** say in the text that the basin part of Viet Nam has little rainfed rice land (54 kha, 1 % of the simulated area), so its values rest on few cells, and its validation on one province.
- The wet-season part is only +1 to +8 % (historical +1 to +6 %).
- **Uncertainty bracket of the dry-crop term.** In today's statistics, irrigated dry-season yields are 1.2–1.5 times rainfed wet-season yields; in the model about 1.0. Scaled to the statistics, the total would be about +130 to +150 % (Thailand 150 %, Cambodia 136 %, Laos 126 %).
  - This bracket is an upper value: today's dry-season rice grows on land that is already irrigated and better managed.
- **Dataset sensitivity:** AgERA5 against NEX historical differs by up to 8 points (Cambodia 113 vs 105 %). Treat changes below about 5 points as noise.
- **Caveat:** "+100 %" assumes a full second crop on all rainfed land, with water unlimited. Suitability (flood-recession areas around the Tonle Sap, soils), labour and markets are not considered.

**R3. Future climate (§3, §4; figures map_change, bars, matrices).**
- **Absolute gain rises in all scenarios.**
  - `G_tot` gains +1.3 to +1.5 t/ha per year by 2031–2060 and +1.5 to +1.75 t/ha by 2071–2100 (basin; all 4 GCMs agree).
  - The rise is driven mainly by CO₂ fertilisation, which raises rainfed and irrigated yields alike. Keep the explanation qualitative: no fixed-CO₂ runs (decision 2026-11-20).
- **Irrigation demand changes little and uncertainly.** Basin `I_tot`: +16 and +27 mm under SSP2-4.5 (3/4 and 4/4 GCMs); +1 and −1 mm under SSP5-8.5 (2–3/4).
  - The 8-member range spans about −45 to +80 mm.
  - The largest increases are in NE Thailand under SSP2-4.5 in 2071–2100.
- **Yield gain per irrigation water rises** (+0.24 to +0.36 kg/m³), because yields rise more than water use.
- **The relative increase stays about +100 %** in all futures (basin +99 to +103 %).
  - Exceptions: Thailand under SSP5-8.5 in 2071–2100 falls to +93 % (GCM range 80–102 %; −12 points, 4/4 GCMs agree), from heat at flowering in the dry season. Harvests in April at 14–18°N with Tmax around 41 °C; dry-season failures rise to 2.2 % of seasons (docs/crop_calendar.md, known issue 1).
  - Viet Nam rises to about +120 % (4/4 agree).

**R4. Where irrigation pays off most (§6, §7; map_promising, top-10 table).**
- Only 4–12 % of the area is in the top quarter for both gain and gain per water: gain and water productivity are negatively correlated.
- Class 1 by country (AgERA5): Viet Nam 10.5 %, Cambodia 8.4 % (largest patch in western Battambang), Laos 4.8 %, Thailand 0.5 % of the rainfed rice area. It is almost absent in Thailand, where gains are large but so is the water need.
- **Largest total gains** (area × gain): NE Thailand (Nakhon Ratchasima, Surin, Ubon Ratchathani, Buri Ram) and Cambodia (Kampong Thom, Banteay Meanchey, Battambang). The top 10 provinces hold about half of the basin's gain.
- **Future** (thresholds per scenario): the class pattern is fairly stable. Class 1 expands in Cambodia (NEX historical 12 % → 22–26 % by 2071–2100) and Laos (2 % → 15 %).

## 8. Figures and tables

All in `figures/` and `tables/`. Style matches the High Plains case; captions in docs/figures.md.

| Item | File | Draft caption |
| --- | --- | --- |
| Fig. | `map_historical` | Rainfed wet-season yield, wet-season gain from irrigation, irrigated dry-season yield, total gain, net irrigation and yield gain per irrigation water on today's rainfed rice land, AgERA5 1996–2025 (means over crop years; dry matter). |
| Fig. | `map_change` | Change in total gain (top row) and net irrigation (bottom row); columns 2031–2060 and 2071–2100 × SSP2-4.5 / SSP5-8.5; 4-GCM median of NEX future − NEX historical (1985–2014) of the same GCM; dots: fewer than 3 of 4 GCMs agree on the sign. |
| Fig. | `bars_production_gain` | Production gain per country, dry-season crop and wet-season gain, in Mt per year. Keep the tonnes and frame them in text and caption as water-limited potentials (2–4 times farm level, §6); quote the relative-increase table for the actual size of the increase. |
| Fig. | `map_promising` | Classes of high gain and high gain per irrigation water (top quarter of each panel's rainfed rice area), NEX and AgERA5 historical and four futures. |
| Fig. (SI?) | `matrix_yield`, `matrix_irrigation` | All setups and climate inputs; the basin mean in each panel. |
| Table | `relative_increase_country.csv` | Relative production increase per country and scenario, GCM range, statistics bracket. |
| Table | `validation_factors.csv` | Model / observed yield factor per country and season. |
| Table | `table_top10_provinces.csv` | Top 10 provinces by gain (drop the tonnes column; use the share of the basin gain). |
| Table (SI) | `summary_basin_country.csv`, `regional_indicators.csv` | All indicators by region, scenario and statistic. |

## 9. Limitations (for the discussion)

1. **Yield level:** water-limited potential, 2–4 times farm yields. Absolute tonnes are not meaningful, and relative values assume the gap acts proportionally.
2. **No water supply:** this is a demand-side potential. Whether 22 km³ per year of net irrigation (more as gross) is available is not assessed.
3. **Net irrigation only:** a full-canopy requirement and an upper bound for farms with smaller canopies. Conveyance and field losses are not included; gross demand is deliberately not estimated (decision 2026-11-23).
4. **Land and management held constant:** today's rainfed area; a second crop everywhere; no suitability, labour or flooding constraints; no change in varieties or calendars in the future.
5. **CO₂:** the future yield rise is mostly CO₂ fertilisation, which may be overestimated for nutrient-limited farms. Explained qualitatively; no fixed-CO₂ runs.
6. **Calendar:** MARC from 2019–2020, applied to all years and futures. No adaptive planting; the planned calendar test (plan §3) was not run.
7. **Crop parameters:** AquaCrop default PaddyRice for all rainfed rice, including upland rice (part of SPAM's rainfed rice in Laos).
8. **Climate:** 4 GCMs; NEX at 0.25° (future maps coarser than AgERA5). NEX historical yields and wet-season gains are lower than AgERA5 (e.g. wet-season gain 0.18 vs 0.31 t/ha); not examined further.
9. **Validation data:** uneven coverage (Cambodia 7 years; Thailand from 2004; Viet Nam mostly outside the rainfed area). Province statistics cover whole provinces, the model only their in-basin rainfed cells.

## 10. Departures from the plan (methods text)

From docs/decisions.md; one line each.
- **Mask:** rainfed rice > 1 % of the cell (plan: > 100 ha), so the threshold means the same on both grids.
- **Grids:** two grids following the climate data (AgERA5 0.1°, NEX 0.25°), not 0.1° for all.
- **GCMs:** ACCESS-CM2 instead of UKESM1-0-LL.
- **Dry-season calendar:** MARC group 3 everywhere. Overlapping seasons were removed in preprocessing.
- **Calendar test and adaptive planting (plan §3):** not done; MARC kept.
- **Per-cell statistic:** mean, not median.
- **Absolute futures:** NEX 4-GCM median, not AgERA5 + Δ.
- **Validation:** planted-area yields, 14 % moisture, detrended r. No bias correction or calibration.
- **Promising classes:** thresholds per scenario.
- **Production column:** simulate's `production_tonnes` was not used. Production and volumes are computed from the rainfed rice area.

## 11. Open items before or while drafting

- **Thailand far-future heat signal:** under SSP5-8.5, all 4 GCMs reduce Thailand's relative increase (−2 to −21 points), most strongly ACCESS-CM2. Mention the spread.

Settled on 2026-11-23:
- gross irrigation is not estimated;
- the bar chart keeps tonnes, framed as potentials next to the relative-increase table;
- Viet Nam is reported, with a note on its small rainfed area (R2).

## 12. Reproduce

```bash
conda activate mekonggac
python -m analysis.mekong_irrigation_potential.prepare_inputs     # static inputs, calendars, climate
python -m analysis.mekong_irrigation_potential.run_matrix         # 63 runs (resumable)
python -m analysis.mekong_irrigation_potential.postprocess        # seasons … promising (add --force to redo)
python -m analysis.mekong_irrigation_potential.validate           # crosswalk, reference, compare, factors
python -m analysis.mekong_irrigation_potential.figures            # figures and paper tables
python -m analysis.mekong_irrigation_potential.paper_numbers      # docs/paper_numbers.md
```

The data root is set in `configs/study.yaml` (`data_root`). Raw and processed data and run outputs are not in git.
