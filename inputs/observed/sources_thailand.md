# Thailand: observed province-level rice statistics, sources and notes

Compiled 2026-11-20 (download date for every file below). Raw files are kept unmodified in
`/Users/ritterj1/data/mekong/observed/raw/thailand/`. They are parsed by
`/Users/ritterj1/data/mekong/observed/scripts/thailand_parse.py`, run as
`/Users/ritterj1/miniconda3/envs/mekonggac/bin/python -I thailand_parse.py`.

Outputs (this folder):
- `thailand_rice_province.csv` is the tidy table, one row per province × year × season. Forecasts are excluded, and where several sources cover the same cell only the highest-priority one is kept.
- `thailand_rice_province_allsources.csv` keeps every parsed record, including forecasts and overlapping vintages, with a `status` column. Use it for auditing.

## Publisher and licence

All data come from the **Office of Agricultural Economics (OAE, สำนักงานเศรษฐกิจการเกษตร), Ministry of Agriculture and Cooperatives, Thailand**. The tables come from the OAE crop-production survey (สำรวจภาวะการผลิต).
- **Licence or terms:** not stated on the files or pages we retrieved. data.go.th, which normally carries Open Government licences, refused automated access (HTTP 403 "Access Denied").
- **Retrieval:** the old oae.go.th file tree (`/assets/portals/1/...`, `/download/...`, `/Prcai/...`) no longer resolves. The live site is now an Angular single-page app and returns its HTML shell for these paths. Every file was therefore fetched from **Internet Archive Wayback Machine** captures: `https://web.archive.org/web/<timestamp>id_/<original URL>`. Original URLs and capture timestamps are listed below.

## Year and season convention

These definitions come from OAE yearbook 2567, pp. 4–9:
- **Major rice (ข้าวนาปี, season = `wet`):** planted 1 May – 31 Oct. Major rice "ปี Y" (later labelled "ปีเพาะปลูก Y/Y+1", Buddhist era) gives `year` = Y − 543. For example, 2565/66 → 2022.
- **Second rice (ข้าวนาปรัง, season = `dry`):** planted 1 Nov of year Y−1 to 30 Apr of year Y. OAE states that "second rice ปี 2568 corresponds to crop year 2567/68". The second-rice crop that follows major rice of BE year Y−1 is therefore labelled Y. We map second rice "ปี Y" to `year` = Y − 544. For example, second rice ปี 2566 (planted Nov 2022 – Apr 2023, harvested about Feb–Oct 2023) → `year` 2022, the same crop year as major rice 2565/66.
  - The monthly harvest table `second rice 62 province 30-1-63-2(2).pdf`, which shows harvest Feb–Oct 2562, supports this mapping.
  - The original label is kept in `season_source`, and the BE year in `year_source_be`.
- **Southern exception:** six southern east-coast provinces (Nakhon Si Thammarat, Songkhla, Phatthalung, Pattani, Yala, Narathiwat) plant major rice 16 Jun – 28 Feb. None of them is in the Mekong basin.

## Units and conversions

- Areas: rai → ha, × 0.16. The original rai values are kept in `planted_rai` and `harvested_rai`.
- Production: tonnes, as published.
- Yield: kg/rai → t/ha, × 0.00625.
  - `yield_t_ha` is the **reported yield per harvested area** (ผลผลิตต่อไร่ "เก็บ"), so `yield_basis` = `harvested` in all rows.
  - Where the source also gives yield per planted area (all single-year tables and the old xls files), it is in `yield_planted_t_ha`. The yearbook tables print only one yield column; we checked that it is per harvested area (production ÷ harvested area reproduces it).
- No value was computed, estimated or interpolated.

## Sources used (priority order when cells overlap)

### 1. `OAE_PROV_PDF`: OAE single-year province tables, "ข้าวนาปี/ข้าวนาปรัง: เนื้อที่เพาะปลูก เนื้อที่เก็บเกี่ยว ผลผลิต และผลผลิตต่อไร่ … ณ ความชื้น 15%"

