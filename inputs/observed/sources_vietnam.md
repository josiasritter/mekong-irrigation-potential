# Viet Nam – observed rice statistics by province and season: sources

Download date: 2026-11-20. Raw files in `/Users/ritterj1/data/mekong/observed/raw/vietnam/`,
scripts `download_vn_pxweb.py`, `build_vietnam.py` in `/Users/ritterj1/data/mekong/observed/scripts/`.
Output: `vietnam_rice_province.csv` (same schema as Laos, plus `province_std`,
`source_year_label`, `notes`).

## Source

**National Statistics Office of Viet Nam (NSO; formerly General Statistics Office, GSO –
gso.gov.vn no longer resolves), PX-Web statistical database.**
- English: https://pxweb.nso.gov.vn/pxweb/en/ → "E 06. Agriculture, Forestry and Fishing"
- Vietnamese: https://pxweb.nso.gov.vn/pxweb/vi/ → "Nông nghiệp, lâm nghiệp và thủy sản"

The PX-Web JSON API (`/api/v1/`) does not expose the agriculture database, so full tables
(all provinces × 1995–Prel. 2025) were exported as PX files through the PX-Web web form
(script `download_vn_pxweb.py`; DNS for pxweb.nso.gov.vn was flaky, so the IP
210.245.31.110 was pinned with `curl --resolve`). Table date: LAST-UPDATED 2026-08-13.

| table (en / vi) | content | unit |
|---|---|---|
| E06.12 / V06.12 | planted area and production of rice by crop, whole country, 1990–2024 | thous. ha / thous. t |
| E06.13–15 / V06.13–15 | rice, whole year: planted area, yield, production by province | thous. ha, quintal/ha, thous. t |
| E06.16–18 / V06.16–18 | **spring rice = lúa đông xuân** (winter–spring) by province | " |
| E06.19–21 / V06.19–21 | **autumn rice = lúa hè thu và thu đông** (summer–autumn + autumn–winter) by province (36 units: North-Central/Central-coast, Lam Dong, South-East, Mekong Delta) | " |
| E06.22–24 / V06.22–24 | **winter rice = lúa mùa** (main/rainy season) by province | " |

Files: `NSO_pxweb_E06.xx_en.px` (parsed), `NSO_pxweb_V06.xx_vi.px` (Vietnamese labels; the PX
export loses Vietnamese diacritics, kept for reference), `*.headers` = HTTP headers.
E06.12–15 (national and whole-year tables) were downloaded but not put in the tidy table.

Licence/terms: PX metadata `COPYRIGHT=NO`; no explicit open licence found. Official
statistics; cite "National Statistics Office of Viet Nam (GSO), PX-Web database, table E06.xx".

## Provinces and coverage (`vietnam_rice_province.csv`)

Đắk Lắk, Gia Lai, Kon Tum, Đắk Nông, An Giang, Điện Biên, Quảng Trị (pre-July-2025 provinces).
- `dry` (đông xuân): crop years 1994–2024 (GSO years 1995–Prel. 2025); Điện Biên and Đắk Nông from crop year 2003.
- `wet` (mùa): 1995–2025 (Prel.); Điện Biên and Đắk Nông from 2004.
- `summer_autumn` (hè thu + thu đông): 1995–2025, only An Giang and Quảng Trị (GSO publishes
  no such crop for the Central Highlands provinces except Lâm Đồng, nor for Điện Biên).
- Variables: planted (sown) area, production, yield. **No harvested area** is published.

## Conventions and caveats

- **Season mapping**: `dry` = spring / đông xuân; `wet` = winter / mùa (main season);
  `summer_autumn` = autumn / hè thu và thu đông (kept separate because in the Mekong Delta it
  is a distinct, mostly irrigated crop; it is a rainy-season crop – merge with `wet` if one wet
  value per year is needed). Original labels in `season_source`.
- **Year mapping**: GSO labels each crop by calendar year of harvest. Winter–spring (sown
  Nov–Jan, harvested Mar–May of year t) is assigned **crop year t−1** (it follows the year-(t−1)
  main season). Mùa and hè thu/thu đông: crop year = GSO year. `source_year_label` keeps the GSO label.
- Units converted: thous. ha × 1000 → ha; thous. t × 1000 → t; quintal/ha ÷ 10 → t/ha. Values
  are as precise as the PX file (some years only 0.1 thous. ha resolution).
- Yield is reported per **sown/planted area** ("năng suất gieo trồng") → `yield_basis =
  reported_per_planted_area`; not comparable 1:1 with yield per harvested area.
- GSO note: 1995–2003 Đắk Lắk includes Đắk Nông, Lai Châu includes Điện Biên (hence Điện Biên/Đắk Nông start in 2004).
- 2025 values are preliminary ("Prel. 2025"), flagged in `notes`. From July 2025 provinces
  were merged (e.g. Đắk Nông → Lâm Đồng, Kon Tum → Quảng Ngãi, Quảng Bình → Quảng Trị,
  Kiên Giang → An Giang, Phú Yên → Đắk Lắk, Bình Định → Gia Lai); the PX tables still use
  the old 63-province units, including for 2025.
- An Giang `wet` (mùa) is small (e.g. 100 ha in 2018, ~3,500–4,800 ha after 2019); most An
  Giang rice is đông xuân and hè thu/thu đông.

## Tried / not used
- Statistical yearbook PDFs were not needed (PX-Web covers 1995–2025).
- www.gso.gov.vn / pxweb.gso.gov.vn: no longer resolve (renamed to nso.gov.vn).

## Checks done
- Spot checks (tidy vs. an independent CSV export of the same tables): Đắk Lắk đông xuân area
  GSO 2024 (47.5 thous. ha → 47,460 ha), Kon Tum đông xuân area 2010 (6.5), Quảng Trị đông xuân
  area 2000 (22.0), An Giang hè thu/thu đông production 2020 (2,348.6 thous. t), Quảng Trị hè
  thu production 2023 (128.9), Điện Biên mùa yield 2015 (29.9 q/ha → 2.99 t/ha), Gia Lai mùa
  yield Prel. 2025 (50.8 q/ha) – all match (CSV rounds to 0.1).
- Province sums: Central Highlands = Kon Tum + Gia Lai + Đắk Lắk + Đắk Nông + Lâm Đồng for
  đông xuân area, mùa area and whole-year production in 2010 and 2024 (exact).
