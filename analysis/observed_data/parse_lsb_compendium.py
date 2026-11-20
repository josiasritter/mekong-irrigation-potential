"""Parse province x year rice tables (pages with 90-deg rotated text) of the LSB
'Statistical Yearbook 1975-2005' (YEARBOOK 1975 - 2005.pdf, Tables 35-40).

Each digit cluster is assigned to the year column whose header label centre is nearest
(along the reading direction). Output: long CSV (table, page, province_code, province, year, value).
Usage: python -I parse_lsb_compendium.py <pdf> <out_csv>
"""
import sys, re, csv
import pdfplumber

PAGES = {50: ("35", "Season Rice Area", "wet", "harvested_area_ha"),
         51: ("36", "Season Rice Production", "wet", "production_t"),
         53: ("37", "Irrigated Rice Area", "dry", "harvested_area_ha"),
         54: ("38", "Irrigated Rice Production", "dry", "production_t"),
         55: ("39", "Harvested Area of Upland Rice", "upland", "harvested_area_ha"),
         56: ("40", "Upland Rice Production", "upland", "production_t")}

def line_groups(page, tol=2.0):
    chars = sorted([c for c in page.chars if not c["upright"]], key=lambda c: c["x0"])
    groups = []
    for c in chars:
        if groups and abs(c["x0"] - groups[-1][0]) <= tol:
            groups[-1][1].append(c)
        else:
            groups.append([c["x0"], [c]])
    res = []
    for x, cs in groups:
        cs.sort(key=lambda c: -c["bottom"])
        res.append((x, [(page.height - c["bottom"], page.height - c["top"], c["text"], c["size"]) for c in cs]))
    return res

def clusters(cs):
    out = []
    for p0, p1, t, s in cs:
        if not t.strip():
            continue
        if out and p0 - out[-1][1] <= s * 0.25:
            out[-1][1] = p1; out[-1][2] += t
        else:
            out.append([p0, p1, t])
    return out

def main(pdf_path, out_csv):
    rows = []
    with pdfplumber.open(pdf_path) as pdf:
        for pn, (tno, title, season, var) in PAGES.items():
            lg = line_groups(pdf.pages[pn - 1])
            text = ["".join(t for *_, t, _ in cs) for _, cs in lg]
            hi = next(i for i, t in enumerate(text) if re.fullmatch(r"(19|20)\d\d(\s*(19|20)\d\d){5,}", t.replace(" ", " ").strip()) or t.replace(" ", "").startswith("19761980"))
            years = [(c[0] + c[1]) / 2 for c in clusters(lg[hi][1])]
            ylab = [int(c[2]) for c in clusters(lg[hi][1])]
            yends = [c[1] for c in clusters(lg[hi][1])]
            assert len(ylab) == 14, ylab
            # each label line ("NN <lao> <English>" or "TOTAL") is preceded by its values line
            for i in range(hi + 1, len(lg)):
                lab = text[i]
                m = re.match(r"\s*(\d\d)\s*\S.*[A-Za-z]{3,}", lab)
                is_total = "TOTAL" in lab
                if not (m or is_total):
                    continue
                # merge digit clusters into numbers: thousands groups follow with a small gap
                nums = []
                for c in clusters(lg[i - 1][1]):
                    if (nums and re.fullmatch(r"\d{3}", c[2]) and re.fullmatch(r"[\d ]+", nums[-1][2])
                            and c[0] - nums[-1][1] <= 3.5):
                        nums[-1][1] = c[1]; nums[-1][2] += " " + c[2]
                    else:
                        nums.append(list(c))
                vals = {}
                if len(nums) == len(ylab):
                    for k, c in enumerate(nums):
                        vals[k] = [c[2]]
                else:
                    print("WARN page", pn, "line", lab, "->", len(nums), "tokens; using nearest right edge")
                    for c in nums:
                        k = min(range(len(yends)), key=lambda j: abs(yends[j] - c[1]))
                        vals.setdefault(k, []).append(c[2])
                code = "00" if is_total else m.group(1)
                name = "TOTAL" if is_total else re.sub(r"[^A-Za-z .]", "", lab).strip()
                for k, parts in vals.items():
                    raw = "".join(parts).replace(" ", "").replace("\u00a0", "")
                    rows.append(dict(page=pn, table=tno, title=title, season=season, variable=var,
                                     province_code=code, province=name, year=ylab[k], raw="|".join(parts),
                                     value="" if re.fullmatch(r"[-…\.]+", raw) else raw))
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    # sum check: provinces vs TOTAL
    from collections import defaultdict
    s = defaultdict(int); tot = {}
    for r in rows:
        if not r["value"] or not r["value"].isdigit():
            continue
        key = (r["table"], r["year"])
        if r["province_code"] == "00": tot[key] = int(r["value"])
        else: s[key] += int(r["value"])
    for key in sorted(tot):
        d = s[key] - tot[key]
        print(key, "sum", s[key], "total", tot[key], "diff", d, "" if abs(d) <= 5 else "  <-- CHECK")
    bad = [r for r in rows if r["value"] and not r["value"].isdigit()]
    print("non-numeric values:", bad[:10])

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
