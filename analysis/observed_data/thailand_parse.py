"""Parse OAE (Office of Agricultural Economics, Thailand) province-level rice tables
(major rice = ข้าวนาปี, wet season; second rice = ข้าวนาปรัง, off-season) into a tidy CSV.

Raw inputs live in <data_root>/observed/raw/thailand/ (downloaded unmodified,
mostly via web.archive.org copies of oae.go.th; data_root from configs/study.yaml). See
inputs/observed/sources_thailand.md

Year convention (OAE definitions, yearbook 2567 p.4-9):
  * major rice "ปี Y" / "ปีเพาะปลูก Y/Y+1" = planted 1 May - 31 Oct of BE year Y  -> year = Y - 543
  * second rice "ปี Y" = planted 1 Nov (Y-1) - 30 Apr (Y); OAE states second rice year Y
    corresponds to crop year (Y-1)/Y, i.e. it follows major rice of BE year Y-1 -> year = Y - 544
Units: rai -> ha (x0.16); kg/rai -> t/ha (x0.00625); tonnes kept.
Only values read from the files are written; nothing is estimated.

Usage: python -I thailand_parse.py
"""
import re
import sys
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

import pandas as pd
import pdfplumber
import yaml

# Paths: repo root from this file's location, data root from configs/study.yaml
# (works with `python -I`, which does not put the script folder on sys.path)
REPO = Path(__file__).resolve().parents[2]
DATA_ROOT = Path(yaml.safe_load((REPO / "configs" / "study.yaml").read_text())["data_root"]).expanduser()
RAW = DATA_ROOT / "observed" / "raw" / "thailand"
OUT = REPO / "inputs" / "observed" / "thailand_rice_province.csv"

RAI_HA = 0.16
KGRAI_THA = 0.00625

# Canonical Thai province names -> English (OAE yearbook English spelling)
PROVINCES = {
    "เชียงราย": "Chiang Rai", "พะเยา": "Phayao", "ลำปาง": "Lampang", "ลำพูน": "Lamphun",
    "เชียงใหม่": "Chiang Mai", "แม่ฮ่องสอน": "Mae Hong Son", "ตาก": "Tak",
    "กำแพงเพชร": "Kamphaeng Phet", "สุโขทัย": "Sukhothai", "แพร่": "Phrae", "น่าน": "Nan",
    "อุตรดิตถ์": "Uttaradit", "พิษณุโลก": "Phitsanulok", "พิจิตร": "Phichit",
    "นครสวรรค์": "Nakhon Sawan", "อุทัยธานี": "Uthai Thani", "เพชรบูรณ์": "Phetchabun",
    "เลย": "Loei", "หนองบัวลำภู": "Nong Bua Lam Phu", "อุดรธานี": "Udon Thani",
    "หนองคาย": "Nong Khai", "บึงกาฬ": "Bueng Kan", "สกลนคร": "Sakon Nakhon",
    "นครพนม": "Nakhon Phanom", "มุกดาหาร": "Mukdahan", "ยโสธร": "Yasothon",
    "อำนาจเจริญ": "Amnat Charoen", "อุบลราชธานี": "Ubon Ratchathani", "ศรีสะเกษ": "Si Sa Ket",
    "สุรินทร์": "Surin", "บุรีรัมย์": "Buri Ram", "มหาสารคาม": "Maha Sarakham",
    "ร้อยเอ็ด": "Roi Et", "กาฬสินธุ์": "Kalasin", "ขอนแก่น": "Khon Kaen", "ชัยภูมิ": "Chaiyaphum",
    "นครราชสีมา": "Nakhon Ratchasima",
    "สระบุรี": "Saraburi", "ลพบุรี": "Lop Buri", "สิงห์บุรี": "Sing Buri", "ชัยนาท": "Chai Nat",
    "สุพรรณบุรี": "Suphan Buri", "อ่างทอง": "Ang Thong",
    "พระนครศรีอยุธยา": "Phra Nakhon Si Ayutthaya", "นนทบุรี": "Nonthaburi",
    "กรุงเทพมหานคร": "Bangkok", "ปทุมธานี": "Pathum Thani", "นครนายก": "Nakhon Nayok",
    "ปราจีนบุรี": "Prachin Buri", "ฉะเชิงเทรา": "Chachoengsao", "สระแก้ว": "Sa Kaeo",
    "จันทบุรี": "Chanthaburi", "ตราด": "Trat", "ระยอง": "Rayong", "ชลบุรี": "Chon Buri",
    "สมุทรปราการ": "Samut Prakan", "สมุทรสาคร": "Samut Sakhon", "นครปฐม": "Nakhon Pathom",
    "กาญจนบุรี": "Kanchanaburi", "ราชบุรี": "Ratchaburi", "สมุทรสงคราม": "Samut Songkhram",
    "เพชรบุรี": "Phetchaburi", "ประจวบคีรีขันธ์": "Prachuap Khiri Khan",
    "ชุมพร": "Chumphon", "ระนอง": "Ranong", "สุราษฎร์ธานี": "Surat Thani", "พังงา": "Phangnga",
    "ภูเก็ต": "Phuket", "กระบี่": "Krabi", "ตรัง": "Trang", "นครศรีธรรมราช": "Nakhon Si Thammarat",
    "พัทลุง": "Phatthalung", "สงขลา": "Songkhla", "สตูล": "Satun", "ปัตตานี": "Pattani",
    "ยะลา": "Yala", "นราธิวาส": "Narathiwat",
}

