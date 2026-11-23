"""Parse province-level wet/dry season rice statistics for Cambodia from MAFF annual-report annexes.

Source tables: the annex "rice production by province" (Khmer: ផលិតកម្មដំណាំស្រូវ ...)
of the MAFF annual summary/conference reports. Each table has, per province (rows coded
01..24/25 in the standard MAFF/NIS order) and for wet season, dry season and annual total:
cultivated area (ha), harvested area (ha), yield (t/ha), production (t).

The PDFs have a text layer (Khmer labels are mis-encoded, numbers are fine). pdfplumber
splits some numbers into two words that touch each other (e.g. "1" + "4,903"); touching
numeric fragments are re-joined (gap < 1 pt) and cells are assigned to columns by x position.

Run:  python -I cambodia_parse.py   (paths from the repo root and data_root, see RAW / OUT below)
"""
import re
import statistics
import sys
from pathlib import Path

import pandas as pd
import pdfplumber
import yaml

# Paths: repo root from this file's location, data root from configs/study.yaml
# (works with `python -I`, which does not put the script folder on sys.path)
REPO = Path(__file__).resolve().parents[2]
DATA_ROOT = Path(yaml.safe_load((REPO / "configs" / "study.yaml").read_text())["data_root"]).expanduser()
RAW = DATA_ROOT / "observed" / "raw" / "cambodia"
OUT = REPO / "inputs" / "observed" / "cambodia_rice_province.csv"
CHECKS = DATA_ROOT / "observed" / "scripts" / "cambodia_parse_checks.txt"

# Standard MAFF / NIS province order (code -> English name as spelled in the NIS
# Statistical Yearbook 2021, tables 9.5-9.8, whose source is MAFF).
PROVINCES = {
    1: "Banteay Meanchey", 2: "Battambang", 3: "Kampong Cham", 4: "Kampong Chhnang",
    5: "Kampong Speu", 6: "Kampong Thom", 7: "Kampot", 8: "Kandal", 9: "Koh Kong",
    10: "Kratie", 11: "Mondul Kiri", 12: "Phnom Penh", 13: "Preah Vihear", 14: "Prey Veng",
    15: "Pursat", 16: "Ratanak Kiri", 17: "Siem Reap", 18: "Preah Sihanouk",
    19: "Stung Treng", 20: "Svay Rieng", 21: "Takeo", 22: "Oddar Meanchey", 23: "Kep",
    24: "Pailin", 25: "Tbong Khmum",
}

# (source_id, file relative to RAW, 1-based page, column-block order, crop year of wet season,
#  crop year assigned to dry season, wet label, dry label, table_ref)
TABLES = [
    ("MAFF_STAT2012", "maff_gdrive/Statistics 2012.pdf", 3, ("wet", "dry"), 2012, 2012,
     "rainy season 2012 (rodov vossa 2012)", "dry season 2012-2013 (rodov prang 2012-2013)",
     "MAFF 'Statistics 2012' (annexes to 2012 annual report), Annex 3, p.3"),
    ("MAFF_AR2013", "maff_annual/7d46dff6b84cd2697a81d63b5a0e2129_1503018655.pdf", 125, ("wet", "dry"), 2013, 2013,
     "rainy season 2013", "dry season 2013-2014",
     "MAFF summary report 2013, Annex 4, PDF p.125"),
    ("MAFF_AR2014", "maff_annual/96998f6f93549c6389810059579f0083_1503018702.pdf", 58, ("wet", "dry"), 2014, 2014,
     "rainy season 2014", "dry season 2014-2015",
     "MAFF summary report 2014, Annex 11, PDF p.58"),
    ("MAFF_AR2015", "maff_annual/b3c88a631c113021ad58be1aa3692e7c_1503018813.pdf", 82, ("wet", "dry"), 2015, 2015,
     "rainy season 2015", "dry season 2015-2016",
     "MAFF summary report 2015-2016, Annex 11, PDF p.82"),
    ("MAFF_AR2021", "maff_annual/56f4c26d5679e777c9bd0a616e1998b0_1647938744.pdf", 118, ("dry", "wet"), 2021, 2020,
     "rainy season 2021", "dry season 2021 (= 2020-21 season, harvested 2021)",
     "MAFF annual conference report 2021, Annex 5, PDF p.118"),
    ("MAFF_AR2024", "maff_elibrary/maff_summary_2024-25_elibrary_682aa24378c01.pdf", 56, ("dry", "wet"), 2024, 2023,
     "rainy season 2024", "dry season 2024 (= 2023-24 season, harvested 2024)",
     "MAFF summary report 2024, Annex 6, PDF p.56"),
    ("MAFF_AR2025", "maff_annual/maff_summary_report_2025_issued_2026-04-30.pdf", 57, ("dry", "wet"), 2025, 2024,
     "rainy season 2025", "dry season 2025 (= 2024-25 season, harvested 2025)",
     "MAFF summary report 2025, Annex 6, PDF p.57"),
]

