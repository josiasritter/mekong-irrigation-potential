"""Extract FAOSTAT QCL rice (paddy, item 27) national totals for Mekong countries.

Usage: python -I parse_faostat.py <bulk_zip> <out_csv>
Source: https://bulks-faostat.fao.org/production/Production_Crops_Livestock_E_All_Data_(Normalized).zip
"""
import sys, zipfile
import pandas as pd

zpath, out = sys.argv[1], sys.argv[2]
AREAS = {216: ("Thailand", "THA"), 115: ("Cambodia", "KHM"),
         120: ("Lao PDR", "LAO"), 237: ("Viet Nam", "VNM"),
         28: ("Myanmar", "MMR"), 41: ("China, mainland", "CHN")}
with zipfile.ZipFile(zpath) as z:
    name = "Production_Crops_Livestock_E_All_Data_(Normalized).csv"
    chunks = []
    for ch in pd.read_csv(z.open(name), encoding="latin-1", chunksize=500_000,
                          dtype={"Flag": str, "Note": str}):
        chunks.append(ch[(ch["Item Code"] == 27) & ch["Area Code"].isin(AREAS)
                         & ch["Element Code"].isin([5312, 5510, 5412])])
df = pd.concat(chunks)
units = df.groupby("Element Code")["Unit"].unique().to_dict()
print("units:", units)
assert list(units[5312]) == ["ha"] and list(units[5510]) == ["t"]
yunit = units[5412][0]
yfac = {"kg/ha": 1e-3, "hg/ha": 1e-4, "t/ha": 1.0}[yunit]
df = df[df["Year"] >= 1990]
rows = []
for (ac, yr), g in df.groupby(["Area Code", "Year"]):
    e = g.set_index("Element Code")
    get = lambda c: (e.loc[c, "Value"], e.loc[c, "Flag"]) if c in e.index else (None, None)
    a, fa = get(5312); p, fp = get(5510); y, fy = get(5412)
    rows.append(dict(country=AREAS[ac][0], iso3=AREAS[ac][1], year=int(yr),
                     area_harvested_ha=a, production_t=p,
                     yield_t_ha=None if y is None else round(y * yfac, 4),
                     flags=f"area:{fa};prod:{fp};yield:{fy}"))
res = pd.DataFrame(rows).sort_values(["iso3", "year"])
res.to_csv(out, index=False)
print(res.groupby("iso3").year.agg(["min", "max", "count"]))