NON_PROVINCE_HINTS = ["ประเทศ", "ภาค", "ชลประทาน", "ข้าวเจ้า", "ข้าวเหนียว", "ปทุมธานี 1",
                      "หมายเหตุ", "ที่มา", "อื่น"]
REGION_EXACT = {"เหนือ", "กลาง", "ใต้", "ตะวันออกเฉียงเหนือ", "ตะวนัออกเฉียงเหนือ"}


def _norm(s):
    s = re.sub(r"\(cid:\d+\)", "", str(s))
    s = unicodedata.normalize("NFC", s)
    # sara am (U+0E33) appears decomposed as nikhahit+aa in either order, or doubled with aa
    s = s.replace("ํา", "ำ").replace("าํ", "ำ").replace("ำา", "ำ")
    s = re.sub(r"[^฀-๿]", "", s)  # keep Thai letters only
    return s


_CANON = {_norm(k): k for k in PROVINCES}
# abbreviations used in some OAE tables
ALIASES = {"อยุธยา": "พระนครศรีอยุธยา", "กรุงเทพฯ": "กรุงเทพมหานคร", "กรุงเทพ": "กรุงเทพมหานคร",
           "กทม": "กรุงเทพมหานคร", "ลาปาง": "ลำปาง", "ลาพูน": "ลำพูน", "กาแพงเพชร": "กำแพงเพชร",
           "อานาจเจริญ": "อำนาจเจริญ", "หนองบัวลาภู": "หนองบัวลำภู", "บีงกาฬ": "บึงกาฬ"}
_CANON.update({_norm(k): v for k, v in ALIASES.items()})


def match_province(raw):
    """Return canonical Thai province name for an extracted (possibly scrambled) Thai string."""
    n = _norm(raw)
    if not n or n in {_norm(r) for r in REGION_EXACT}:
        return None
    if n in _CANON:
        return _CANON[n]
    # PDF text extraction scrambles Thai vowel/tone ordering: compare sorted character multisets
    key = "".join(sorted(n))
    scores = {}
    for cn, orig in _CANON.items():
        s = SequenceMatcher(None, key, "".join(sorted(cn))).ratio()
        scores[orig] = max(scores.get(orig, 0.0), s)
    ranked = sorted(scores.items(), key=lambda kv: -kv[1])
    (best, best_s), (_, second) = ranked[0], ranked[1]
    if best_s >= 0.85 and best_s - second >= 0.08:
        return best
    return None


