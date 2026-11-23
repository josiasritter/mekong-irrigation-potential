# Observed rice statistics (validation, plan §6)

All values are copied from official statistics: nothing is estimated or interpolated. Every row names its source file and table (`source_id`, `source_file`, `table_ref`).
- Raw downloads, unmodified: `<data_root>/observed/raw/<country>/` (about 940 MB, not in git).
- Download and parsing scripts: `analysis/observed_data/` (copies of `<data_root>/observed/scripts/`). Paths are taken from the repo root and `data_root` (configs/study.yaml), or passed as arguments.
- Details per source: URLs, download dates, units, year mapping, checks and caveats are in `sources_<country>.md`.

| Country | File | Seasons | Crop years | Provinces | Publisher | Licence |
| --- | --- | --- | --- | --- | --- | --- |
| Thailand | `thailand_rice_province.csv` | wet (major rice), dry (second rice) | wet 2004–2023, dry 2003–2023 | all, about 77 | Office of Agricultural Economics (OAE); fetched from Wayback Machine copies of oae.go.th | not stated |
| Thailand | `thailand_rice_province_irrigation_zone.csv` | wet, dry; inside / outside irrigation zones | wet 2009–2015, 2017; dry 2008–2016 | all | OAE | not stated |
| Cambodia | `cambodia_rice_province.csv` | wet, dry | wet 2012–2015, 2021, 2024, 2025; dry 2012–2015, 2020, 2023, 2024 | all 25 | Ministry of Agriculture, Forestry and Fisheries (MAFF), annual report annexes | not stated |
| Laos | `laos_rice_province.csv` | wet (lowland rainfed), dry (irrigated), upland | wet 1995–2025 except 2020; dry 1994–2024 except 2019 | all 18 | Lao Statistics Bureau (LaoSIS, yearbooks); data from MAF | not stated |
| Viet Nam | `vietnam_rice_province.csv` | wet (mùa), dry (đông xuân), summer_autumn | 1994/95–2025 | 7 basin provinces | National Statistics Office (formerly GSO), PX-Web | not stated |
| all | `faostat_rice_national.csv` | all seasons together | 1990–2024 | national | FAO, FAOSTAT | CC BY 4.0 |

Audit files, for checking the selection: `thailand_rice_province_allsources.csv` and `laos_rice_province_all_vintages.csv` hold every parsed source and edition. `laos_rice_province_total_lsb.csv` holds the province totals for 2020.

**Table columns:** `country, province_source, year, season, season_source, planted_area_ha, harvested_area_ha, production_t, yield_t_ha, yield_basis, source_id, source_file, table_ref`, plus country-specific extras.
- `year` is the crop year: the year the wet season is planted. The dry season that follows it gets the same year. Each `sources_*.md` explains how the published season labels were mapped.

**Derived files**, written by `python -m analysis.mekong_irrigation_potential.validate`:
- `province_crosswalk.csv`: source province name → GADM 4.1 `GID_1`. Matching ignores accents, case and spaces; manual cases are in `province_overrides.csv`.
- `observed_yields.csv`: one value per province, crop year and season.
  - Yield per planted area where the source gives planted area, else per harvested area (`yield_basis`).
  - Converted to paddy at 14 % moisture: Thai OAE values are reported at 15 %, all other sources state no basis.
- `<data_root>/observed/reference_wet.geojson`, `reference_dry.geojson`: the same yields as dry matter, keyed by harvest year, built with `gac.simulate.build_reference`. This is the reference format of the simulate stage's optional yield correction.

**Licences:** only FAOSTAT has an explicit open licence. The national statistics are public government publications without stated terms. They are redistributed here only as derived tables, with full citation.