Each file has 3 pages. Columns: planted area (rai), harvested area (rai), production (t, at 15 % moisture), yield per planted rai (kg), yield per harvested rai (kg). Rows are the national total, 4 regions and all provinces.

- **`raw/thailand/oae_prcai_pdf/`**
  - Original location: `https://www.oae.go.th/assets/portals/1/fileups/prcaidata/files/<file name>`, captures 2019-02 to 2024-05.
  - Major rice: `major rice 52.pdf`, `major rice 53.pdf`, `major rice 54 province.pdf` … `major rice 60 province.pdf`, `major rice 61 province(1).pdf`, `major rice 62.pdf`, `major rice 63 province.pdf`, `major rice 64 province.pdf`, `major rice 65(1).pdf`. These cover BE 2552–2565, i.e. 2009–2022. The 2565/66 file is stamped "passed by the data-quality subcommittee, 30 Oct 2566".
  - Second rice: `second rice 52/53/54/55 province.pdf`, `second rice 57province.pdf`, `58 province`, `59province`, `60 province(2)`, `secondrice61.pdf`, `second rice 62 province 30-1-63.pdf`, `second rice 63 province(1).pdf`, `ข้าวนาปรัง 64.pdf`. These cover BE 2552–2564 without 2556, i.e. years 2008–2020 without 2012.
- **`raw/thailand/oae_fieldcrop_pdf/`**
  - Original location: `http://www.oae.go.th/assets/portals/1/files/production/fieldcrop/{majorrice,secondrice}/<n>-<yy>.pdf`, captures 2018–2019.
  - Used:
    - `majorrice_1-51-52.pdf`: major rice 2551, i.e. 2008.
    - `secondrice_1-51.pdf`: second rice 2551, i.e. 2007.
    - `secondrice_4-56.pdf`: second rice 2556, i.e. 2012. This is table 4, by irrigation zone. Only the province-total rows were used, because the stand-alone 2556 province file is not archived.
  - Also downloaded, not parsed for the main table:
    - Table 1, `*_1-52..59`: duplicates the prcaidata files. From 2556 these files contain only regional tables.
    - **Irrigation-zone tables for each year** (table 4, and table 3 for major rice 2555): province values split into "ในเขตชลประทาน / นอกเขตชลประทาน". These are parsed into a separate file; see the section "Irrigation-zone table" at the end.
- **Checks:** for every file, the parsed province values sum exactly to the printed national total (planted area, harvested area and production). Reported yields agree with production ÷ area to within ±2 kg/rai.

### 2. `OAE_YEARBOOK_2567`: "สถิติการเกษตรของประเทศไทย ปี 2567 / Agricultural Statistics of Thailand 2024"

- **File:** `raw/thailand/oae_yearbook/yearbook2567.pdf`, from `https://oae.go.th/assets/portals/1/files/jounal/2568/yearbook2567.pdf` (capture 2025-03-31).
- **Table 1.3, major rice, pp. 33–35:** BE 2565, 2566 and 2567f.
- **Table 1.6, second rice, pp. 46–48:** BE 2566, 2567P and 2568f.
- Columns: planted area, harvested area, production and yield (harvested basis), for each of the 3 years. English province names are printed and were used for matching.
- **Used for:**
  - major rice 2566, i.e. 2023;
  - second rice 2566, i.e. 2022;
  - second rice 2567P, i.e. 2023, flagged `status = preliminary`.
- **Excluded:** the forecasts 2567f (major rice 2024) and 2568f (second rice crop year 2024). They remain in the all-sources file.
- **Caveat:** in the second-rice table, a few tiny provinces are grouped as "อื่น ๆ / Others" (about 60 rai). That row cannot be attributed to a province.

### 3. `OAE_YEARBOOK_2566`: "สถิติการเกษตรของประเทศไทย ปี 2566"

