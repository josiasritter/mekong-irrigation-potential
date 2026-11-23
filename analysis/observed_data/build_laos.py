"""Build tidy Lao PDR province x crop-year x season rice table.

Inputs (all under RAW = <data_root>/observed/raw/laos; data_root from configs/study.yaml):
  LaoSIS_DT_YEARBOOK_M001_en.csv  lowland rainfed (wet) 2009-2025 (no 2020)
  LaoSIS_DT_YEARBOOK_M002_en.csv  dry season           2009-2025 (no 2020)
  LaoSIS_DT_YEARBOOK_M003_en.csv  upland               2009-2019
  LaoSIS_DT_YEARBOOK_M026_en.csv  total (wet+dry+upland) 2020-2025 -> separate file
  interim/lsb_yearbooks_2001_2009_rice.csv      (parse_lsb_yearbooks.py)
  interim/lsb_compendium_1975_2005_rice.csv     (parse_lsb_compendium.py)

Year convention: LSB/MAF label dry-season rice with the calendar year of harvest (the
crop planted Nov-Jan and harvested Apr-May of year Y). Following the study convention
(crop year = year the wet season is planted; the following dry crop gets the same year)
the dry crop labelled Y is assigned crop year Y-1. Wet and upland: crop year = label year.

Priority per (province, crop year, season): LaoSIS > latest LSB yearbook edition > LSB
1975-2005 compendium. All vintages are written to laos_rice_province_all_vintages.csv.
"""
import csv, re, sys, os
from pathlib import Path

import pandas as pd
import yaml

# Paths: repo root from this file's location, data root from configs/study.yaml
# (works with `python -I`, which does not put the script folder on sys.path)
REPO = Path(__file__).resolve().parents[2]
DATA_ROOT = Path(yaml.safe_load((REPO / "configs" / "study.yaml").read_text())["data_root"]).expanduser()
RAW = str(DATA_ROOT / "observed" / "raw" / "laos")
INT = str(DATA_ROOT / "observed" / "interim")
OUT = sys.argv[1] if len(sys.argv) > 1 else str(REPO / "inputs" / "observed")

STD = {"vientiane capital": "Vientiane Capital", "vientiane mun": "Vientiane Capital",
       "phongsaly": "Phongsaly", "luangnamtha": "Luang Namtha", "oudomxay": "Oudomxay", "bokeo": "Bokeo",
       "luangprabang": "Luang Prabang", "huaphanh": "Houaphanh", "xayaboury": "Xayaboury", "xayabury": "Xayaboury",
       "xiengkhuang": "Xiengkhouang", "vientiane": "Vientiane", "borikhamxay": "Borikhamxay",
       "khammuane": "Khammouane", "savannakhet": "Savannakhet", "saravane": "Salavan", "sekong": "Sekong",
       "champasack": "Champasak", "attapeu": "Attapeu", "xaysomboon": "Xaisomboun", "xaysomboun": "Xaisomboun",
       "xaysomboon sr": "Xaisomboun", "total": "TOTAL"}
def std(name):
    n = re.sub(r"\s+", " ", name.strip().lower().replace(".", "")).strip()
    if re.search(r"vientiane\s*(cap|mun)", n):
        return "Vientiane Capital"
    for k in sorted(STD, key=len, reverse=True):
        if re.search(r"\b" + k, n):
            return STD[k]
    raise KeyError(name)

COLS = ["country", "province_source", "year", "season", "season_source", "planted_area_ha",
        "harvested_area_ha", "production_t", "yield_t_ha", "yield_basis", "source_id", "source_file",
        "table_ref", "province_std", "source_year_label", "notes"]

recs = []  # one dict per (source, province, label year, season)

# ---- LaoSIS ----
LAOSIS = {"M001": ("wet", "Lowland rainfed paddy"), "M002": ("dry", "Dry season paddy"),
          "M003": ("upland", "Upland rainfed paddy"), "M026": ("total", "Total rice paddy (rainfed and dry season rice) [incl. upland]")}
ITEM = {"T001": "planted_area_ha", "T002": "harvested_area_ha", "T003": "yield_t_ha", "T004": "production_t"}
for tid, (season, slab) in LAOSIS.items():
    fn = f"LaoSIS_DT_YEARBOOK_{tid}_en.csv"
    df = pd.read_csv(os.path.join(RAW, fn), dtype=str, encoding="latin-1", keep_default_na=False)
    ycols = [c for c in df.columns if re.match(r"\d{4} Year", c)]
    for _, r in df.iterrows():
        code = r.iloc[0]
        if len(code) != 6:   # skip national total (001) and regions (002-004)
            continue
        for yc in ycols:
            y = int(yc[:4])
            rec = dict(src="laosis", prio=3, edition=9999, province_source=r.iloc[1], season=season,
                       season_source=slab, label_year=y, source_file=fn,
                       table_ref=f"LaoSIS table DT_YEARBOOK_{tid}, col '{yc}'", dash=[])
            for it, var in ITEM.items():
                v = df[(df.iloc[:, 0] == code) & (df.iloc[:, 2] == it)][yc]
                v = v.iloc[0] if len(v) else ""
                if v in ("-", "...", "…"):
                    rec["dash"].append(var); v = ""
                rec[var] = v
            recs.append(rec)