_EN = {re.sub(r"[^a-z]", "", v.lower()): k for k, v in PROVINCES.items()}
_EN.update({"phangnga": "พังงา", "buriram": "บุรีรัมย์", "sisaket": "ศรีสะเกษ", "lopburi": "ลพบุรี",
            "singburi": "สิงห์บุรี", "chainat": "ชัยนาท", "suphanburi": "สุพรรณบุรี", "chonburi": "ชลบุรี",
            "prachinburi": "ปราจีนบุรี", "bangkokmetropolis": "กรุงเทพมหานคร", "ayutthaya": "พระนครศรีอยุธยา",
            "nongbualamphu": "หนองบัวลำภู", "bungkan": "บึงกาฬ", "buengkan": "บึงกาฬ", "beungkan": "บึงกาฬ", "chomphon": "ชุมพร"})


def match_english(label):
    key = re.sub(r"[^a-z]", "", str(label).lower())
    return _EN.get(key) if key else None


def is_province_row(label):
    lab = str(label)
    if any(h in lab for h in NON_PROVINCE_HINTS):
        return False
    return True


def to_num(tok):
    tok = tok.replace(",", "").strip()
    if tok in {"-", "–", ""}:
        return None
    return float(tok)


NUM_RE = re.compile(r"^-?[\d,\.]*\d[\d,\.]*$|^-$")  # needs >=1 digit; fragments may start with ","


def pdf_lines(page, x_tol=1.0, merge_gap=1.0):
    """Group words into lines; merge numeric fragments that touch (gap < merge_gap)."""
    words = page.extract_words(x_tolerance=x_tol, keep_blank_chars=False)
    # yearbook pages carry clipped text of the facing page at negative / out-of-page x: drop it
    words = [w for w in words if w["x0"] >= 0 and w["x1"] <= page.width + 1]
    # cluster words into lines by the vertical position of numbers/baselines (Thai diacritics shift 'top')
    words = sorted(words, key=lambda w: w["bottom"])
    groups = []
    for w in words:
        if groups and abs(w["bottom"] - groups[-1][-1]["bottom"]) < 3.5:
            groups[-1].append(w)
        else:
            groups.append([w])
    out = []
    for ws in groups:
        ws = sorted(ws, key=lambda w: w["x0"])
        toks = []
        for w in ws:
            t = w["text"]
            if toks and NUM_RE.match(t) and NUM_RE.match(toks[-1]["text"]) and t != "-" and toks[-1]["text"] != "-" \
                    and w["x0"] - toks[-1]["x1"] < merge_gap:
                toks[-1] = {"text": toks[-1]["text"] + t, "x0": toks[-1]["x0"], "x1": w["x1"]}
            else:
                toks.append({"text": t, "x0": w["x0"], "x1": w["x1"]})
        out.append(toks)
    return out


def parse_single_year_pdf(path, ncols=5):
    """OAE 'province' table: label | planted rai | harvested rai | production t | yield/planted kg | yield/harvested kg"""
    recs = []
    with pdfplumber.open(path) as pdf:
        for pi, page in enumerate(pdf.pages):
            for toks in pdf_lines(page):
                nums = [t for t in toks if NUM_RE.match(t["text"])]
                labs = [t["text"] for t in toks if not NUM_RE.match(t["text"])]
                if not labs:
                    continue
                label = " ".join(labs)
                if not is_province_row(label):
                    continue
                prov = match_province(label)
                if prov is None:
                    continue
                vals = [to_num(t["text"]) for t in nums]
                if len(vals) < ncols:
                    raise ValueError(f"{path.name} p{pi+1}: {label}: expected >={ncols} numbers, got {vals}")
                vals = vals[:ncols]
                recs.append(dict(province_thai=prov, raw_label=label, page=pi + 1,
                                 planted_rai=vals[0], harvested_rai=vals[1], production_t=vals[2],
                                 yield_planted_kgrai=vals[3], yield_harvested_kgrai=vals[4]))
    return recs


def parse_irrigation_pdf_totals(path):
    """OAE table 4 (by irrigation zone): take province total rows only (5 value columns + % column)."""
    return parse_single_year_pdf(path, ncols=5)