- **File:** `raw/thailand/oae_yearbook/statistic2566.pdf`, from `https://oae.go.th/assets/portals/1/files/jounal/2567/statistic2566.pdf` (capture 2024-10-23).
- **Tables:** Table 1.3 (major rice 2564, 2565, 2566f; pp. 35–37) and Table 1.6 (second rice 2565, 2566P, 2567f; pp. 48–49).
- **Used for:** second rice 2565, i.e. 2021. It is not available elsewhere.
- **Caveat:** p. 50, the southern provinces of Table 1.6, has an overlapping or garbled text layer and was not parsed, so southern provinces are missing for dry 2021. No basin province is affected.
- Its 2564 and 2565 major-rice values are identical to source 1.

### 4. `OAE_YEARBOOK_2550`: "สถิติการเกษตรของประเทศไทย ปี 2550 / Agricultural Statistics of Thailand 2007"

- **File:** `raw/thailand/oae_yearbook/yearbook50.pdf`, from `http://www.oae.go.th/download/journal/yearbook50.pdf` (capture 2011-04-14).
- **Tables:** Table 4 (major rice 2548–2550, pp. 26–28) and Table 6 (second rice 2549–2551, pp. 30–32).
- **Used for:**
  - major rice 2548–2550, i.e. 2005–2007;
  - second rice 2549–2550, i.e. 2005–2006.
- The Thai text layer is CID-garbled, so provinces were matched on the printed English names.

### 5. `OAE_PRCAI_XLS_2006` / `OAE_PRCAI_XLS_2007`: OAE "Prcai" 2-year comparison spreadsheets

- **Files:** `raw/thailand/oae_old/Majorrice05.xls`, `Second rice05.xls` and `second_rice.xls`.
- **Original location:** `http://www.oae.go.th:80/Prcai/<name>.xls` (captures 2006-04-21 and 2007-01-19).
- **Content:** planted area, harvested area, production and yield (planted and harvested basis) by province, comparing 2 years.
- **Used for:**
  - major rice 2547, i.e. 2004;
  - second rice 2547, i.e. 2003;
  - second rice 2548, i.e. 2004.
- `Second rice05.xls` and `second_rice.xls` agree for 2548.

**Priority rules:**
- Source 1 is preferred over the yearbooks, which are preferred over the xls files. Among yearbooks, the later edition wins.
- Wherever more than one non-forecast source covers the same cell, values are identical, with these exceptions:
  - second rice 2551 (2007): production in yearbook 2550 is about 1.2 % lower than in source 1. See the moisture caveat.
  - major rice 2548 (2005), harvested area: Ang Thong and Lop Buri differ between yearbook 2550 (kept) and `Majorrice05.xls`.
  - second rice 2549 (2005), harvested area: Kamphaeng Phet differs by 1 rai.

## Downloaded but not used in the table

- `oae_xls/Majorrice09.xls`, `Majorrice10.xls`, `Second rice10.xls`, `Second rrice11.xls` (`http://www.oae.go.th/download/prcai/...`, captured 2014): preliminary survey results ("ผลสำรวจเบื้องต้น") for 2552 and 2553 by rice type, irrigation zone and variety. Superseded by source 1.
- `oae_xls/11-04การผลิตข้าว.xlsx` (OAE government data catalogue, `.../files/oaegdcatalog/stat/11-15/`, captured 2022): forecast ("ผลพยากรณ์") 2564 by province. Not used.
- `oae_old/majorrice52-54.pdf`, `DryCrop_majorrice.pdf`, `DryCrop_secondrice.pdf` (`http://www.oae.go.th/download/prcai/DryCrop/...`): 3-year tables with forecast final years. No moisture basis is stated. Kept for the moisture comparison below.
- `oae_old/Major rice48.xls`, `majorrice48.xls`, `Second rice48.xls`, `secondrice48.xls`: earlier vintage of the 2547–48 tables, without harvested area.
- `oae_old/economicdata_*.html`: archived OAE index pages that give the titles of the fieldcrop tables 1–11.
- `oae_prcai_pdf/majorrice60.pdf` duplicates `major rice 60 province.pdf`. `second rice 62 province 30-1-63-2(2).pdf` is the monthly harvest calendar.

