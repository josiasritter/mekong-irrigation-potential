# Validation (plan §6)

Checks of the rainfed wet-season run `RF_WS` (AgERA5, crop years 1996–2025) against observed wet-season rice yields.
- Code: `analysis/mekong_irrigation_potential/validate.py`. Settings: `configs/study.yaml`, `validation`.
- Data: `inputs/observed/` (see its README).

```bash
python -m analysis.mekong_irrigation_potential.validate     # crosswalk, reference, compare
```

No yield bias correction or calibration is applied; this was decided on 2026-11-20 (docs/decisions.md). The reference GeoJSONs remain available.

## For the paper: model / observed factors (`tables/validation_factors.csv`)

The paper reports only how many times the simulated yield exceeds the observed yield, per country (step `factors`).
- **Province factor:** mean model yield ÷ mean observed yield over the province's observed crop years (paddy basis).
- **Provinces included:** those with ≥ 10,000 ha in-basin rainfed rice.
- **Pooled:** rainfed-rice-area-weighted over all province-years.

| Country | Wet (RF_WS): median | range | pooled | Dry (IR_DS): median | range | pooled | Provinces |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Thailand | 3.8 | 2.4–4.4 | 3.7 | 2.7 | 1.9–3.1 | 2.6 | 19 |
| Cambodia | 2.3 | 1.7–3.7 | 2.5 | 2.0 | 1.7–2.7 | 1.9 | 18 |
| Laos | 2.1 | 1.9–2.7 | 2.1 | 1.7 | 1.5–2.1 | 1.6 | 8 |
| Viet Nam | 1.5 | (1 province) | 1.5 | 1.5 | (1 province) | 1.5 | 1 |
| Basin | 2.8 | 1.5–4.4 | 3.1 | 2.1 | 1.5–3.1 | 2.3 | 46 |

- **Dry season:** the observed yields come from rice that is already irrigated, mostly outside the simulated rainfed cells. The dry-season factor therefore compares the irrigated dry-season potential with today's irrigated farm yields.
- **Viet Nam:** only Đắk Lắk has ≥ 10,000 ha of in-basin rainfed rice.

## Method

**Model side.** Per GADM province and crop year: the mean `RF_WS` yield over the simulated cells, weighted by SPAM 2020 rainfed rice area. These are the post-processing weights and cell-to-province assignment. The province value therefore covers only the in-basin part of the province and only its rainfed rice cells.

**Observed side.** Wet-season yield per province:

| Country | Wet season in the statistics |
| --- | --- |
| Thailand | major rice (นาปี) |
| Cambodia | wet season |
| Laos | lowland rainfed |
| Viet Nam | mùa |

**Yield basis.** The observed yield is production ÷ planted area wherever planted (or "cultivated") area is reported: Thailand, Cambodia, Viet Nam, and Laos from 2012. Otherwise production ÷ harvested area (Laos before 2012).
- AquaCrop's yield counts every planted season, failed ones included.
- Harvested-area yields leave out fields lost to drought or flood.
- In Thailand, planted-area yield is 4 % below harvested-area yield on average, and up to 51 % below in bad years.

**Moisture.** The model's dry matter is compared as paddy at 14 % moisture (model ÷ 0.86). Thai OAE yields are reported at 15 % and are converted to 14 %. The other sources state no basis and are taken as 14 %.

**Statistics**

| Statistic | Definition |
| --- | --- |
| bias | mean(model − observed) |
| relative bias | bias / mean(observed) |
| RMSE | root mean square of (model − observed) |
| r | Pearson correlation of the raw series |
| detrended r | correlation after removing a linear trend from each series |

- Observed yields rise with technology and management; the model's only trend comes from CO₂ and climate. The detrended r is therefore the measure of year-to-year agreement.
- **Country series:** "country" means the provinces with simulated cells, each weighted by its in-basin rainfed rice area. A year counts only if the observed provinces hold ≥ 80 % of that area. The "Mekong basin" series has only 5 such years (Thailand and Cambodia together), so the basin is reported as pooled province-years.

**Drought years.** For crop years 2015, 2016, 2019 and 2020, the relative deviation from a linear trend fitted without those years, for model and observations.

## Results

### Yield level

