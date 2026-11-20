"""Parse province rice tables (season = wet, irrigated = dry, upland; harvested area and
production for the previous and the current year) from LSB Statistical Yearbooks 2001-2009.

Layouts differ between editions (values on the label line, above it, or split over two
lines; thousands separated by commas or thin spaces), so values are located geometrically:
  * row   = province label (English name) whose vertical centre is nearest to the number,
  * column = year header (prev, cur, prev, cur) whose right edge is nearest to the number's
             right edge (numbers are right-aligned); tokens > TOL pt away (e.g. % change) are ignored.
Province sums are checked against the TOTAL row.
Usage: python -I parse_lsb_yearbooks.py <yearbook_dir> <out_csv>
"""
import sys, re, csv, os
from collections import defaultdict
import pdfplumber

BOOKS = {
    "YEARBOOK_2001.pdf": (2001, {38: ("wet", "Table 23 Season rice"), 39: ("dry", "Table 24 Irrigated rice"), 40: ("upland", "Table 25 Upland rice")}),
    "YEARBOOK_2002.pdf": (2002, {40: ("wet", "Table 24 Season rice"), 41: ("dry", "Table 25 Irrigated rice"), 42: ("upland", "Table 26 Upland rice")}),
    "YEARBOOK_2003.pdf": (2003, {39: ("wet", "Season rice"), 41: ("dry", "Irrigated rice"), 43: ("upland", "Upland rice")}),
    "YEARBOOK_2006.pdf": (2006, {49: ("wet", "Table 30 Season Rice"), 50: ("dry", "Table 31 Irrigated Rice"), 51: ("upland", "Table 32 Upland Rice")}),
    "YEARBOOK_2007.pdf": (2007, {49: ("wet", "Season Rice"), 50: ("dry", "Irrigated Rice"), 51: ("upland", "Upland Rice")}),
    "YEARBOOK_2008.pdf": (2008, {43: ("wet", "Table 30 Season Rice"), 44: ("dry", "Table 31 Irrigated Rice"), 45: ("upland", "Table 32 Upland Rice")}),
    "YEARBOOK_2009.pdf": (2009, {46: ("wet", "Table 29 Season Rice"), 47: ("dry", "Irrigated Rice"), 48: ("upland", "Upland Rice")}),
}
FIRST = {"Phongsaly": "Phongsaly", "Luangnamtha": "Luangnamtha", "Oudomxay": "Oudomxay", "Bokeo": "Bokeo",
         "Luangprabang": "Luangprabang", "Huaphanh": "Huaphanh", "Houaphanh": "Huaphanh",
         "Xayabury": "Xayabury", "Xayaboury": "Xayabury", "Xiengkhuang": "Xiengkhuang", "Xiengkhouang": "Xiengkhuang",
         "Borikhamxay": "Borikhamxay", "Bolikhamxay": "Borikhamxay", "Khammuane": "Khammuane", "Khammouane": "Khammuane",
         "Savannakhet": "Savannakhet", "Saravane": "Saravane", "Sekong": "Sekong", "Champasack": "Champasack",
         "Champasak": "Champasack", "Attapeu": "Attapeu", "Xaysomboun": "Xaysomboun", "Xaysomboon": "Xaysomboun",
         "Total": "TOTAL", "TOTAL": "TOTAL"}
TOL = 20.0

def label_words(words):
    labs = []
    for i, w in enumerate(words):
        t = w["text"]
        nxt = words[i + 1]["text"] if i + 1 < len(words) else ""
        name = None
        if t.startswith("Vientiane"):
            name = "Vientiane Capital" if re.match(r"(Mun|Cap)", nxt) else "Vientiane"
        else:
            for k, v in FIRST.items():
                if t.startswith(k) or (k.startswith("Xaysomb") and k in t):
                    name = v
        if name:
            labs.append((name, w))
    return labs