def parse_yearbook_table(path, pages, years):
    """Yearbook 3-year province table (12 numeric columns: planted x3, harvested x3, production x3, yield x3).
    pages are 1-based. Columns assigned by x-position of the CE-year header row."""
    recs = []
    with pdfplumber.open(path) as pdf:
        for pno in pages:
            page = pdf.pages[pno - 1]
            lines = pdf_lines(page, merge_gap=0.3)
            # locate header row of CE years (12 four-digit tokens 20xx)
            centers = None
            for toks in lines:
                yrs = [t for t in toks if re.fullmatch(r"20\d\d", t["text"])]
                if len(yrs) == 12:
                    centers = [(t["x0"] + t["x1"]) / 2 for t in yrs]
                    break
            if centers is None:
                raise ValueError(f"{path.name} p{pno}: CE year header row not found")
            for toks in lines:
                nums = [t for t in toks if NUM_RE.match(t["text"])]
                if len(nums) < 10:
                    continue
                th = " ".join(t["text"] for t in toks if not NUM_RE.match(t["text"]) and re.search(r"[฀-๿]", t["text"]))
                en = " ".join(t["text"] for t in toks if not NUM_RE.match(t["text"]) and re.fullmatch(r"[A-Za-z\.\-]+", t["text"]))
                if not match_english(en) and (not th or not is_province_row(th)):
                    continue
                prov = match_english(en) or match_province(th)
                if prov is None:
                    if en:
                        print(f"  unmatched yearbook row p{pno}: {th!r} / {en!r}", file=sys.stderr)
                    continue
                if en and match_english(en) and match_province(th) not in (None, prov):
                    print(f"  WARNING Thai/English mismatch p{pno}: {th!r} / {en!r}", file=sys.stderr)
                cols = [None] * 12
                for t in nums:
                    xc = (t["x0"] + t["x1"]) / 2
                    # numbers are right-aligned: use right edge for big numbers, centre for yields
                    j = min(range(12), key=lambda i: abs(centers[i] - xc))
                    if cols[j] is not None:
                        raise ValueError(f"{path.name} p{pno}: {th}: column clash {t['text']}")
                    cols[j] = to_num(t["text"])
                for k, y in enumerate(years):
                    recs.append(dict(province_thai=prov, raw_label=th, english_label=en, page=pno, year_label=y,
                                     planted_rai=cols[k], harvested_rai=cols[3 + k], production_t=cols[6 + k],
                                     yield_planted_kgrai=None, yield_harvested_kgrai=cols[9 + k]))
    return recs


def parse_old_xls(path, sheet, year_labels, layout):
    """OAE Prcai xls (2005-2007 era): 2-year comparison tables.
    layout 'full': planted(y1,y2,%), harvested(y1,y2,%), production(y1,y2,%), yield planted/harvested per year."""
    df = pd.read_excel(path, sheet_name=sheet, header=None)
    recs = []
    for ri, row in df.iterrows():
        label = row.iloc[0]
        if not isinstance(label, str) or not is_province_row(label):
            continue
        prov = match_province(label)
        if prov is None:
            continue
        for k, y in enumerate(year_labels):
            recs.append(dict(province_thai=prov, raw_label=label.strip(), page=f"row {ri+1}", year_label=y,
                             planted_rai=_f(row.iloc[1 + k]), harvested_rai=_f(row.iloc[4 + k]),
                             production_t=_f(row.iloc[7 + k]),
                             yield_planted_kgrai=_f(row.iloc[10 + 2 * k]),
                             yield_harvested_kgrai=_f(row.iloc[11 + 2 * k])))
    return recs


def _f(v):
    try:
        if pd.isna(v):
            return None
        return float(v)
    except (TypeError, ValueError):
        return None


# --------------------------------------------------------------------------------------------
# Source registry. priority: lower number wins when several sources give the same province/year/season.
P = RAW / "oae_prcai_pdf"
F = RAW / "oae_fieldcrop_pdf"
Y = RAW / "oae_yearbook"
O = RAW / "oae_old"

