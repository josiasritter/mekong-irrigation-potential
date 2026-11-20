# Crop calendar

How the planting dates for the three setups are built: `RF_WS` and `IR_WS` use the wet season, `IR_DS` the dry season.
- Code: `analysis/mekong_irrigation_potential/prepare_inputs.py`, steps `static` and `calendar`, and `geoaquacrop_preprocess.ricecalendar_marc`.
- Settings: `configs/study.yaml`, `calendar`.
- Output, one per model grid: `<grid folder>/static/processed/cropcalendar_group3/cropcalendar.nc`.

## Data: MARC and SPAM have different jobs

**SPAM 2020 (V2r2) says where and how much.** It gives the rainfed rice physical area per cell. That area defines:
- the simulation mask: cells where rainfed rice covers more than 1 % of the cell;
- the aggregation weights.

**MARC v1.0 says when.** The Monsoon Asia Rice Calendar (Zhao et al. 2024, *ESSD* 16, 3893; NIES, doi:10.17595/20230728.001):
- maps transplanting and harvest dates from Sentinel-1/2 imagery of 2019–2020;
- samples 20 rice fields per 0.5° cell (Sect. 2.2);
- does **not** separate rainfed from irrigated rice;
- gives no areas.

The two datasets are not combined: a cell's dates come from MARC, its area from SPAM. On the simulation mask, 98 % of SPAM's rainfed rice area lies in 0.5° cells where MARC detects rice.

MARC's **group-based** calendar (`1_Transplanting_Harvest_Group.nc`) assigns each detected crop to a season by when it grows (Sect. 2.3.2):

| MARC group | Window (DOY) | Season |
| --- | --- | --- |
| 1 | 182–304 (Jul–Oct) | main / wet season |
| 2 | 60–181 (Mar–Jun) | hot dry season or early wet season |
| 3 | 305–59 (Nov–Feb) | cool dry season |

For each group, MARC then estimates one transplanting and one harvest date per cell. These are circular (von Mises) means over the cell, its 8 neighbours and both years. A group is empty where MARC detects no crop in that season.

**Overlap in the original data.** Each group is estimated separately and can come from different sampled fields, so two groups of one cell can overlap in time. Where both groups 1 and 3 are observed, they overlap in 8.1 % of all MARC cells (9 of 170 in the Mekong region), by about 17 days. The paper notes such overlaps as a source of uncertainty (Sect. 3.4). For a scenario with two crops on one field, they have to be removed.

## Calendar used

| Setup | Layer read by geoaquacrop_simulate | Source |
| --- | --- | --- |
| `RF_WS`, `IR_WS` | `PaddyRice1` | MARC group 1 |
| `IR_DS` | `PaddyRice2` | MARC group 3 |

**Processing:** `geoaquacrop_preprocess.ricecalendar_marc(calendar_type='group', groups=(1, 3), min_fallow_days=7)`, on MARC's 0.5° grid:

1. **Fill empty cells as a whole.** A cell with neither group copies both from the nearest cell that has at least one, so its two seasons come from one place.
2. **Fill missing seasons.** A season still missing is copied from the nearest cell that observes it. On today's rainfed land this is mostly the dry season.
3. **Sequence the seasons.**
   - Observed seasons are placed first, then filled ones; group 1 before group 3.
   - A season that overlaps one already placed, or leaves less than 7 days between harvest and the next transplanting, is moved by the fewest days that make it fit, earlier or later. Its length is kept.
   - A season that fits nowhere would be left empty; this does not occur here.
   - Dates are whole days, so the guarantee survives rounding.
4. **Resample and clip.** Nearest neighbour to the model grid, clipped to the basin. Season length = harvest − transplanting, modulo 365.

Only groups 1 and 3 are produced and sequenced. Group 2, which is not simulated, therefore cannot displace either of them.

**Storage:** the study writes group 3 under the `PaddyRice2` names, which geoaquacrop_simulate reads. All `PaddyRice*` crops run the same AquaCrop parameters (`PaddyRice`); the number only selects the calendar layer. Each cell's origin is stored in `PaddyRice1_calendar_source` and `PaddyRice2_calendar_source`: 1 observed, 2 observed and shifted, 3 filled, 4 filled and shifted.

## Result on the simulation mask

0.1° grid, 3,150 cells, 5.06 Mha; area-weighted. The 0.25° grid (580 cells) gives the same shares within 0.3 percentage points.

| | Wet season (group 1) | Dry season (group 3) |
| --- | --- | --- |
| Observed, unchanged | 90.9 % | 22.2 % |
| Observed, shifted | 0.0 % | 4.5 % |
| Filled, unchanged | 5.6 % | 52.0 % |
| Filled, shifted | 3.6 % | 21.2 % |
| Shift where shifted: median (10th–90th pct; largest) | 20 days earlier (11–32; 58) | 41 days later (16–52; 61) |
| Transplanting DOY, 5th / 50th / 95th pct | 169 / 199 / 215 | 291 / 346 / 15 |
| Season length, median | 101 days | 97 days |

Checks:
- No cell has overlapping seasons.
- Every cell has at least 7 days between harvest and the next transplanting.
- Every mask cell has both seasons.

**Why filling is needed.** The mask comes from SPAM, so every mask cell needs dates, and geoaquacrop_simulate skips cells without a calendar ("Invalid phenology data"). For the dry season, 73 % of the area has no observed group-3 crop today. Their dates are those of the nearest area that grows one, moved where necessary so that they follow the cell's wet season.

