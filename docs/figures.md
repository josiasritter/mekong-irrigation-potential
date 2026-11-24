# Figures and tables for the paper (plan §7)

Code: `analysis/mekong_irrigation_potential/figures.py`. Settings: `configs/study.yaml`, `figures`.

```bash
python -m analysis.mekong_irrigation_potential.figures            # all items
python -m analysis.mekong_irrigation_potential.figures matrix     # one item: maps | change | bars | promising | matrix
```

All results are uncalibrated water-limited potentials (dry matter, t/ha). See docs/validation.md for the model / observed factors.

## Outputs

| Item | File | Content |
| --- | --- | --- |
| plan 1 | `figures/map_historical.{png,pdf}` | AgERA5 1996–2025: Y(RF_WS), G_ws, Y_ds, G_tot, I_tot, WP_exp (means over the crop years) |
| plan 2 | `figures/map_change.{png,pdf}` | 4-GCM median change; rows G_tot and I_tot, columns 2031–2060 and 2071–2100 × SSP2-4.5 / SSP5-8.5 (7 × 7.1 in) |
| plan 3 | `figures/bars_production_gain.{png,pdf}`, `tables/bars_production_gain.csv` | Production gain (Mt per year), basin and four countries, split into the dry-season crop (Y_ds) and the wet-season gain (G_ws) |
| plan 4 | `figures/map_promising.{png,pdf}` | Gain / water-cost classes, historical and the four futures |
| plan 4 | `tables/table_top10_provinces.csv` | Top 10 provinces by production gain (AgERA5), with the far-future change of the gain |
| added | `figures/matrix_yield.{png,pdf}` | 4 × 6 maps: wet rainfed, wet irrigated, dry irrigated and combined irrigated yield, for AgERA5, NEX historical and the four futures (A4) |
| added | `figures/matrix_irrigation.{png,pdf}` | 4 × 6 maps: net irrigation and yield gain per irrigation water, wet and dry season, same rows (A4) |
| added | `tables/relative_increase_country.csv` | Relative production increase through irrigation per country and scenario (% of rainfed wet-season production within each run; GCM range; statistics bracket of the dry-crop term) |
| validation | `tables/validation_factors.csv` | Model / observed yield factor per country and season (docs/validation.md) |

## What each figure compares

**Change maps:** Δ = NEX future − NEX historical (1985–2014) of the same GCM, then the median of the 4 GCMs. AgERA5 is not involved. This keeps the climate input consistent: AgERA5 − NEX differences (NEX historical yields are about 0.2–0.3 t/ha lower) would otherwise mix into the climate signal. The figures state this in a note below the colorbar.

**Absolute futures** (bars, promising classes, future rows of the matrices) = the 4-GCM median of the NEX future runs (decision 2026-11-20; previously AgERA5 + Δ, which counted 11 years of CO₂ and warming twice).
- Their baseline is NEX historical (1985–2014), shown as its own bar, matrix row and promising panel.
- AgERA5 (1996–2025) is the historical reference.
- The step from the NEX historical bar to a future bar is the climate change.

**Promising classes:**
- **High gain:** G_tot in the top quarter of the rainfed rice area.
- **High gain per irrigation water:** WP_exp = G_tot / I_tot in the top quarter.
- Both thresholds are area-weighted 75th percentiles of the same panel, so each panel ranks its own scenario. The thresholds are printed in each panel.
- The quarter is a relative ranking, not an agronomic threshold.
- Class 1 covers only 4–12 % of the area because gain and water productivity are negatively correlated: large gains come where much water is needed.

**Matrix "gain per water":**
- **Definition:** yield gain per unit of net irrigation, in kg/m³ (= t per 1000 m³; the per-m³ value in t is 1000 times smaller). Wet season: (Y_IR_WS − Y_RF_WS) / I_ws. Dry season: Y_ds / I_ds.
- **Masking:** the wet-season ratio is not shown where I_ws < 10 mm (dark grey).
- **Panel number:** the area-weighted basin mean; for the ratios, basin gain / basin irrigation.

## Style

Consistent with the High Plains case (`Drafts/2025_AquaCropGrid/highplains_figs`):
- **Fonts and titles:** matplotlib default font; bold column and row titles.
- **Panel labels:** the dataset or scenario is written upper right on each map. Lower right, as in the High Plains maps, would cover the Mekong delta.
- **Colorbars:** stepped, horizontal, with the variable name, symbol and unit.
- **Scenario colours:** SSP2-4.5 blue (`#1f77b4`), SSP5-8.5 red (`#d62728`). Historical bars: AgERA5 grey, NEX historical black (as the High Plains line plots).
- **Map layers:** rivers in mid-dark blue (`#1f5aa6`) on top of every map, from `inputs/mekong_rivers_coarse.geojson` (copy of `GIS_data/basins/mekong/mekong_coarse.shp`). Basin outline: `inputs/mekong_jrc_outline.geojson`. Basin area without simulated rainfed rice: light grey.

**Colour scales.** All are ColorBrewer, so colour-blind safe. One scale per variable, used in every figure that shows the variable:

| Variable | Colormap | Levels |
| --- | --- | --- |
| Seasonal yield: Y(RF_WS), Y(IR_WS), Y_ds | YlGn | 3–11 t/ha |
| Combined irrigated yield (wet + dry) | OrRd | 10–20 t/ha per year |
| G_ws | RdPu | uneven, 0–3 t/ha (half of the area has G_ws < 0.15 t/ha) |
| G_tot | BuPu | 3–10 t/ha |
| Net irrigation: I_tot, I_ws, I_ds | YlGnBu (as the High Plains irrigation maps) | 0–700 mm |
| Gain per irrigation water: WP_exp and the seasonal ratios | YlOrBr | uneven, 0–4 kg/m³, finer between 1.5 and 2 |
| ΔG_tot | BrBG, centred on 0 | ±3 t/ha |
| ΔI_tot | RdBu_r (as the High Plains irrigation changes) | ±60 mm |

Promising classes: orange, aqua and blue (reference categorical palette, slots 1–3) plus grey for "other". They pass the colour-blind check on all pairs (worst CVD ΔE 9.2). Aqua is below 3:1 contrast, so the legend carries the names. "Water cost" is not used as a term (ambiguous); the figures say "yield gain per irrigation water".

## Choices

- **Map extent:** the rainfed rice cells plus 0.6°. No rice cells lie north of 22.5°N. Myanmar has 32 cells (13 kha) and China 2 cells (0.4 kha); China's in-basin rice is mostly irrigated in SPAM (65 kha irrigated, 10 kha rainfed, the rest below the 1 % cell threshold).
- **Plain lat/lon axes, no cartopy.** The aspect ratio is corrected by 1/cos(mean latitude). The matrix figures have no tick labels (panels about 2 cm wide).
- **Change maps:** dots where fewer than 3 of 4 GCMs agree with the sign of the median change.
- **Bars:** error bars are the range of the 4 GCMs for the total gain. China and Myanmar are left out (< 0.1 Mt). Each panel has its own y-axis.
- **Matrices:** sized for A4 (yield 5.5 × 9.2 in, irrigation 5.5 × 9.8 in).