## Sources tried but unobtainable

- **data.go.th** (CKAN API and dataset pages such as `nabc-oae0004` and `nabc-oae00231`): HTTP 403, blocked for scripted access and for WebFetch. There are no Wayback captures of those datasets.
- **Live oae.go.th:** the old file URLs now return the single-page-app shell. The site's JSON API was not used.
- **Province tables before 2004 (major) and 2003 (dry), i.e. 1996–2003:**
  - Nothing is archived. The OAE yearbooks for 2541–2549 and `yearbook2552`/`2553`/`54` are captured only as redirects or 404s, and `newsinfo/yearbook/1997-98/` holds only an unrelated table.
  - `product/majorrice.html` (2001) has national totals only and was deleted.
  - NSO Statistical Yearbooks reproduce OAE tables, but only recent editions are online.
- **Major rice 2567 (2024) final values** and **second rice 2568 (crop year 2024):** only forecasts exist (yearbook 2567, NSO SYB 2025 Table 11.4). `major rice 66.pdf` (2566/67) was captured only as a redirect.
- **Rice Department and Land Development Department:** no province time series was found.

## Caveats

1. **Irrigated and rainfed are mixed.** Major rice includes irrigated wet-season rice, and second rice is mostly, but not only, irrigated. For a split by irrigation zone in 2008–2017, see `thailand_rice_province_irrigation_zone.csv` (last section).
2. **Moisture basis:**
   - From 2551 (2008), production is reported "at 15 % moisture".
   - The 2004–2007 sources (yearbook 2550 and the Prcai xls files) state no basis. Where an un-stated-basis table overlaps the 15 % series, its production is consistently **0.988×** the 15 % value: 2009 and 2010 major rice in `majorrice52-54.pdf`, and 2551 second rice in yearbook 2550.
   - 0.988 equals 0.85/0.86, which suggests a 14 % moisture basis. Pre-2008 production and yields are therefore probably about 1.2 % lower than the later series. **They were not converted.**
3. **Bueng Kan** was split from Nong Khai in 2011. Tables up to major rice 2553 and second rice 2554 have 76 provinces, with Bueng Kan included in Nong Khai. From major rice 2554 and second rice 2555 onward, Bueng Kan is separate.
4. **Some names are abbreviated in the source.** Bangkok appears as กรุงเทพฯ and Phra Nakhon Si Ayutthaya as อยุธยา. Mapping uses the canonical Thai name, kept in `province_thai`, plus the OAE English spelling, kept in `province_source`.
5. **Second-rice tables list only provinces with second rice.** Cells shown as "-" in the source are left empty.
6. **Status:**
   - Dry 2023 (second rice 2567P) is preliminary.
   - Yearbook values for the most recent year are usually revised in later editions.
   - Major rice 2022 from source 1 is identical to both yearbooks.
7. **Yield is per harvested area.** Planted-basis yield, where available, is in `yield_planted_t_ha`. The 2011 major rice season (flood year) has a large gap between planted and harvested area.

## Coverage of the final table

- **Wet (major rice):** 2004–2023, i.e. 20 years.
- **Dry (second rice):** 2003–2023, i.e. 21 years.
- About 76–77 provinces per year for wet. Dry has 64–73 provinces per year; only provinces with second rice are listed, and southern provinces are missing in 2021.
- **All 18 priority basin provinces** are present in every year and season above: Ubon Ratchathani, Nakhon Ratchasima, Surin, Buri Ram, Sakon Nakhon, Udon Thani, Roi Et, Khon Kaen, Si Sa Ket, Chiang Rai, Yasothon, Nakhon Phanom, Kalasin, Chaiyaphum, Nong Bua Lam Phu, Amnat Charoen, Mukdahan and Maha Sarakham.
- **Gaps:** 1996–2003 (wet), 1996–2002 (dry), and 2024–2025 (final values not yet published).

