# Lao PDR – observed rice statistics by province: sources

Download date: 2026-11-20. Raw files (unmodified apart from replacing spaces/brackets in
file names by `_`) are in `/Users/ritterj1/data/mekong/observed/raw/laos/`; scripts in
`/Users/ritterj1/data/mekong/observed/scripts/`; intermediate parses in
`/Users/ritterj1/data/mekong/observed/interim/`.

## Outputs

| file | content |
|---|---|
| `laos_rice_province.csv` | one row per province × crop year × season (`wet`, `dry`, `upland`); best available vintage |
| `laos_rice_province_total_lsb.csv` | LaoSIS table M026 "Total rice paddy" (wet + dry + upland) by province, 2020–2025 (only source for 2020; only upland-inclusive figure after 2019) |
| `laos_rice_province_all_vintages.csv` | every parsed record from every source/edition, incl. national TOTAL rows, for vintage comparison |

Schema as specified, plus three appended columns: `province_std` (harmonised English
name), `source_year_label` (year label printed in the source), `notes`.

## Sources used

1. **LaoSIS – Lao Statistical Information Service**, Lao Statistics Bureau (LSB), Ministry of
   Planning and Investment. https://laosis.lsb.gov.la/ → Statistics DB → Economic Statistics →
   Agriculture. Data provider stated in table metadata: Department of Planning and Cooperation,
   Ministry of Agriculture and Forestry (MAF; since 2025 Ministry of Agriculture and Environment).
   Tables (downloaded through the viewer's "large download", all periods/items/provinces;
   script `download_laosis.py`):
   - `DT_YEARBOOK_M001` Lowland rainfed paddy (area, yield and production by provinces) – 2009–2019, 2021–2025
   - `DT_YEARBOOK_M002` Dry season paddy – 2009–2019, 2021–2025
   - `DT_YEARBOOK_M003` Upland rainfed paddy – 2009–2019
   - `DT_YEARBOOK_M026` Total rice paddy (rainfed and dry season rice) – 2020–2025
   Files: `LaoSIS_DT_YEARBOOK_M0xx_en.csv` (parsed) and `..._lo.xlsx` (Lao-language copy);
   `*.headers` = HTTP response headers. Items: planted area (ha), harvested area (ha),
   yield (ton/ha, 2 decimals), production (ton). Planted area and yield are blank for 2009–2011.
2. **LSB Statistical Yearbooks** (PDF), LaoSIS → Publications
   (https://laosis.lsb.gov.la/board/BoardList.do?bbs_bbsid=B404, POST download via
   `/comm/DownloadFile.do`). Downloaded editions 2001–2003, 2005–2025 and the compendium
   *Statistical Yearbook 1975–2005* (folder `lsb_yearbooks/`). Parsed:
   - `YEARBOOK_2001/2002/2003/2006/2007/2008/2009.pdf`: tables "Season rice", "Irrigated rice",
     "Upland rice" by province, harvested area (ha) and production (t) for the previous and current
     year (parser `parse_lsb_yearbooks.py`; PDF page numbers are in `table_ref`).
   - `YEARBOOK_1975_-_2005.pdf`: Tables 35–40 (season / irrigated / upland rice harvested area and
     production by province, 1976, 1980, 1985, 1990, 1995–2004); text is rotated 90° and parsed
     geometrically (`parse_lsb_compendium.py`). Years ≥ 1995 used.
   - Yearbooks 2018–2025 were used only for checks (identical to LaoSIS).
3. **Evidence for the dry-season year convention**: Vientiane Times article re-published by
   Open Development Mekong, 24 June 2016, "Rice production expected to not meet targets"
   (https://opendevelopmentmekong.net/news/rice-production-expected-to-not-meet-targets/,
   copy in `evidence/`): reports 99,315 ha planted / 98,678 ha harvested dry-season rice
   "this year" (cold weather), which equals LaoSIS M002 "2016" totals.

