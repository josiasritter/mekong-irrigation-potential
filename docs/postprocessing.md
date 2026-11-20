# Post-processing (plan §5)

How the 63 runs become indicators, ensemble statistics, regional tables and "most promising areas".
- Code: `analysis/mekong_irrigation_potential/postprocess.py` (steps), `results.py` (loading a run).
- Settings: `configs/study.yaml`, `postprocess`.

```bash
python -m analysis.mekong_irrigation_potential.postprocess            # all five steps; finished outputs are skipped
python -m analysis.mekong_irrigation_potential.postprocess regions --force
```

## 1. Seasons per crop year

**Crop year:** a wet season and the dry season that follows it, named after the wet season's year.
- A season transplanted before 1 May (DOY 121) belongs to the previous crop year.
- On the study calendar, wet-season transplanting falls on DOY 151–234, and dry-season transplanting on DOY 244–362 or 15, so the rule is unambiguous.

**Reporting period:** crop years from the second simulated year to the last.

| Climate series | Simulated years | Wet season (RF_WS, IR_WS) | Dry season (IR_DS) |
| --- | --- | --- | --- |
| AgERA5 | 1995–2025 | 1996–2025 (30) | 1996–2024 (29) |
| NEX historical | 1984–2014 | 1985–2014 (30) | 1985–2013 (29) |
| NEX near | 2030–2060 | 2031–2060 (30) | 2031–2059 (29) |
| NEX far | 2070–2100 | 2071–2100 (30) | 2071–2099 (29) |

- The first simulated year is the spin-up.
- The dry season of the last crop year would be harvested after the simulation ends, so the dry season has one value fewer.
- This replaces "drop each cell's first season". That rule left 30 dry seasons in the 169 cells transplanted in January and 29 elsewhere.

**Output:** one NetCDF per run, `<grid>/postprocess/seasons/<run_id>.nc`, with dimensions crop year × y × x. Variables:
- yield and yield potential;
- net irrigation, ET, transpiration, precipitation, deep percolation and runoff;
- planting DOY, harvest DOY, planned and actual season length;
- `failed`: dry yield < 0.1 t/ha;
- `truncated`: harvested before the planned season length, i.e. the crop died.

All runs have the full number of crop years in every cell. Failed and truncated seasons are rare. AgERA5 RF_WS: 0.04 % failed, 0.17 % truncated. Future IR_DS: up to 1 % failed, all from heat (docs/crop_calendar.md, known issue 1).

## 2. Indicators per climate series

Per cell, the **mean** over the crop years of the reporting period (`postprocess.period_statistic`), then the indicators of plan §5 computed from these means. The plan specified medians; the mean was adopted on 2026-11-20:
- `G_ws` is then the average yearly gain. It includes the drought years in which irrigation pays off; the median-year gain hides them.
- Production and volumes become expected annual values.
- `G_ws = Y_IR_WS − Y_RF_WS` still holds.

Dry-season values change by < 1 %. Basin `G_ws`: 0.31 t/ha (mean) against 0.22 t/ha (median).

| Indicator | Definition | Unit |
| --- | --- | --- |
| `Y_RF_WS`, `Y_IR_WS` | wet-season yield, rainfed / irrigated | t/ha |
| `G_ws` | `Y_IR_WS − Y_RF_WS`: water-stress effect | t/ha |
| `Y_ds` | yield of the added dry-season crop (`IR_DS`): cropping-intensity effect | t/ha |
| `G_tot` | `G_ws + Y_ds` | t/ha per year |
| `I_ws`, `I_ds`, `I_tot` | net irrigation (AquaCrop net irrigation requirement at 100 % TAW) | mm |
| `WP_exp` | `G_tot / (I_tot / 100)`, added production per m³ of added irrigation | kg/m³ |
| `P_*` | indicator × rainfed rice area (SPAM 2020) | t |
| `V_*` | `I_* × 10 × area` | m³ |

Diagnostics per setup: mean ET (`ET_*`), precipitation (`PR_*`), deep percolation (`DP_*`), runoff (`RO_*`), and the shares of failed and truncated seasons.