## Spot checks (parsed value against the raw file text)

| Season, year | Province | Source page or row | Values checked |
|---|---|---|---|
| wet 2020 | Ubon Ratchathani | `major rice 63 province.pdf` p.2 | 4,070,805 / 4,022,590 rai; 1,428,830 t; 355 kg/rai ✓ |
| wet 2009 | Nakhon Ratchasima | `major rice 52.pdf` p.2 | 3,258,704 / 3,145,456; 939,810; 299 ✓ |
| dry 2012 | Ubon Ratchathani | `secondrice_4-56.pdf` p.4 | 163,181 / 162,131; 68,715; 424 ✓ |
| wet 2023 | Chiang Rai | `yearbook2567.pdf` p.33, column 2566 | 1,277,745 / 1,273,051; 703,075; 552 ✓ |
| wet 2006 | Si Sa Ket | `yearbook50.pdf` p.27, column 2549 | 2,261,120 / 2,185,797; 818,717; 375 ✓ |
| dry 2018 | Roi Et | `second rice 62 province 30-1-63.pdf` p.2 | 173,766 / 172,936; 101,636; 588 ✓ |
| wet 2004 | Surin | `Majorrice05.xls` row 39, column 2547 | 2,674,754 / 2,639,988; 908,628; 344 ✓ |

In addition:
- The province sums reproduce the printed national totals for every parsed single-year file and yearbook column. The two partial yearbook tables noted above are the exceptions.
- No harvested area exceeds planted area.
- Overlapping non-forecast sources agree, apart from the differences listed under the priority rules.

## Irrigation-zone table: `thailand_rice_province_irrigation_zone.csv`

- **Schema:** the same columns as `thailand_rice_province.csv`, plus:
  - `zone`: `total`, `inside` or `outside`. The table prints the province total row, so `total` is included.
  - `share_of_planted_pct`: the source's "ร้อยละ เนื้อที่เพาะปลูก", i.e. the zone's share of planted area, in %.
- **`source_id`:** `OAE_IRRIG_ZONE_PDF`.
- **Parser:** the same script (`irrigation_main()`).
- Every number is read from the file. Nothing is derived except the unit conversions described above.

**Source tables.** All are OAE, titled "ข้าวนาปี/ข้าวนาปรัง: เนื้อที่เพาะปลูก เนื้อที่เก็บเกี่ยว ผลผลิต และผลผลิตต่อไร่ จำแนกตามเขตชลประทาน รายภาค และรายจังหวัด … ณ ความชื้น 15%". All were retrieved via Wayback on 2026-11-20.

| season, year (BE label) | file in `raw/thailand/` | original URL (Wayback capture) |
|---|---|---|
| wet 2009–2011, 2013–2015 (2552/53–2554/55, 2556/57–2558/59) | `oae_fieldcrop_pdf/majorrice_4-52-53.pdf` … `majorrice_4-58-59.pdf` (except 4-55-56) | `http://www.oae.go.th/assets/portals/1/files/production/fieldcrop/majorrice/4-<yy>-<yy>.pdf` (2019 captures) |
| wet 2012 (2555/56) | `oae_fieldcrop_pdf/majorrice_3-55-56.pdf`. In 2555/56 the irrigation table is table 3; `4-55-56` is a fertiliser table. | `http://oae.go.th/assets/portals/1/files/production/fieldcrop/majorrice/3-55-56.pdf` (20190918133703) |
| wet 2017 (2560/61) | `oae_prcai_pdf/การชลประทานข้าวนาปี 60.pdf` | `http://oae.go.th/assets/portals/1/fileups/prcaidata/files/การชลประทานข้าวนาปี 60.pdf` (20190918214801) |
| dry 2008–2015 (ปี 2552–2559) | `oae_fieldcrop_pdf/secondrice_4-52.pdf` … `secondrice_4-59.pdf` | `http://www.oae.go.th/assets/portals/1/files/production/fieldcrop/secondrice/4-<yy>.pdf` (2019 captures) |
| dry 2016 (ปี 2560) | `oae_prcai_pdf/irrigation second rice 60.pdf` | `http://www.oae.go.th:80/assets/portals/1/fileups/prcaidata/files/irrigation%20second%20rice%2060.pdf` (20190214183427) |