Also downloaded but **not parsed** (different concept – census holdings, single year):
Lao Census of Agriculture 2010/11 report and 1998/99 summary (LSB, `census/`), and the
Lao Census of Agriculture 2019/20 reports (FAO WCA,
https://www.fao.org/fileadmin/templates/ess/ess_test_folder/World_Census_Agriculture/WCA_2020/WCA_2020_new_doc/WCA_2020_doc2/LAO_REP1_ENG_2020.pdf and `..._REP3_ENG_2020.pdf`).

## Tried / unobtainable

- Yearbooks 1996–2000 and 2004: not on LaoSIS; the 2005 edition lacks the rice tables
  (agriculture pages start at Table 36). 1995–1999 and 2004 therefore come from the
  1975–2005 compendium only.
- Yearbooks 2010–2017, 2019, 2021: no extractable text layer for the rice tables (scans or
  rotated/garbled text); not OCR'd. LaoSIS covers these years.
- Province × season data for **2020**: LaoSIS has only the total (M026); Yearbook 2020 shows
  "-" for 2020, Yearbook 2021 has only total paddy. → no wet/dry split for 2020 (wet crop
  2020, dry crop labelled 2020 = crop year 2019).
- Upland rice by province after 2019: not published separately (included in M026 totals).
- MAF website (www.maf.gov.la): TLS certificate expired, not used; MAF data reach LSB/LaoSIS
  anyway (MAF DoPC is the data provider).
- lsb.gov.la (WordPress) hosts no yearbooks; publications are on LaoSIS.

## Licence / terms

No explicit open licence found on LaoSIS or the yearbooks ("Copyright © 2019 Lao Statistics
Bureau"). Official statistics; cite as "Lao Statistics Bureau (LaoSIS / Statistical Yearbook
YYYY), data from Department of Planning and Cooperation, MAF".

## Conventions and caveats

- **Season mapping**: `wet` = lowland rainfed / "season rice" (ນາປີ); `dry` = dry-season /
  "irrigated rice" (ນາແຊງ); `upland` = upland rice (ເຂົ້າໄຮ່). Original labels in `season_source`.
- **Year mapping**: LSB/MAF label the dry-season crop with its harvest year (planted Nov–Jan,
  harvested Apr–May; see evidence above). Per study convention the dry crop labelled *Y* is
  assigned **crop year Y−1** (it follows the wet season of Y−1); `source_year_label` keeps *Y*.
  The convention is verified for 2016 and assumed for the other years/sources (same MAF series).
  Wet and upland: crop year = label year. Totals (M026) keep the label year and mix the
  wet crop of Y with the dry crop harvested in Y.
- **Vintage priority** per province/year/season: LaoSIS > latest yearbook edition containing
  the year > 1975–2005 compendium. Overlapping vintages agree exactly except label-year 2000,
  where the compendium has rounded figures (e.g. national season rice 510,000 ha) that differ
  from Yearbook 2001 (475,600 ha); Yearbook 2001 is used and matches FAOSTAT 2000
  (719,370 ha total rice).
- Yearbooks/compendium give **harvested area and production only** (no planted area);
  `yield_t_ha` there is computed = production / harvested area (`yield_basis =
  computed_harvested`). LaoSIS yields are as reported (`reported`; basis not stated, 2 decimals).
- "-" / "…" in the sources (nil or not available) are left empty and listed in `notes`.
  Exception: Yearbook 2009 prints 0 for Champasak upland 2009 (kept as 0).
- Known source anomalies (kept as published): LaoSIS M001 2012 Savannakhet blank (national
  total includes it → wet 2012 Savannakhet missing); M002 2025 national planted area (92,808)
  ≠ province sum (85,570) and Central/Southern region planted area identical to 2024;
  M003 2018 upland: Oudomxay production "-", Luang Namtha production 1,729 t vs ~16,000 t
  in neighbouring years, Houaphanh 40,079 t (2019: 9,365 t) – treat 2018 upland with care;
  Yearbook 2022 printed lowland 2022 planted = harvested = 714,030 ha, later revised (LaoSIS
  771,286 / 769,544 ha). 2019 wet: large planted–harvested gaps (floods) in Savannakhet,
  Khammouane, Salavan, Champasak.
- **Boundary changes**: Xaisomboun Special Region (to 2006) was dissolved into Vientiane and
  Xiengkhouang provinces in 2006 (yearbook remark); Xaisomboun province re-created 2013 from
  parts of Vientiane and Xiengkhouang. Both mapped to `province_std = Xaisomboun`; series for
  Vientiane and Xiengkhouang are not homogeneous across 2006 and 2013. Vientiane Capital was
  "Vientiane Municipality" in early editions.
- Province spelling: `province_std` uses Phongsaly, Luang Namtha, Oudomxay, Bokeo, Luang
  Prabang, Houaphanh, Xayaboury, Xiengkhouang, Vientiane, Borikhamxay (= Bolikhamxay),
  Khammouane, Savannakhet, Salavan (= Saravane), Sekong, Champasak, Attapeu, Xaisomboun,
  Vientiane Capital.

## Coverage of `laos_rice_province.csv` (18 provinces)

- wet: 1995–2025 except 2020 (and Savannakhet 2012); planted area and reported yield 2012–2025.
- dry: crop years 1994–2024 except 2019 (label 2020 not published by season); a few
  provinces start later or show "-" (e.g. Phongsaly, Bokeo, Xiengkhouang early years).
- upland: 1995–2019 (fewer provinces; none in Savannakhet/Salavan/Champasak/Vientiane Capital in later years).

## Checks done

- Province sums = national TOTAL for every parsed yearbook/compendium table and year (exact,
  except compendium upland production 1999: 1 t rounding difference).
- LaoSIS province sums vs national total: all match except the anomalies listed above.
- Spot checks against the raw files (values identical): Savannakhet dry label 2025 (25,870 ha,
  121,700 t, 4.70 t/ha; Yearbook 2025 Table 19); Phongsaly wet 2025 (8,125 ha, 34,390 t; LaoSIS
  M001); Salavan wet 2019 (79,745 / 53,268 ha, 222,270 t; Yearbook 2020 Table 73); Khammouane
  season rice 2002 (42,050 ha, 128,670 t; Yearbooks 2002/2003); Savannakhet irrigated 2008
  (25,999 ha, 118,035 t; Yearbooks 2008/2009); Luang Prabang upland 2000 (32,110 ha, 56,100 t;
  Yearbook 2001); Savannakhet season rice 1996 (65,802 ha, 197,406 t; compendium Tables 35/36);
  Champasak irrigated 2002 (5,200 ha, 22,050 t; Yearbook 2002).
- National wet+dry+upland harvested area 1996 (553,741 ha) equals FAOSTAT 1996; LaoSIS M026
  2021 harvested area (939,663 ha) ≈ FAOSTAT 2021 (939,662 ha).
