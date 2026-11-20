"""Download full GSO/NSO Viet Nam PX-Web tables (all provinces x all years) through the
PX-Web GUI form (the PX-Web API does not expose the agriculture database).

Usage: python -I download_vn_pxweb.py <out_dir> <lang en|vi> <fmt FileTypePX|FileTypeCsvWithHeadingAndComma|...> TABLE [TABLE ...]
       TABLE e.g. E06.16 (en, database 'E 06. Agriculture, Forestry and Fishing') or
       V06.16 (vi, database 'Nông nghiệp, lâm nghiệp và thủy sản')
"""
import sys, os, re, html, subprocess, urllib.parse

out_dir, lang, fmt, tables = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
HOST = "pxweb.nso.gov.vn"
DB = "E 06. Agriculture, Forestry and Fishing" if lang == "en" else "Nông nghiệp, lâm nghiệp và thủy sản"
FOLDER = DB + "__Px_E_06" if lang == "en" else DB
RXID = "2747c79b-0d3c-4194-a863-b47686d73441" if lang == "en" else "4a562464-638b-498e-ace6-840798ce6f73"
CJ = os.path.join(out_dir, ".vn_cookies.txt")

def curl(url, data=None, out=None):
    cmd = ["curl", "-sS", "-L", "-m", "300", "--resolve", f"{HOST}:443:210.245.31.110", "-A", "Mozilla/5.0",
           "-c", CJ, "-b", CJ, url]
    if data is not None:
        cmd += ["--data", urllib.parse.urlencode(data, doseq=True)]
    if out:
        cmd += ["-o", out, "-D", out + ".headers"]
    return subprocess.run(cmd, capture_output=True, check=True).stdout.decode("utf-8", "replace")

for t in tables:
    url = (f"https://{HOST}/pxweb/{lang}/" + urllib.parse.quote(DB) + "/" + urllib.parse.quote(FOLDER) +
           f"/{t}.px/?rxid={RXID}")
    page = curl(url)
    form = re.search(r"<form.*?</form>", page, re.S).group(0)
    data = {}
    for m in re.finditer(r"<input([^>]*)>", form):
        a = m.group(1)
        if 'type="hidden"' not in a:
            continue
        n = re.search(r'name="([^"]*)"', a); v = re.search(r'value="([^"]*)"', a)
        data[n.group(1)] = html.unescape(v.group(1)) if v else ""
    nsel = {}
    for s in re.finditer(r'<select[^>]*name="([^"]+ValuesListBox)"[^>]*>(.*?)</select>', form, re.S):
        vals = re.findall(r'<option[^>]*value="([^"]*)"', s.group(2))
        data[s.group(1)] = vals
        nsel[s.group(1).split("$")[-4]] = len(vals)
    pre = "ctl00$ContentPlaceHolderMain$VariableSelector1$VariableSelector1$"
    data[pre + "OutputFormats$OutputFormats$OutputFormatDropDownList"] = fmt
    data[pre + "ButtonViewTable"] = "Continue"
    data["ctl00$cboSelectLanguages"] = lang
    ext = {"FileTypePX": "px", "FileTypeExcelX": "xlsx"}.get(fmt, "csv")
    out = os.path.join(out_dir, f"NSO_pxweb_{t}_{lang}.{ext}")
    curl(url, data=data, out=out)
    print(t, nsel, "->", out, os.path.getsize(out), flush=True)
