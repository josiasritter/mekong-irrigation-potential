# Cambodia: sources for observed province-level rice statistics

Download date for all files: 2026-11-20. Raw files (unmodified) are in
`~/data/mekong/observed/raw/cambodia/`. The parser is `~/data/mekong/observed/scripts/cambodia_parse.py`,
and its row-by-row parse log and checks are in `~/data/mekong/observed/scripts/cambodia_parse_checks.txt`.
The tidy output is `inputs/observed/cambodia_rice_province.csv` (322 rows).

## Sources used in the tidy table

All values come from the same kind of table: the annex **"rice production by province"**
(Khmer: ផលិតកម្មដំណាំស្រូវ…, "ឧបសម្ព័ន្ធ" = annex) of the annual summary or conference reports of the
Ministry of Agriculture, Forestry and Fisheries (MAFF). The reports are in Khmer. Each table gives, for
every capital/province (rows numbered 01–24, or 01–25 from 2014), the wet season, the dry season and the
annual total. For each it gives: cultivated area (ផ្ទៃដីអនុវត្ត, ha), harvested area (ផ្ទៃដីប្រមូលផល,
ha), yield (ទិន្នផល, t/ha) and production (បរិមាណផល, tonnes).

| source_id | Document (publisher MAFF) | URL | File in raw/cambodia | Table |
|---|---|---|---|---|
| MAFF_STAT2012 | "Statistics 2012" (annex tables of the 2012 annual report), linked from the MAFF page "ស្ថិតិកសិកម្មឆ្នាំ២០១២" | Google Drive `https://drive.google.com/uc?export=download&id=0B3kkBprEzhDocUZlcFZSSWN1V3c`; link found on the archived page `web.archive.org/web/20140116054506/http://www.maff.gov.kh/ស្ថិតិកសិកម្ម/74-ស្ថិតិ/787-statistics2012.html` | `maff_gdrive/Statistics 2012.pdf` | Annex 3, p.3: wet 2012 and dry 2012-2013 |
| MAFF_AR2013 | Summary report on agriculture, forestry and fisheries 2013 (របាយការណ៍បូកសរុបការងារ… ២០១៣) | https://obsv3.kh-gov-1.mptccloud.gov.kh/maff/ministry/files/7d46dff6b84cd2697a81d63b5a0e2129_1503018655.pdf (listed at https://maff.gov.kh/documentcategory/voeESrLnDr) | `maff_annual/7d46dff6…_1503018655.pdf` | Annex 4, PDF p.125 |
| MAFF_AR2014 | Summary report 2014 | …/files/96998f6f93549c6389810059579f0083_1503018702.pdf | `maff_annual/96998f6f…_1503018702.pdf` | Annex 11, PDF p.58 |
| MAFF_AR2015 | Summary report 2015-2016 and directions 2016-2017 | …/files/b3c88a631c113021ad58be1aa3692e7c_1503018813.pdf (identical to the Google Drive "original" copy, id 0B3kkBprEzhDoN1VwNE1jLUVGeFk) | `maff_annual/b3c88a63…_1503018813.pdf` | Annex 11, PDF p.82 |
| MAFF_AR2021 | Annual conference report 2021 (របាយការណ៍សន្និបាតឆ្នាំ២០២១, posted 22 Mar 2022) | …/files/56f4c26d5679e777c9bd0a616e1998b0_1647938744.pdf | `maff_annual/56f4c26d…_1647938744.pdf` | Annex 5, PDF p.118 |
| MAFF_AR2024 | Summary report 2024 and directions 2025 (MAFF eLibrary, book 682aa24378c01) | https://elibrary.maff.gov.kh/book/682aa24378c01 → https://elibrary.maff.gov.kh/assets/files/books/ee26908bf9629eeb4b37dac350f4754a1747624601blob.pdf | `maff_elibrary/maff_summary_2024-25_elibrary_682aa24378c01.pdf` | Annex 6, PDF p.56 |
| MAFF_AR2025 | Summary report 2025 and directions 2026 (posted 30 Apr 2026) | https://obsv3.kh-gov-1.mptccloud.gov.kh/maff/ministry/files/file_2026-04-30_15-27-06_….pdf (category page above) | `maff_annual/maff_summary_report_2025_issued_2026-04-30.pdf` | Annex 6, PDF p.57 |

