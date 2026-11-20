# FAOSTAT – national rice (paddy) totals: source

- **Name**: FAOSTAT, Production: Crops and livestock products (domain QCL)
- **Publisher**: Food and Agriculture Organization of the United Nations (FAO), Statistics Division
- **URL used (bulk download)**:
  https://bulks-faostat.fao.org/production/Production_Crops_Livestock_E_All_Data_(Normalized).zip
  (the Asia file `..._E_Asia_(Normalized).zip` and the old fenixservices bulk URL returned HTTP 403)
- Dataset metadata: https://bulks-faostat.fao.org/production/datasets_E.json → QCL
  DateUpdate 2025-12-31 (zip last-modified 2025-12-31, CSV dated 2025-12-23); data to 2024.
- **Download date**: 2026-11-20
- **Licence**: CC BY 4.0 (FAO statistical database terms of use,
  https://www.fao.org/contact-us/terms/db-terms-of-use/en/: FAO corporate statistical databases
  are licensed CC BY 4.0 unless stated otherwise). Suggested citation: "FAO. 2025. FAOSTAT:
  Production: Crops and livestock products. https://www.fao.org/faostat/en/#data/QCL.
  Accessed 2026-11-20. Licence: CC BY 4.0."
- **Raw files** (`/Users/ritterj1/data/mekong/observed/raw/faostat/`):
  `Production_Crops_Livestock_E_All_Data_(Normalized).zip` (unmodified), `datasets_E.json`,
  `headers_all_data.txt` (HTTP headers).
- **Script**: `/Users/ritterj1/data/mekong/observed/scripts/parse_faostat.py`
- **Output**: `faostat_rice_national.csv` – columns country, iso3, year, area_harvested_ha,
  production_t, yield_t_ha, flags.

## Content
Item 27 "Rice" (CPC 0113, paddy), elements 5312 Area harvested (ha), 5510 Production (t),
5412 Yield (kg/ha → converted to t/ha by ÷1000). Countries (FAO area code): Thailand (216),
Cambodia (115), Lao PDR (120), Viet Nam (237), Myanmar (28), **China, mainland (41)** – used
for "China" because FAO area 351 "China" also includes Taiwan Province, Hong Kong SAR and
Macao SAR. Years 1990–2024 (35 per country).

`flags` = FAO flag per element (`area:…;prod:…;yield:…`): A official, E estimated, I imputed,
X from external organization, M missing.

## Caveats
- FAOSTAT year = calendar year of harvest (all seasons summed); not split by season.
- Recent years for Cambodia and Myanmar carry I/E/X flags (e.g. 2024).
- Lao PDR FAOSTAT area matches LSB totals (e.g. 1996: 553,741 ha; 2021: 939,662 ha vs LSB 939,663 ha).

## Spot checks
Parsed values equal the raw CSV for Thailand 1990 and 2024 (area 8,791,885 / 11,248,558 ha;
production 17,193,216 / 33,551,336.65 t; yield 1,955.6 / 2,982.7 kg/ha), Cambodia 1990/2024,
Lao PDR 1990/2024 (650,300 / 912,998 ha; 1,491,495 / 3,750,740 t), Viet Nam 1990/2024 area.