## Known issues

1. **Cold in the north (18–23°N).** Group-3 transplanting falls in December, with minimum temperatures of 11–16 °C in the following month. Cold stress of the dry-season crop is accepted (decision 2026-11-18).
   - **Check done (2026-11-19, `python -m analysis.mekong_irrigation_potential.check_dry_season`):** no cell has a mean dry-season yield below 2 t/ha in any run.
     - Historical: lowest cell mean 3.5 t/ha with AgERA5, 3.8–4.2 t/ha with NEX; below 2 t/ha in ≤ 0.3 % of seasons. Area-weighted mean at 18–22°N: 6.6 t/ha (AgERA5), 6.0–6.2 t/ha (NEX), against 6.8 / 6.5 t/ha south of 14°N.
     - **Caveat: AquaCrop's PaddyRice parameters respond little to the cool season.** Development runs in calendar days (`CalendarType=1`), so cold does not lengthen the season. Cold stress at pollination starts only below a minimum temperature of 8 °C (`Tmin_up`; full failure at 3 °C). Minimum temperatures of 11–16 °C therefore act only through the transpiration cold stress (`GDD_up=10` growing degree-days per day). The absence of low yields is a property of the crop parameters as much as of the climate.
   - **Heat in the far future.** Below 2 t/ha in up to 11.8 % of dry seasons (ACCESS-CM2 ssp585, 2070–2100; other runs ≤ 3.9 %). These are near-total failures (mean 0.5 t/ha) at 14–18°N, mostly harvested in April. From 60 to 30 days before harvest (around flowering), the maximum temperature averages 41 °C and exceeds 35 °C on 94 % of days (35 °C is where AquaCrop's heat stress at pollination begins; full failure at 40 °C). Cause: heat stress at flowering, not water; the crop is irrigated to 100 %.
2. **MARC resolution:** the 0.5° grid shows as blocks of identical dates on the model grids.
3. **Fixed dates:** the same dates are used for every year and climate scenario. Adaptive planting is tested only if the validation calls for it.

## Reproduce

```bash
python -m analysis.mekong_irrigation_potential.prepare_inputs static     # soil, SPAM, MARC groups 1 and 3, both grids
python -m analysis.mekong_irrigation_potential.prepare_inputs mask
python -m analysis.mekong_irrigation_potential.prepare_inputs calendar   # calendar.dry_season: group3
```

---

## Appendix: explored alternative, local dry-season calendar (not used)

Kept in case the group-3 calendar proves unsuitable. It was built with the earlier gap filling (seasons filled independently, no sequencing) and the 100 ha mask; numbers below refer to that state. Select it with `calendar.dry_season: local` in `configs/study.yaml`; the output goes to `cropcalendar_local/`.

![Local dry-season calendar](../figures/calendar_dry_season.png)

**Motivation:** no single MARC group is the dry season everywhere.
- In Cambodia and the south, the observed dry-season crop is transplanted in Oct–Dec (group 3).
- In NE Thailand and southern Laos it is mostly transplanted in Feb–Mar (group 2, Thai "off-season" rice). There, group-3 (December) transplanting meets minimum temperatures of 11–16 °C in the first month.

**Construction**, per cell on MARC's 0.5° grid, before resampling:
1. **Group 3 observed:** use its transplanting and harvest dates. This includes cells that also have group 2, where group 2 is mostly the early wet-season crop.
2. **Otherwise, group 2 observed and transplanted by DOY 120 (30 April):** use group 2. The cutoff keeps crops that grow mainly after the monsoon onset out of the dry season. It excludes 5 of 459 cells with group 2 but no group 3.
3. **Otherwise,** copy the transplanting/harvest pair of the nearest 0.5° cell (grid distance) with a crop under rule 1 or 2. Cells up to 3° outside the basin can be sources.

The result is resampled to 0.1° by nearest neighbour and clipped to the basin. The wet season is MARC group 1 as above. The file records the origin of each cell's dry-season dates (`dry_season_source`) and the fill distance.

**Result on the simulation mask:**
- Observed: 41 % of the area (group 3: 27 %, group 2: 14 %).
- Filled: 59 %, from a median 56 km away (95th pct 79 km).
- Mean minimum temperature in the first month after dry-season transplanting (AgERA5, 1995): 21.0 °C basin-wide, 20.6 °C at 14–18°N, 14.0 °C at 18–22°N.
- Seasons overlap on **21.8 %** of the area (an earlier version of this note wrongly said both crops fit in one year almost everywhere).

| Region | Rainfed rice (Mha) | Group 3 observed | Group 2 observed | Filled from group 3 | Filled from group 2 | Dry transplanting DOY p10 / p50 / p90 |
| --- | --- | --- | --- | --- | --- | --- |
| Basin | 5.07 | 27 % | 14 % | 30 % | 30 % | 280 / 362 / 99 |
| < 14°N | 1.69 | 53 % | 6 % | 31 % | 10 % | 266 / 292 / 78 |
| 14–18°N | 3.12 | 12 % | 17 % | 30 % | 41 % | 354 / 57 / 101 |
| 18–22°N | 0.26 | 32 % | 27 % | 27 % | 14 % | 330 / 358 / 61 |

**Why it was set aside (2026-11-18):** it rests on several assumptions that are hard to explain for a demonstration case: the group order, the DOY-120 cutoff, and nearest-cell filling across groups.