SINGLE = [  # (season, BE label, file, source_id, label text)
    ("wet", 2551, F / "majorrice_1-51-52.pdf", "OAE_PROV_PDF", "ข้าวนาปี ปี 2551 ณ ความชื้น 15%"),
    ("wet", 2552, P / "major rice 52.pdf", "OAE_PROV_PDF", "ข้าวนาปี ปี 2552"),
    ("wet", 2553, P / "major rice 53.pdf", "OAE_PROV_PDF", "ข้าวนาปี ปี 2553"),
    ("wet", 2554, P / "major rice 54 province.pdf", "OAE_PROV_PDF", "ข้าวนาปี ปี 2554"),
    ("wet", 2555, P / "major rice 55 province.pdf", "OAE_PROV_PDF", "ข้าวนาปี ปี 2555"),
    ("wet", 2556, P / "major rice 56 province.pdf", "OAE_PROV_PDF", "ข้าวนาปี ปี 2556"),
    ("wet", 2557, P / "major rice 57 province.pdf", "OAE_PROV_PDF", "ข้าวนาปี ปี 2557"),
    ("wet", 2558, P / "major rice 58 province.pdf", "OAE_PROV_PDF", "ข้าวนาปี ปี 2558"),
    ("wet", 2559, P / "major rice 59 province.pdf", "OAE_PROV_PDF", "ข้าวนาปี ปี 2559"),
    ("wet", 2560, P / "major rice 60 province.pdf", "OAE_PROV_PDF", "ข้าวนาปี ปี 2560"),
    ("wet", 2561, P / "major rice 61 province(1).pdf", "OAE_PROV_PDF", "ข้าวนาปี ปี 2561"),
    ("wet", 2562, P / "major rice 62.pdf", "OAE_PROV_PDF", "ข้าวนาปี ปีเพาะปลูก 2562/63"),
    ("wet", 2563, P / "major rice 63 province.pdf", "OAE_PROV_PDF", "ข้าวนาปี ปีเพาะปลูก 2563/64"),
    ("wet", 2564, P / "major rice 64 province.pdf", "OAE_PROV_PDF", "ข้าวนาปี ปีเพาะปลูก 2564/65"),
    ("wet", 2565, P / "major rice 65(1).pdf", "OAE_PROV_PDF", "ข้าวนาปี ปีเพาะปลูก 2565/66"),
    ("dry", 2551, F / "secondrice_1-51.pdf", "OAE_PROV_PDF", "ข้าวนาปรัง ปี 2551"),
    ("dry", 2552, P / "second rice 52 province.pdf", "OAE_PROV_PDF", "ข้าวนาปรัง ปี 2552"),
    ("dry", 2553, P / "second rice 53 province.pdf", "OAE_PROV_PDF", "ข้าวนาปรัง ปี 2553"),
    ("dry", 2554, P / "second rice 54 province.pdf", "OAE_PROV_PDF", "ข้าวนาปรัง ปี 2554"),
    ("dry", 2555, P / "second rice 55 province.pdf", "OAE_PROV_PDF", "ข้าวนาปรัง ปี 2555"),
    ("dry", 2556, F / "secondrice_4-56.pdf", "OAE_PROV_PDF", "ข้าวนาปรัง ปี 2556 (ตารางที่ 4, province total rows)"),
    ("dry", 2557, P / "second rice 57province.pdf", "OAE_PROV_PDF", "ข้าวนาปรัง ปี 2557"),
    ("dry", 2558, P / "second rice 58 province.pdf", "OAE_PROV_PDF", "ข้าวนาปรัง ปี 2558"),
    ("dry", 2559, P / "second rice 59province.pdf", "OAE_PROV_PDF", "ข้าวนาปรัง ปี 2559"),
    ("dry", 2560, P / "second rice 60 province(2).pdf", "OAE_PROV_PDF", "ข้าวนาปรัง ปี 2560"),
    ("dry", 2561, P / "secondrice61.pdf", "OAE_PROV_PDF", "ข้าวนาปรัง ปี 2561"),
    ("dry", 2562, P / "second rice 62 province 30-1-63.pdf", "OAE_PROV_PDF", "ข้าวนาปรัง ปี 2562"),
    ("dry", 2563, P / "second rice 63 province(1).pdf", "OAE_PROV_PDF", "ข้าวนาปรัง ปี 2563"),
    ("dry", 2564, P / "ข้าวนาปรัง 64.pdf", "OAE_PROV_PDF", "ข้าวนาปรัง ปี 2564"),
]