- **Licence / terms:** not stated, for both maff.gov.kh and elibrary.maff.gov.kh.
- **Units:** ha, tonnes, t/ha, as printed. The CSV keeps them unchanged.
- **Yield:** `yield_basis = reported`. The printed yield equals production / harvested area, rounded to 3 decimals. The parser checks this for every row. The one deviation is in the source itself: Kep, dry 2013-14, 72 t / 20 ha = 3.600, but the table prints 3.609.
- **Province names:** the Khmer labels in the text layer are mis-encoded, so `province_source` gives the English name of the MAFF/NIS province code (ល.រ 01–25). The spelling follows the NIS Statistical Yearbook 2021 (tables 9.5–9.8, which cite MAFF), e.g. "Mondul Kiri", "Ratanak Kiri", "Preah Sihanouk", "Tbong Khmum". The mapping was checked two ways. First, the mis-encoded Khmer labels are recognisable for every code. Second, the wet + dry totals for 2012–2015 match the NIS yearbook province tables (see checks).

### Season / year mapping (`year` = calendar year in which the wet season is planted)

- **Wet season:** "រដូវវស្សាឆ្នាំ Y" (rainy season Y) → `year = Y`. The tidy table keeps the total wet season. MAFF also splits the wet season into early (ស្រូវស្រាល), medium (កណ្ដាល), late/heavy (ធ្ងន់), upland/chamkar (ចំការ) and floating (ឡើងទឹក) rice in a separate annex, which was not extracted.
- **Dry season up to the 2015 report:** "រដូវប្រាំងឆ្នាំ Y-(Y+1)" (dry season Y-Y+1, planted about Nov Y – Feb Y+1) → `year = Y`. This covers 2012-13→2012, 2013-14→2013, 2014-15→2014 and 2015-16→2015.
- **Dry season from the 2021 report onwards:** MAFF labels it "រដូវប្រាំងឆ្នាំ Y", a calendar-year label meaning the dry season harvested in Y (planted about Nov Y-1 – early Y). It is mapped to `year = Y-1`: "dry 2021" → 2020, "dry 2024" (2024 report) → 2023, "dry 2025" (2025 report) → 2024. Evidence:
  1. The 2021 dry-season annex (p.117) has a planned area of 459,200 ha. The Phnom Penh Post (5 Mar and 7 Apr 2021) gives the same 459,200 ha as the plan for the **2020-2021** dry season, with about 649,000 ha planted by April 2021. The 2021 report gives 649,552 ha.
  2. MAFF's own 10-year national series (2025 report, PDF p.60) gives the dry season as 597,508 ha for both 2019 and 2020. This repetition is consistent with the switch from "Y-(Y+1)" to calendar-year labels counting the 2019-20 season twice.

  `season_source` records the original label and the interpretation.
- **Missing values:** a "-" in the source (no rice in that season) is left empty. When all four dry-season cells of a province are "-", no dry row is written. This applies to Koh Kong, Mondul Kiri, Ratanak Kiri, Preah Sihanouk, Stung Treng, Preah Vihear and Oddar Meanchey in some years.

## Coverage

| season | years (crop year) | provinces |
|---|---|---|
| wet | 2012, 2013, 2014, 2015, 2021, 2024, 2025 | all 24 (2012–13) or 25 (from 2014) |
| dry | 2012, 2013, 2014, 2015, 2020, 2023, 2024 | 20–22 provinces with dry rice |

**Gaps:** wet 1996–2011, 2016–2020 and 2022–2023; dry 1996–2011, 2016–2019 and 2021–2022. The 16 priority provinces are complete for wet in every covered year except Tbong Khmum in 2012–13, which was still part of Kampong Cham. Dry-season gaps among the priority provinces are only where the source has "-": Ratanak Kiri in 2012, 2013, 2014 and 2020, and Preah Vihear in 2023–2024.

## Caveats

- **Cultivated vs harvested area:** cultivated area is the area actually transplanted or broadcast. Harvested area excludes area lost to flood, drought or pests, which MAFF lists in a separate damage annex. Use `harvested_area_ha` with yield. `planted_area_ha` holds MAFF's "cultivated" area. The planned area (ផែនការ) is not included.
- **Province split:** Tbong Khmum (code 25) was created from Kampong Cham at the end of 2013 and appears separately from wet 2014. Kampong Cham drops from about 219 kha (2013) to about 130 kha (2014). Do not compare Kampong Cham across 2013/2014 without merging.
- **Status of the figures:** these are MAFF's administrative reporting figures, compiled from provincial agriculture departments. Later MAFF/NIS publications sometimes revise them slightly (see checks).
- **Dry season after the label change:** under the calendar-year convention, "dry season Y" may include early-year plantings as well as crops sown in Nov–Dec of Y-1. MAFF does not state its exact cut-off dates in these reports.

## Checks done