Output: `<grid>/postprocess/indicators/<series>.nc`, on the run's own grid.

**Negative `G_ws`:** in 16 % of wet seasons the irrigated crop yields slightly less than the rainfed one, by at most 0.2 t/ha. As cell means, `G_ws` is negative in 59 cells (0.7 % of the area), by at most 0.005 t/ha. The likely cause is that AquaCrop raises the harvest index under mild water stress during yield formation. Values are kept as simulated.

## 3. Ensemble (0.1° grid)

**Common grid.** All NEX indicators are moved to the AgERA5 grid, so maps, aggregation and weights are the same for every series.
- Each 0.1° mask cell takes the values of the nearest 0.25° mask cell; production and volumes use the 0.1° area.
- This samples the coarser result; it adds no detail.
- 96.4 % of the 0.1° cells lie inside their 0.25° cell. The rest take a neighbouring cell, because their own 0.25° cell has less than 1 % rainfed rice and was not simulated: median 10.8 km away, more than 30 km for 0.16 % of the area.

**Statistics** (files in `<data_root>/postprocess/ensemble/`):

| File | Content |
| --- | --- |
| `nex_historical.nc`, `nex_historical_median.nc` | NEX historical per GCM; 4-GCM median (the baseline of the futures, never averaged with AgERA5) |
| `nex_future.nc` | per SSP × period × GCM |
| `delta.nc` | Δ = future(GCM, SSP, period) − historical(GCM), per indicator |
| `delta_median.nc` | 4-GCM median Δ per SSP and period |
| `delta_agreement.nc` | number of GCMs whose Δ has the sign of the median Δ |
| `delta_range.nc` | min and max Δ over the 8 members (4 GCMs × 2 SSPs) per period |
| `future_absolute.nc` | absolute future values: 4-GCM median of the NEX future runs |

- **Median of 4 members:** the mean of the two middle members (`np.nanmedian`).
- **Absolute values (NEX historical and futures):** the 4-GCM median of each base indicator (yields, irrigation, diagnostics). `G_ws`, `G_tot`, `I_tot`, `WP_exp`, production and volumes are derived from these medians, so `G_ws = Y_IR_WS − Y_RF_WS` holds on the maps.
- **Why not AgERA5 + median Δ (plan §5).** The plan's delta method was replaced on 2026-11-20. The NEX baseline (1985–2014) is 11 years earlier than AgERA5 (1996–2025), so adding Δ to AgERA5 counted about 11 years of CO₂ rise and warming twice. Example, basin `P_G_tot`, SSP2-4.5 2071–2100: 44.5 Mt with AgERA5 + Δ, 42.1 Mt from the NEX runs.
- **What this means for comparisons:**
  - Future values are compared with NEX historical.
  - AgERA5 is the historical reference at 0.1°.
  - Future maps carry the 0.25° detail of the NEX runs.

## 4. Regions

**Assigning cells.** Each 0.1° mask cell is assigned to the GADM 4.1 level-1 province that contains its centre.
- One centre falls just outside all polygons; it goes to the nearest province (0.3 km away).
- Assignment table: `<data_root>/postprocess/cell_regions.csv`.
- 82 provinces in 6 countries have rainfed rice in the mask.

**Aggregation.** Per-hectare indicators are area-weighted means; `P_*`, `V_*` and the area are sums. `WP_exp` = ΣP_G_tot / ΣV_tot.