def merge_numbers(words):
    """merge thin-space separated thousands groups on the same line"""
    nums = []
    for w in sorted(words, key=lambda w: (round(w["top"]), w["x0"])):
        t = w["text"]
        if not re.fullmatch(r"-?[\d,]+(\.\d+)?|[-_…]+", t):
            continue
        if (nums and re.fullmatch(r"\d{3}", t) and re.fullmatch(r"\d{1,3}( \d{3})*", nums[-1]["text"])
                and abs(w["top"] - nums[-1]["top"]) < 2 and 0 <= w["x0"] - nums[-1]["x1"] < 5):
            nums[-1] = dict(nums[-1], text=nums[-1]["text"] + " " + t, x1=w["x1"])
        else:
            nums.append(dict(text=t, x0=w["x0"], x1=w["x1"], top=w["top"], bottom=w["bottom"]))
    return nums

def year_edges(words):
    yw = sorted([w for w in words if re.match(r"(19|20)\d\d", w["text"])], key=lambda w: w["top"])
    groups = []
    for w in yw:
        if groups and abs(w["top"] - groups[-1][0]) < 4:
            groups[-1][1].append(w)
        else:
            groups.append([w["top"], [w]])
    for top, ws in groups:
        ws = sorted(ws, key=lambda w: w["x0"])
        if len(ws) == 4:
            dw = min((w["x1"] - w["x0"]) / len(w["text"]) for w in ws if re.fullmatch(r"\d{4}", w["text"]))
            return [w["x0"] + 4 * dw for w in ws], [int(w["text"][:4]) for w in ws], top
    raise ValueError("no year header: " + str([[w["text"] for w in g[1]] for g in groups]))

def main(d, out_csv):
    rows, warns = [], []
    for fn, (ed, pages) in BOOKS.items():
        with pdfplumber.open(os.path.join(d, fn)) as pdf:
            for pn, (season, label) in pages.items():
                words = pdf.pages[pn - 1].extract_words(x_tolerance=1.5)
                edges, yrs, htop = year_edges(words)
                assert yrs == [ed - 1, ed, ed - 1, ed], (fn, pn, yrs)
                src = min([w["top"] for w in words if w["text"].startswith("Source")] or [1e9])
                labs = [(n, w) for n, w in label_words(words) if htop < w["top"] < src]
                lx = sorted(w["x0"] for _, w in labs)[len(labs) // 2]
                labs = [(n, w) for n, w in labs if abs(w["x0"] - lx) < 40]
                lc = [((w["top"] + w["bottom"]) / 2) for _, w in labs]
                vals = defaultdict(list)
                for t in merge_numbers([w for w in words if htop + 5 < w["top"] < src and w["x0"] > lx + 20]):
                    yc = (t["top"] + t["bottom"]) / 2
                    r = min(range(len(labs)), key=lambda j: abs(lc[j] - yc))
                    if abs(lc[r] - yc) > 14:
                        continue
                    c = min(range(4), key=lambda j: abs(edges[j] - t["x1"]))
                    if abs(edges[c] - t["x1"]) > TOL or re.fullmatch(r"-?\d+\.\d+", t["text"]):
                        continue
                    vals[(r, c)].append(t["text"])
                for r, (name, w) in enumerate(labs):
                    for c, (yr, var) in enumerate([(ed - 1, "harvested_area_ha"), (ed, "harvested_area_ha"),
                                                   (ed - 1, "production_t"), (ed, "production_t")]):
                        v = vals.get((r, c), [])
                        if len(v) > 1:
                            warns.append((fn, pn, name, yr, var, v))
                        raw = v[0] if v else ""
                        val = raw.replace(",", "").replace(" ", "")
                        if re.fullmatch(r"[-_…]+", val):
                            val = ""
                        if not v:
                            warns.append((fn, pn, name, yr, var, "MISSING"))
                        rows.append(dict(source_file=fn, edition=ed, page=pn, table=label, season=season,
                                         province=name, year=yr, variable=var, raw=raw, value=val))
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    for x in warns:
        print("WARN", x)
    s = defaultdict(int); tot = {}; n = defaultdict(int)
    for r in rows:
        k = (r["source_file"], r["season"], r["year"], r["variable"])
        if not r["value"]:
            continue
        if r["province"] == "TOTAL": tot[k] = int(r["value"])
        else: s[k] += int(r["value"]); n[k] += 1
    for k in sorted(set(tot) | set(s)):
        d_ = s[k] - tot.get(k, 0)
        print(k, "n", n[k], "sum", s[k], "total", tot.get(k), "" if abs(d_) <= 5 else "<-- CHECK")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
