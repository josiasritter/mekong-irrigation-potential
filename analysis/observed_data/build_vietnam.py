"""Build tidy Viet Nam province x crop-year x season rice table from NSO/GSO PX-Web PX files
(English versions, E06.16-E06.24).

Season mapping (GSO labels every crop with its calendar year of harvest):
  E06.16-18 'spring rice'  = lua dong xuan (winter-spring), sown Nov-Jan, harvested Mar-May of year t
                              -> season 'dry', crop year t-1 (it follows the main/wet season of year t-1)
  E06.19-21 'autumn rice'  = lua he thu va thu dong (summer-autumn + autumn-winter), harvested year t
                              -> season 'summer_autumn', crop year t
  E06.22-24 'winter rice'  = lua mua (main/rainy season), harvested Sep-Dec of year t
                              -> season 'wet', crop year t
Units: thousand ha -> ha; thousand t -> t; quintal/ha -> t/ha (/10). GSO area = planted (sown)
area; GSO yield ('nang suat gieo trong') is per sown area.
Usage: python -I build_vietnam.py <raw_dir> <out_csv>
"""
import sys, os, re
import pandas as pd

raw, out = sys.argv[1], sys.argv[2]
SEASONS = {"dry": ("E06.16", "E06.17", "E06.18", "Spring rice / lúa đông xuân (winter-spring)"),
           "summer_autumn": ("E06.19", "E06.20", "E06.21", "Autumn rice / lúa hè thu và thu đông (summer-autumn and autumn-winter)"),
           "wet": ("E06.22", "E06.23", "E06.24", "Winter rice / lúa mùa (main season)")}
PROV = {"Dak Lak": "Đắk Lắk", "Gia Lai": "Gia Lai", "Kon Tum": "Kon Tum", "Dak Nong": "Đắk Nông",
        "An Giang": "An Giang", "Dien Bien": "Điện Biên", "Quang Tri": "Quảng Trị"}

def read_px(path):
    t = open(path, encoding="iso-8859-15").read()
    def kw(name):
        m = re.search(r'^' + re.escape(name) + r'=(.*?);\s*$', t, re.M | re.S)
        return m.group(1) if m else None
    stub = re.search(r'^STUB="([^"]+)"', t, re.M).group(1)
    head = re.search(r'^HEADING="([^"]+)"', t, re.M).group(1)
    def values(var):
        m = re.search(r'^VALUES\("' + re.escape(var) + r'"\)=(.*?);', t, re.M | re.S)
        return [re.sub(r"\s+", " ", v).strip() for v in re.findall(r'"([^"]*)"', m.group(1).replace('"\n"', ""))]
    rows, cols = values(stub), values(head)
    data = re.search(r"^DATA=(.*?);", t, re.M | re.S).group(1).split()
    assert len(data) == len(rows) * len(cols), (path, len(data), len(rows), len(cols))
    units = re.search(r'^UNITS="([^"]*)"', t, re.M).group(1)
    recs = []
    for i, r in enumerate(rows):
        for j, c in enumerate(cols):
            v = data[i * len(cols) + j]
            recs.append((r, c, None if v.startswith('"') else float(v), v if v.startswith('"') else ""))
    return pd.DataFrame(recs, columns=["prov", "ylab", "value", "symbol"]), units

rows = []
for season, (ta, ty, tp, slab) in SEASONS.items():
    parts = {}
    for var, tid in [("area", ta), ("yield", ty), ("prod", tp)]:
        fn = f"NSO_pxweb_{tid}_en.px"
        df, units = read_px(os.path.join(raw, fn))
        parts[var] = (df, units, fn)
    assert parts["area"][1] == "Thous. ha" and parts["prod"][1] == "Thous. tons" and parts["yield"][1] == "Quintal/ha"
    a, y, p = (parts[k][0].set_index(["prov", "ylab"]) for k in ("area", "yield", "prod"))
    for (prov, ylab) in a.index:
        key = re.sub(r"\s+", " ", prov).strip()
        if key not in PROV:
            continue
        lab_year = int(re.search(r"\d{4}", ylab).group(0))
        crop_year = lab_year - 1 if season == "dry" else lab_year
        av, yv, pv = a.loc[(prov, ylab)], y.loc[(prov, ylab)] if (prov, ylab) in y.index else None, p.loc[(prov, ylab)] if (prov, ylab) in p.index else None
        def g(s): return None if s is None or pd.isna(s["value"]) else s["value"]
        A, Y, P = g(av), g(yv), g(pv)
        if A is None and Y is None and P is None:
            continue
        notes = []
        if ylab.startswith("Prel"):
            notes.append("preliminary (GSO 'Prel. 2025')")
        if season == "dry":
            notes.append(f"winter-spring crop harvested {lab_year} (GSO year {lab_year}) -> crop year {crop_year}")
        if key in ("Dak Lak",) and lab_year <= 2003:
            notes.append("1995-2003 Dak Lak includes Dak Nong (GSO note)")
        notes.append("old (pre-July-2025) province boundaries")
        rows.append(dict(country="Viet Nam", province_source=key, year=crop_year, season=season,
                         season_source=slab,
                         planted_area_ha=None if A is None else round(A * 1000, 1),
                         harvested_area_ha=None,
                         production_t=None if P is None else round(P * 1000, 1),
                         yield_t_ha=None if Y is None else round(Y / 10, 4),
                         yield_basis="reported_per_planted_area" if Y is not None else "",
                         source_id="NSO_VN_PXWeb",
                         source_file=f"{parts['area'][2]}; {parts['yield'][2]}; {parts['prod'][2]}",
                         table_ref=f"NSO PX-Web tables {ta} (area), {ty} (yield), {tp} (production); row '{key}', column '{ylab}'",
                         province_std=PROV[key], source_year_label=ylab, notes="; ".join(notes)))
res = pd.DataFrame(rows).sort_values(["province_std", "year", "season"])
res.to_csv(out, index=False)
print(res.pivot_table(index="province_std", columns="season", values="year", aggfunc=["min", "max", "count"]))