YEARBOOKS = [  # (season, file, pages(1-based), year labels as printed, source_id, priority, table)
    ("wet", Y / "yearbook2567.pdf", [33, 34, 35], ["2565", "2566", "2567f"], "OAE_YEARBOOK_2567", 1, "Table 1.3"),
    ("dry", Y / "yearbook2567.pdf", [46, 47, 48], ["2566", "2567P", "2568f"], "OAE_YEARBOOK_2567", 1, "Table 1.6"),
    ("wet", Y / "statistic2566.pdf", [35, 36, 37], ["2564", "2565", "2566f"], "OAE_YEARBOOK_2566", 2, "Table 1.3"),
    ("wet", Y / "yearbook50.pdf", [26, 27, 28], ["2548", "2549", "2550"], "OAE_YEARBOOK_2550", 1, "Table 4"),
    ("dry", Y / "yearbook50.pdf", [30, 31, 32], ["2549", "2550", "2551"], "OAE_YEARBOOK_2550", 1, "Table 6"),
    ("dry", Y / "statistic2566.pdf", [48, 49], ["2565", "2566P", "2567f"], "OAE_YEARBOOK_2566", 2, "Table 1.6"),
]

OLDXLS = [  # (season, file, sheet, year labels, source_id, priority)
    ("wet", O / "Majorrice05.xls", "ข้าวนาปี", ["2547", "2548"], "OAE_PRCAI_XLS_2006", 2),
    ("dry", O / "second_rice.xls", "ข้าวนาปรัง", ["2548", "2549"], "OAE_PRCAI_XLS_2007", 2),
    ("dry", O / "Second rice05.xls", "ข้าวนาปรัง", ["2547", "2548"], "OAE_PRCAI_XLS_2006", 3),
]


def status_of(label):
    if label.endswith("f"):
        return "forecast"
    if label.endswith("P"):
        return "preliminary"
    return "final"


def be_to_year(be, season):
    return be - 543 if season == "wet" else be - 544