1. **Sum checks.** For each table and each season (wet, dry, total), the province sums of cultivated area, harvested area and production equal the reported national total row (tolerance ±2). All 63 checks pass.
2. **Internal checks.** For every row, wet + dry = annual total for area and production. Yield = production / harvested area within ±0.006 in every row except the one source inconsistency noted above (Kep, dry 2013-14).
3. **Visual spot checks against rendered PDF pages.** Each of the following matches exactly:
   - 2021 Battambang wet: 397,628 / 381,270 / 3.503 / 1,335,703
   - 2021 Kampong Chhnang dry: 42,927 / 199,609 t
   - 2014 Kampong Thom dry: 46,189 / 46,189 / 4.330 / 200,008
   - 2014 Prey Veng wet: 272,532 / 816,581 t
   - 2024 report Banteay Meanchey dry: 67,935 / 66,682 / 4.948 / 329,910
   - 2024 report Pursat dry: 54,910 / 47,472 / 4.446 / 211,061
   - 2024 report Kratie dry: 14,482 / 64,745 t
   - 2012 Prey Veng wet: 267,963 / 775,865 t
4. **Cross-check with the NIS Statistical Yearbook 2021** (tables 9.5–9.7: province cultivated area, harvested area and production, wet + dry combined, in thousand units, source MAFF Agricultural Statistics Bulletin). For 2012–2015, 284 of 294 province-year-variable comparisons agree to within rounding. The 10 differences are all for 2015 and range from 0.05 % to 1.9 % (largest: Ratanak Kiri production, 53.7 kt in the yearbook vs 52.7 kt in MAFF). They probably reflect later revisions.

## Sources examined but not used, or unobtainable

- **MAFF annual/conference reports 2016–2020 and 2022–2023:** not found on maff.gov.kh (all 41 listing pages searched) or in the MAFF eLibrary (all 58 catalogue pages searched).
  - eLibrary items "Summary report 2019-2020" (book 5eaa3815b825e), "Summary report 2020" (6098de8747980) and "Agricultural achievement magazine 2018" (5d1ac831c5970) are only 4-, 2- and 6-page previews or scans with no annex. Files are kept in `maff_elibrary/`.
  - eLibrary book 623933d233e7d (2021-22) is a 10-page excerpt.
- **MAFF "situation" reports** (របាយការណ៍ស្តីពីសភាពការណ៍…) for 2015, 2016, 2017, 2019, 2020 and 2021: scanned images (no text layer) with national tables only. Checked visually for 2016 and 2019. Files are in `maff_annual/` and Google Drive copies were looked at. The 2017 report (Drive id 1GpNybGf7HSQfKb5poEAXR4Oypx8zLFJd, 74 MB) and the first-semester 2018 report were not kept.
- **MAFF summary reports 2010, 2011 and 2012** (`maff_annual/ea585f66…`, `b47c96aa…`, `d74590b2…`; also `maff_gdrive/Report 2010.pdf`): text PDFs with national series only (e.g. national wet/dry 2001–2010) and no province annex. For 2012 the province annex was published separately (MAFF_STAT2012).
- **Open Development Cambodia** (data.opendevelopmentcambodia.net, CKAN API searched for rice / annual report / statistics):
  - Annual report on agriculture, forestry and fishery situation in 2013: https://data.opendevelopmentmekong.net/dataset/515de0ed-4aa7-4a11-9fae-13f089085ba5. Licence CC-BY-SA-4.0. It is a 17-page Khmer summary with a garbled OCR layer and no province table. File: `maff_annual/odc_maff_annual_report_2013.pdf`.
  - MAFF summary report 2005-06 (English, national only): `maff_annual/odc_maff_summary_report_2005-06.pdf`. Licence unspecified.
  - No mirrored MAFF province rice tables were found on ODC.
- **NIS Statistical Yearbook of Cambodia 2021:** https://nis.gov.kh/nis/yearbooks/StatisticalYearbookofCambodia2021.pdf (licence not stated). It has province totals 2009–2019, but **wet and dry are not separated by province**, so it is used only for cross-checks. It also has a national wet/dry series for 1980–2020 (table 9.1). File: `nis/`.
- **NIS Cambodia Agriculture Survey 2024** (https://nis.gov.kh/nis/CAS/2024/Cambodia_Agriculture_Survey_2024.pdf) and the **Census of Agriculture 2023 statistical release (EN)**: no province × season rice tables. Files: `nis/`.
- **Not obtained:**
  - CAC 2013 national report (province tables not checked).
  - MAFF "Agricultural Statistics Bulletin" (DPIC), which is cited by NIS but was not found online.
  - MAFF agricultural statistics for 1996–2011 at province × season level, which were not found online; the 2003–2008 MAFF web pages archived on web.archive.org only carry small national summaries.
  - web.archive.org was briefly "temporarily offline" during the search.