| Country (basin part) | Years | Observed | Model | Bias | Relative bias | Raw r | Detrended r |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Thailand | 20 (2004–2023) | 2.09 | 7.79 | +5.70 | +273 % | 0.70 | **0.60** |
| Laos | 28 (1996–2025) | 3.65 | 7.61 | +3.96 | +109 % | 0.75 | **0.42** |
| Viet Nam | 30 (1996–2025) | 3.89 | 7.71 | +3.83 | +99 % | 0.94 | **0.42** |
| Cambodia | 7 (2012–2025) | 2.94 | 7.41 | +4.47 | +152 % | 0.55 | −0.50 |
| Basin, pooled province-years | 1,382 | | | +5.21 | | | |

Paddy at 14 % moisture, t/ha; tables in `tables/validation_country.csv` and `validation_province.csv`.

**The model simulates 2–3.7 times the observed yields.** This is the expected gap between AquaCrop's water-limited yield and farm yields.
- AquaCrop has no limits from nutrients, weeds, pests, varieties or management. All of these are large on the poor, sandy soils of NE Thailand and Cambodia.
- The gap is not caused by irrigated rice in the statistics. Outside the Thai irrigation zones (wet season 2009–2015 and 2017; 92 % of the planted area in the priority provinces), observed yields are 2.10 t/ha against 2.12 t/ha in total, and the bias is the same (`tables/validation_thailand_zone.csv`).
- For the study this means:
  - `Y_RF_WS` and `Y_IR_WS` are water-limited potentials, not expected farm yields.
  - `G_ws` is a difference of two potentials. It measures water stress only.
  - `Y_ds` is the dry-season yield potential.
  - Absolute production numbers need this framing in the paper, or a correction. A correction would be the optional step (plan §6), applied only if you ask.

### Year-to-year variation

- **Thailand:** the model captures the year-to-year variation well (detrended r = 0.60 for the country series). Per province, the median detrended r is 0.27, and it is positive in 25 of 27 provinces.
- **Laos and Viet Nam:** moderate (0.42).
- **Cambodia:** 7 crop years in 3 blocks are too few to judge (province median −0.20).
- Large provinces (`figures/validation_anomalies.png`) show matching dips in, for example, Surin, Buri Ram and Nakhon Ratchasima.
- The model also has dips that are not observed, e.g. 2004 in Thailand (−19 % against −2 %).

### Drought years (`tables/validation_drought.csv`)

| Crop year | Observed, province area-weighted | Model | Same sign (area share) |
| --- | --- | --- | --- |
| 2015 | +0.9 % | +0.5 % | 67 % |
| 2016 | +6.3 % | +2.9 % | 79 % |
| 2019 | −11.4 % | −13.0 % | 90 % |
| 2020 | +0.6 % | +0.9 % | 55 % |

- **2019:** the model reproduces the dip. Country series: Thailand −13 % modelled against −12 % observed; Laos −15 % against −9 %.
  - The province pattern of the dip is not reproduced: the correlation across provinces is 0.03.
- **2015–16:** no dip in observed wet-season yields, and none in the model. The 2015–16 El Niño drought shows in the Thai statistics as reduced planting, not as lower yield per planted area. Nationally, second-rice planted area fell from 2.4 Mha (crop year 2013) to 0.8 Mha (2015), and wet-season planted area fell from 9.7 to 9.3 Mha (2014 to 2015).

**Answer to check 2:** `RF_WS` reproduces the 2019 drought, its sign and size. It also correctly shows no yield dip in 2015–16.

## Outputs

| File | Content |
| --- | --- |
| `tables/validation_country.csv`, `validation_country_series.csv` | country statistics and the yearly series |
| `tables/validation_province.csv` | statistics per province |
| `tables/validation_drought.csv` | drought-year anomalies, provinces and countries |
| `tables/validation_thailand_zone.csv` | Thailand inside / outside irrigation zones |
| `figures/validation_timeseries.{png,pdf}` | yields, country series and the 9 largest provinces |
| `figures/validation_anomalies.{png,pdf}` | the same as deviation from each series' trend |
| `<data_root>/observed/reference_{wet,dry}.geojson` | references for `gac.simulate` yield correction (dry matter, harvest year) |

## Caveats

- **Coverage:** Cambodia's statistics cover only 7 wet-season crop years, and Thailand's only 2004–2023. Thai province tables before 2004 were not retrievable.
- **Spatial mismatch:** observed yields cover the whole province, the model only its in-basin rainfed cells.
- **Upland rice:** Laos reports upland rice separately and it is not compared. SPAM's rainfed rice includes upland rice, which the model simulates with the paddy parameters.
- **Season labels:** the mapping of published season labels to crop years is documented per source. For Cambodia from 2021 and for Laos, it is partly inferred.