def main():
    rows = []

    def add(rec, season, be, src_id, srcfile, tref, season_src, status, prio):
        rows.append(dict(
            country="Thailand", province_source=PROVINCES[rec["province_thai"]], province_thai=rec["province_thai"],
            year=be_to_year(be, season), year_source_be=be, season=season, season_source=season_src,
            planted_rai=rec["planted_rai"], harvested_rai=rec["harvested_rai"], production_t=rec["production_t"],
            yield_planted_kgrai=rec["yield_planted_kgrai"], yield_harvested_kgrai=rec["yield_harvested_kgrai"],
            status=status, source_id=src_id, source_file=str(srcfile.relative_to(RAW)), table_ref=tref, _prio=prio))

    for season, be, f, sid, lab in SINGLE:
        recs = parse_single_year_pdf(f)
        for r in recs:
            ssrc = ("ข้าวนาปี (major rice) " if season == "wet" else "ข้าวนาปรัง (second rice) ") + lab
            add(r, season, be, sid, f, f"page {r['page']}, row '{r['province_thai']}'", ssrc, "final", 0)
        print(f"{f.name}: {len(recs)} provinces", file=sys.stderr)

    for season, f, pages, labels, sid, prio, tab in YEARBOOKS:
        recs = parse_yearbook_table(f, pages, labels)
        for r in recs:
            lab = r["year_label"]
            be = int(lab[:4])
            ssrc = ("ข้าวนาปี (Major Rice)" if season == "wet" else "ข้าวนาปรัง (Second Rice)") + f" ปี {lab}"
            add(r, season, be, sid, f, f"{tab}, page {r['page']}, column {lab}, row '{r['province_thai']}' / {r['english_label']}",
                ssrc, status_of(lab), prio)
        print(f"{f.name} {season}: {len(recs)} recs", file=sys.stderr)

    for season, f, sheet, labels, sid, prio in OLDXLS:
        recs = parse_old_xls(f, sheet, labels, "full")
        for r in recs:
            be = int(r["year_label"])
            ssrc = ("ข้าวนาปี (major rice)" if season == "wet" else "ข้าวนาปรัง (second rice)") + f" ปี {be}"
            add(r, season, be, sid, f, f"sheet '{sheet}', {r['page']}, column {be}", ssrc, "final", prio)
        print(f"{f.name}: {len(recs)} recs", file=sys.stderr)

    df = pd.DataFrame(rows)
    df.to_csv(OUT.with_name("thailand_rice_province_allsources.csv"), index=False)

    # forecasts are not observations -> drop; then keep one row per province/year/season by priority
    df = df[df["status"] != "forecast"].copy()
    df = df.sort_values(["season", "year", "province_source", "_prio"])
    dup = df.duplicated(["season", "year", "province_source"], keep="first")
    df = df[~dup].copy()

    df["planted_area_ha"] = df["planted_rai"] * RAI_HA
    df["harvested_area_ha"] = df["harvested_rai"] * RAI_HA
    df["yield_t_ha"] = df["yield_harvested_kgrai"] * KGRAI_THA
    df["yield_basis"] = "harvested"
    m = df["yield_t_ha"].isna() & df["yield_planted_kgrai"].notna()
    # yearbook tables print only yield per planted area -> keep the reported value, flagged as planted basis
    df.loc[m, "yield_t_ha"] = df.loc[m, "yield_planted_kgrai"] * KGRAI_THA
    df.loc[m, "yield_basis"] = "planted"
    df["yield_planted_t_ha"] = df["yield_planted_kgrai"] * KGRAI_THA

    cols = ["country", "province_source", "year", "season", "season_source", "planted_area_ha", "harvested_area_ha",
            "production_t", "yield_t_ha", "yield_basis", "source_id", "source_file", "table_ref",
            "province_thai", "year_source_be", "status", "yield_planted_t_ha",
            "planted_rai", "harvested_rai", "yield_planted_kgrai", "yield_harvested_kgrai"]
    df = df[cols].sort_values(["season", "year", "province_source"])
    for c in ["planted_area_ha", "harvested_area_ha"]:
        df[c] = df[c].round(2)
    for c in ["yield_t_ha", "yield_planted_t_ha"]:
        df[c] = df[c].round(5)
    df.to_csv(OUT, index=False)
    print(f"wrote {len(df)} rows to {OUT}", file=sys.stderr)

    irrigation_main(cols)


# --------------------------------------------------------------------------------------------
# Irrigation-zone tables (OAE "จำแนกตามเขตชลประทาน"): for each province a total row followed by
# "ในเขตชลประทาน" (inside irrigation zone) and "นอกเขตชลประทาน" (outside irrigation zone) rows.
# Columns: planted rai, harvested rai, production t, yield/planted kg, yield/harvested kg, % of planted area.
OUT_IRR = OUT.with_name("thailand_rice_province_irrigation_zone.csv")

IRRIG = [  # (season, BE label, file, label text)
    ("wet", 2552, F / "majorrice_4-52-53.pdf", "ปีเพาะปลูก 2552/53"),
    ("wet", 2553, F / "majorrice_4-53-54.pdf", "ปีเพาะปลูก 2553/54"),
    ("wet", 2554, F / "majorrice_4-54-55.pdf", "ปีเพาะปลูก 2554/55"),
    ("wet", 2555, F / "majorrice_3-55-56.pdf", "ปีเพาะปลูก 2555/56"),
    ("wet", 2556, F / "majorrice_4-56-57.pdf", "ปีเพาะปลูก 2556/57"),
    ("wet", 2557, F / "majorrice_4-57-58.pdf", "ปีเพาะปลูก 2557/58"),
    ("wet", 2558, F / "majorrice_4-58-59.pdf", "ปีเพาะปลูก 2558/59"),
    ("wet", 2560, P / "การชลประทานข้าวนาปี 60.pdf", "ปีเพาะปลูก 2560/61"),
    ("dry", 2552, F / "secondrice_4-52.pdf", "ปี 2552"),
    ("dry", 2553, F / "secondrice_4-53.pdf", "ปี 2553"),
    ("dry", 2554, F / "secondrice_4-54.pdf", "ปี 2554"),
    ("dry", 2555, F / "secondrice_4-55.pdf", "ปี 2555"),
    ("dry", 2556, F / "secondrice_4-56.pdf", "ปี 2556"),
    ("dry", 2557, F / "secondrice_4-57.pdf", "ปี 2557"),
    ("dry", 2558, F / "secondrice_4-58.pdf", "ปี 2558"),
    ("dry", 2559, F / "secondrice_4-59.pdf", "ปี 2559"),
    ("dry", 2560, P / "irrigation second rice 60.pdf", "ปี 2560"),
]