**Ensemble statistics on the aggregates.** Each member is aggregated first; median, agreement, range and the absolute future (`future_absolute` = median of the members' regional future values) are then computed from the regional values. The median of regional sums is not the sum of cell medians, so regional statistics are not aggregated cell statistics.

| Output | Content |
| --- | --- |
| `tables/regional_indicators.csv` | long format: level (basin / country / province), region, variable, unit, statistic, SSP, period, value. Statistics: `agera5`, `nex_historical_median`, `delta_median`, `delta_agreement`, `delta_min8`, `delta_max8`, `future_absolute` |
| `<data_root>/postprocess/regional_indicators_members.csv` | the same plus every GCM (`nex_historical`, `nex_future`, `delta`); 14 MB, not in git |
| `tables/summary_basin_country.csv` | basin and countries, main indicators in reporting units (Mha, Mt, km³) |

## 5. Most promising areas

**Ranking.** Cells are ranked by `G_tot` and by `WP_exp`, rank 1 = largest.

**Thresholds.** "High" = the top quartile of the rainfed rice area in the same scenario (area-weighted 75th percentile; stored as `threshold_G_tot`, `threshold_WP_exp`).

| Scenario | G_tot ≥ (t/ha) | WP_exp ≥ (kg/m³) |
| --- | --- | --- |
| AgERA5 historical | 7.59 | 1.81 |
| NEX historical | 7.09 | 1.74 |
| SSP2-4.5, 2031–2060 | 8.41 | 2.07 |
| SSP2-4.5, 2071–2100 | 8.72 | 2.15 |
| SSP5-8.5, 2031–2060 | 8.57 | 2.21 |
| SSP5-8.5, 2071–2100 | 8.61 | 2.30 |

- Until 2026-11-20 the AgERA5 thresholds were held fixed for the futures. That turned 49–67 % of the future area into class 1, through the CO₂-driven rise of the gain.
- Per-scenario thresholds show where irrigation ranks best within each climate.
- The quarter is a relative choice (`postprocess.promising_quantile`), not an agronomic threshold.

| Class | Rule |
| --- | --- |
| 1 high gain, high gain per water | both in the top quartile |
| 2 high gain | `G_tot` only |
| 3 high gain per water | `WP_exp` only (yield gain per irrigation water) |
| 4 other | neither |

Also stored: area-weighted quartile codes (1–4) of both indicators.

| Output | Content |
| --- | --- |
| `<data_root>/postprocess/promising.nc` | stack over AgERA5 historical, NEX historical and the four futures: values, ranks, quartiles, class, thresholds |
| `promising_class.tif` | the class, one band per scenario; 0 = no data |
| `tables/promising_classes.csv` | class areas, basin and countries |
| `tables/top_provinces.csv` | top 10 provinces by `P_G_tot` and by `WP_exp` (AgERA5 historical; provinces with ≥ 10,000 ha rainfed rice: 47 of 82) |

## First results (AgERA5 1996–2025, basin, area-weighted)

| | Value |
| --- | --- |
| Rainfed rice area | 5.06 Mha |
| `Y_RF_WS` / `Y_IR_WS` | 6.51 / 6.82 t/ha |
| `G_ws` | 0.31 t/ha (1.6 Mt) |
| `Y_ds` | 6.75 t/ha (34.2 Mt) |
| `G_tot` | 7.06 t/ha (35.8 Mt) |
| `I_ws` / `I_ds` / `I_tot` | 67 / 371 / 438 mm (22.2 km³) |
| `WP_exp` | 1.61 kg/m³ |

Means over the crop years per cell (medians until 2026-11-20).

**What dominates the potential.** Almost all of it is the added dry-season crop.
- In a typical year, simulated rainfed wet-season yields are close to the irrigated ones: rainfall 750 mm against ET 360 mm (medians).
- The wet-season gain comes mostly from drought years: the median-year gain is 0.22 t/ha, the mean 0.31 t/ha, and it reaches 1.2 t/ha in 2004 and 1.1 t/ha in 2019.
- AquaCrop simulates water-limited yields with no nutrient, pest or management limits. Observed rainfed yields in the basin are much lower, so `Y_RF_WS` is far above them. The validation (plan §6) quantifies this.

**Future (4-GCM median Δ, 2071–2100):**
- `G_tot` rises by 1.7 t/ha (ssp245) and 1.5 t/ha (ssp585), with all 4 GCMs agreeing.
- `I_tot` changes by +27 mm (ssp245) and −1 mm (ssp585), with 4 and 2 GCMs agreeing respectively.
- The yield increase is driven mainly by CO₂ fertilisation (qualitative explanation in the paper; decision 2026-11-20).