NUM = re.compile(r"^-?[\d,\.]+$")
NCOL = 12  # 3 blocks x (cultivated, harvested, yield, production)


def is_num(t):
    return t == "-" or (NUM.match(t) and any(c.isdigit() for c in t))


def page_rows(page):
    """Return list of (top, code_or_None, label_words, [numeric tokens with x0,x1])."""
    words = page.extract_words(x_tolerance=1.5, y_tolerance=2)
    words.sort(key=lambda w: (round(w["top"]), w["x0"]))
    lines = []
    for w in words:
        for ln in lines:
            if abs(ln["top"] - w["top"]) <= 5:
                ln["words"].append(w)
                break
        else:
            lines.append({"top": w["top"], "words": [w]})
    out = []
    for ln in sorted(lines, key=lambda l: l["top"]):
        ws = sorted(ln["words"], key=lambda w: w["x0"])
        code = None
        rest = ws
        if ws and re.fullmatch(r"\d{2}", ws[0]["text"]) and ws[0]["x0"] < 80:
            code = int(ws[0]["text"])
            rest = ws[1:]
        # merge touching numeric fragments
        toks = []
        for w in rest:
            if not is_num(w["text"]):
                continue
            if (toks and w["text"] != "-" and toks[-1]["text"] != "-"
                    and w["x0"] - toks[-1]["x1"] < 1.0):
                toks[-1] = {"text": toks[-1]["text"] + w["text"], "x0": toks[-1]["x0"], "x1": w["x1"]}
            else:
                toks.append({"text": w["text"], "x0": w["x0"], "x1": w["x1"]})
        label = " ".join(w["text"] for w in rest if not is_num(w["text"]))
        out.append((ln["top"], code, label, toks))
    return out


def to_float(t):
    if t == "-" or t == "":
        return None
    return float(t.replace(",", ""))


def parse_table(path, pageno):
    with pdfplumber.open(path) as pdf:
        rows = page_rows(pdf.pages[pageno - 1])
    # data rows: province-coded rows with numbers, then the total row right after the last province
    prov_rows = [(t, c, l, k) for (t, c, l, k) in rows if c is not None and 1 <= c <= 25 and len(k) >= 3]
    full = [k for (_, _, _, k) in prov_rows if len(k) == NCOL]
    if len(full) < 5:
        raise RuntimeError(f"too few complete rows on {path} p{pageno}")
    edges = [statistics.median(r[i]["x1"] for r in full) for i in range(NCOL)]
    last_top = max(t for (t, _, _, _) in prov_rows)
    after = [(t, c, l, k) for (t, c, l, k) in rows if t > last_top + 3 and len(k) >= NCOL - 1]
    total_row = after[0] if after else None

    def assign(toks):
        vals = [None] * NCOL
        raw = [""] * NCOL
        for tk in toks:
            if tk["text"] == "-":
                # '-' = nil; its x position is not reliable (centred/shifted), so it is
                # not assigned to a column: the cell simply stays empty.
                continue
            i = min(range(NCOL), key=lambda j: abs(edges[j] - tk["x1"]))
            if abs(edges[i] - tk["x1"]) > 6:
                raise RuntimeError(f"token {tk['text']} not right-aligned to any column (x1={tk['x1']:.1f})")
            if raw[i]:
                raise RuntimeError(f"two tokens in column {i}: {raw[i]} / {tk['text']}")
            raw[i] = tk["text"]
            vals[i] = to_float(tk["text"])
        return vals, raw

    parsed = []
    for (t, c, l, k) in prov_rows:
        vals, raw = assign(k)
        parsed.append({"code": c, "label_raw": l, "vals": vals, "raw": raw})
    tot = assign(total_row[3])[0] if total_row else None
    return parsed, tot