def zone_of(label):
    n = _norm(label)
    if "ชลประทาน" not in n:
        return None
    if n.startswith("นอก"):
        return "outside"
    if n.startswith("ใน"):
        return "inside"
    return None


def parse_irrigation_zone_pdf(path):
    recs, current = [], None
    with pdfplumber.open(path) as pdf:
        for pi, page in enumerate(pdf.pages):
            for toks in pdf_lines(page):
                nums = [t for t in toks if NUM_RE.match(t["text"])]
                labs = [t["text"] for t in toks if not NUM_RE.match(t["text"])]
                if not labs or len(nums) < 5:
                    continue
                label = " ".join(labs)
                z = zone_of(label)
                if z is None:
                    prov = match_province(label) if is_province_row(label) else None
                    current = prov  # region / national rows reset the current province
                    if prov is None:
                        continue
                    z = "total"
                elif current is None:
                    continue  # zone rows of national / regional totals
                vals = [to_num(t["text"]) for t in nums]
                recs.append(dict(province_thai=current, zone=z, raw_label=label, page=pi + 1,
                                 planted_rai=vals[0], harvested_rai=vals[1], production_t=vals[2],
                                 yield_planted_kgrai=vals[3], yield_harvested_kgrai=vals[4],
                                 share_of_planted_pct=vals[5] if len(vals) > 5 else None))
    return recs


def irrigation_main(cols):
    rows = []
    for season, be, f, lab in IRRIG:
        recs = parse_irrigation_zone_pdf(f)
        ssrc = ("ข้าวนาปี (major rice) " if season == "wet" else "ข้าวนาปรัง (second rice) ") + lab + \
            " จำแนกตามเขตชลประทาน ณ ความชื้น 15%"
        for r in recs:
            rows.append(dict(
                country="Thailand", province_source=PROVINCES[r["province_thai"]], province_thai=r["province_thai"],
                year=be_to_year(be, season), year_source_be=be, season=season, season_source=ssrc,
                zone=r["zone"], planted_rai=r["planted_rai"], harvested_rai=r["harvested_rai"],
                production_t=r["production_t"], yield_planted_kgrai=r["yield_planted_kgrai"],
                yield_harvested_kgrai=r["yield_harvested_kgrai"], share_of_planted_pct=r["share_of_planted_pct"],
                status="final", source_id="OAE_IRRIG_ZONE_PDF", source_file=str(f.relative_to(RAW)),
                table_ref=f"page {r['page']}, province '{r['province_thai']}', row '{r['zone']}'"))
        print(f"{f.name}: {len(recs)} zone/total rows", file=sys.stderr)
    df = pd.DataFrame(rows)
    df["planted_area_ha"] = (df["planted_rai"] * RAI_HA).round(2)
    df["harvested_area_ha"] = (df["harvested_rai"] * RAI_HA).round(2)
    df["yield_t_ha"] = (df["yield_harvested_kgrai"] * KGRAI_THA).round(5)
    df["yield_basis"] = "harvested"
    df["yield_planted_t_ha"] = (df["yield_planted_kgrai"] * KGRAI_THA).round(5)
    df = df[cols[:3] + ["zone"] + cols[3:] + ["share_of_planted_pct"]]
    df.to_csv(OUT_IRR, index=False)
    print(f"wrote {len(df)} rows to {OUT_IRR}", file=sys.stderr)


if __name__ == "__main__":
    main()