**Units and basis.** The same as the main table: rai converted to ha; tonnes at 15 % moisture; yield per harvested area, with the planted basis in `yield_planted_t_ha`.

**Zone definition.**
- The rice tables do not define the zones.
- OAE yearbooks define:
  - irrigated area (พื้นที่ชลประทาน) as the service area of the Royal Irrigation Department: large, medium and small projects, electric pumping projects and "monkey-cheek" retention projects (yearbook 2567, item 39, p. 8);
  - "Irrigable Areas" as the service areas of large- and medium-scale RID projects (yearbook 2550, p. 16).
- **"Inside" therefore means located inside an irrigation-project service area, not that the field was actually irrigated that season.** "Outside" is the best available proxy for rainfed rice, but it can include fields with private or pump irrigation.

**Coverage.**
- Wet: 2009–2015 and 2017. **There is no 2016 (2559/60) wet table**: none is archived.
- Dry: 2008–2016.
- Provinces per year: wet has 76–77 provinces (Bueng Kan from 2011); dry has 71–74 provinces.
- All 18 priority provinces are present in every year.

**Gaps and anomalies.**
- Chanthaburi (dry 2014–2016) and Yala (dry 2015) are printed with "-" throughout and are absent from the main table.
- Mae Hong Son, dry 2008, has no "inside" row.
- Bueng Kan is misspelled "บีงกาฬ" in major rice 2554/55; it was mapped to Bueng Kan.

**Checks.**
- In all 1,258 province-year-seasons that have a zone split, inside + outside = total exactly for planted area. Harvested area and production also match exactly, except dry 2015 Rayong, where the printed zone rows exceed the printed total by 3 rai and 3 t (a source inconsistency, kept as printed).
- Total rows equal the main table (`thailand_rice_province.csv`) for planted area, harvested area and production in all 1,258 cases, except dry 2008 Nakhon Ratchasima production: 112,975 t here against 112,976 t in the province file.
- Printed yields match production ÷ area (±2 kg/rai), and printed % shares match the zone ÷ total planted area (±0.06).

**Spot checks** (parsed value against the raw PDF text; all match):
- wet 2009 Ubon Ratchathani, outside: 3,236,913 / 3,036,522 rai; 987,952 t; 325 kg/rai; 91.79 %
- wet 2013 Khon Kaen, inside: 310,261 / 300,479; 104,558; 348; 12.47 %
- wet 2017 Surin, outside: 2,819,605 / 2,720,257; 1,027,628; 378; 93.68 %
- dry 2012 Roi Et, outside: 181,445 / 177,103; 91,789; 518; 84.00 %
- dry 2016 Nakhon Ratchasima, inside: 22,155 / 21,790; 13,676; 628; 90.38 %
- wet 2011 Bueng Kan, outside: 518,642 / 394,180; 150,462; 382; 92.31 %

**Share of planted area outside irrigation zones, 18 priority provinces, all years, as printed:**
- **Wet season:** median 91.7 % (range 63.6–97.9 %). Lowest are Chiang Rai (province median 67 %) and Kalasin (75 %); highest are Yasothon (95 %) and Amnat Charoen (97.5 %).
- **Dry season:** median 64.8 % (range 2.5–100 %), with very large variation between provinces. Kalasin (10 %), Ubon Ratchathani (18 %) and Nakhon Ratchasima (24 %) are mostly inside irrigation zones; Nong Bua Lam Phu (100 %) is entirely outside.