def main():
    records, log = [], []
    for (sid, rel, pg, order, ywet, ydry, lwet, ldry, tref) in TABLES:
        path = RAW / rel
        parsed, tot = parse_table(path, pg)
        log.append(f"== {sid} {rel} p{pg}: {len(parsed)} province rows; codes {[p['code'] for p in parsed]}")
        for p in parsed:
            log.append(f"   {p['code']:02d} {PROVINCES[p['code']]:<17s} khmer-label(mis-encoded)={p['label_raw'][:25]!r} raw={p['raw']}")
        blocks = {order[0]: 0, order[1]: 4, "total": 8}
        # sum check vs reported total row
        for name, off in blocks.items():
            for j, var in ((0, "cultivated"), (1, "harvested"), (3, "production")):
                s = sum(p["vals"][off + j] or 0 for p in parsed)
                t = tot[off + j] if tot else None
                flag = "OK" if t is not None and abs(s - t) <= max(2, 1e-5 * t) else "DIFF"
                log.append(f"   sumcheck {name:5s} {var:10s} provinces={s:,.0f} reported_total={t} {flag}")
        # internal checks: yield ~ production / harvested ; total = wet + dry
        for p in parsed:
            v = p["vals"]
            for name, off in blocks.items():
                c, h, y, q = v[off:off + 4]
                if h and q and y:
                    if abs(q / h - y) > 0.006:
                        log.append(f"   YIELD-CHECK {sid} {p['code']:02d} {name}: q/h={q/h:.3f} reported y={y}")
            for j in (0, 1, 3):
                a = (v[j] or 0) + (v[4 + j] or 0)
                if v[8 + j] is not None and abs(a - v[8 + j]) > 2:
                    log.append(f"   WET+DRY-CHECK {sid} {p['code']:02d} col{j}: {a} vs total {v[8+j]}")
        for p in parsed:
            for season in ("wet", "dry"):
                off = blocks[season]
                c, h, y, q = p["vals"][off:off + 4]
                if all(x is None for x in (c, h, y, q)):
                    continue  # '-' in all four cells: no rice in that season reported
                records.append({
                    "country": "Cambodia",
                    "province_source": PROVINCES[p["code"]],
                    "year": ywet if season == "wet" else ydry,
                    "season": season,
                    "season_source": lwet if season == "wet" else ldry,
                    "planted_area_ha": c,
                    "harvested_area_ha": h,
                    "production_t": q,
                    "yield_t_ha": y,
                    "yield_basis": "reported" if y is not None else "",
                    "source_id": sid,
                    "source_file": str(rel),
                    "table_ref": tref + f"; row {p['code']:02d}",
                })
    df = pd.DataFrame.from_records(records)
    df = df.sort_values(["year", "season", "province_source"]).reset_index(drop=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT, index=False)
    CHECKS.write_text("\n".join(log) + "\n")
    print("\n".join(l for l in log if "CHECK" in l or "DIFF" in l or l.startswith("==")))
    print(f"wrote {len(df)} rows to {OUT}")


if __name__ == "__main__":
    sys.exit(main())