# ---- LSB yearbooks 2001-2009 ----
yb = pd.read_csv(os.path.join(INT, "lsb_yearbooks_2001_2009_rice.csv"), dtype=str, keep_default_na=False)
SLAB = {"wet": "Season rice (ນາປີ)", "dry": "Irrigated rice (ນາແຊງ, dry season)", "upland": "Upland rice (ເຂົ້າໄຮ່)"}
for (fn, page, prov, yr, season, table, ed), g in yb.groupby(["source_file", "page", "province", "year", "season", "table", "edition"]):
    rec = dict(src="lsb_yearbook", prio=2, edition=int(ed), province_source=prov, season=season,
               season_source=SLAB[season] + f" [{table}]", label_year=int(yr), source_file="lsb_yearbooks/" + fn,
               table_ref=f"LSB Statistical Yearbook {ed}, PDF page {page}, {table}", dash=[], planted_area_ha="", yield_t_ha="")
    for _, r in g.iterrows():
        rec[r["variable"]] = r["value"]
        if r["raw"].strip() in ("-", "_", "…"):
            rec["dash"].append(r["variable"])
    recs.append(rec)

# ---- LSB compendium 1975-2005 (years 1996-2004 only) ----
cp = pd.read_csv(os.path.join(INT, "lsb_compendium_1975_2005_rice.csv"), dtype=str, keep_default_na=False)
cp = cp[cp["year"].astype(int) >= 1995]
for (prov, code, yr, season), g in cp.groupby(["province", "province_code", "year", "season"]):
    if code == "00":
        prov = "TOTAL"
    tabs = ", ".join(f"Table {t} p.{p}" for t, p in sorted(set(zip(g["table"], g["page"]))))
    rec = dict(src="lsb_compendium", prio=1, edition=2005, province_source=prov, season=season,
               season_source={"wet": "Season rice", "dry": "Irrigated rice", "upland": "Upland rice"}[season],
               label_year=int(yr), source_file="lsb_yearbooks/YEARBOOK_1975_-_2005.pdf",
               table_ref=f"LSB Statistical Yearbook 1975-2005, {tabs}", dash=[], planted_area_ha="", yield_t_ha="")
    for _, r in g.iterrows():
        rec[r["variable"]] = r["value"]
        if r["raw"].replace("|", "").strip() in ("-", "--", "…"):
            rec["dash"].append(r["variable"])
    recs.append(rec)

SRCID = {"laosis": "LSB_LaoSIS", "lsb_yearbook": "LSB_SYB", "lsb_compendium": "LSB_SYB_1975_2005"}
rows = []
for r in recs:
    prov = std(r["province_source"])
    y = r["label_year"] - 1 if r["season"] == "dry" else r["label_year"]
    def num(v):
        return float(v) if v not in ("", None) else None
    ha, pr, yl = num(r.get("harvested_area_ha")), num(r.get("production_t")), num(r.get("yield_t_ha"))
    if yl is not None:
        basis = "reported"
    elif ha and pr is not None and ha > 0:
        yl, basis = round(pr / ha, 3), "computed_harvested"
    else:
        basis = ""
    notes = []
    if r["dash"]:
        notes.append("source shows '-' or '...' (nil/not available) for " + "/".join(r["dash"]))
    if r["season"] == "dry":
        notes.append(f"dry crop labelled {r['label_year']} in source (harvested {r['label_year']}) -> crop year {y}")
    if r["season"] == "total":
        notes.append("national-statistics total of wet + dry + upland for label year; dry part is the crop harvested in that year")
    rows.append(dict(country="Lao PDR", province_source=re.sub(r"^[^A-Za-z]+", "", r["province_source"]).strip(), year=y, season=r["season"],
                     season_source=r["season_source"], planted_area_ha=r.get("planted_area_ha", ""),
                     harvested_area_ha=r.get("harvested_area_ha", ""), production_t=r.get("production_t", ""),
                     yield_t_ha="" if yl is None else yl, yield_basis=basis,
                     source_id=SRCID[r["src"]] + ("" if r["src"] != "lsb_yearbook" else f"_{r['edition']}"),
                     source_file=r["source_file"], table_ref=r["table_ref"], province_std=prov,
                     source_year_label=r["label_year"], notes="; ".join(notes),
                     _prio=r["prio"], _ed=r["edition"]))

allv = pd.DataFrame(rows)
# drop rows that carry no value at all
valcols = ["planted_area_ha", "harvested_area_ha", "production_t"]
allv = allv[(allv[valcols] != "").any(axis=1)]
allv.sort_values(["province_std", "season", "year", "_prio", "_ed"]).drop(columns=["_prio", "_ed"]) \
    .to_csv(os.path.join(OUT, "laos_rice_province_all_vintages.csv"), index=False, columns=COLS)

best = (allv[allv.province_std != "TOTAL"]
        .sort_values(["_prio", "_ed"], ascending=False)
        .drop_duplicates(["province_std", "year", "season"]))
main = best[best.season != "total"].sort_values(["province_std", "year", "season"])
main.to_csv(os.path.join(OUT, "laos_rice_province.csv"), index=False, columns=COLS)
tot = best[best.season == "total"].sort_values(["province_std", "year"])
tot.to_csv(os.path.join(OUT, "laos_rice_province_total_lsb.csv"), index=False, columns=COLS)
print(main.groupby(["season", "source_id"]).year.agg(["min", "max", "count"]))
print(main.pivot_table(index="year", columns="season", values="province_std", aggfunc="count"))
