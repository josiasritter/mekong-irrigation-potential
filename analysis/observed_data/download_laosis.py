"""Download full LaoSIS (laosis.lsb.gov.la, KOSIS-type statHtml) tables as CSV/XLSX.

Reproduces the browser 'large download' (makeLarge.do -> downLarge.do) with all
periods, items and classification values selected. Uses curl (the server's TLS
chain only validates with the macOS keychain).

Usage: python -I download_laosis.py <out_dir> <lang en|lo> <fmt csv|excel> TBL_ID [TBL_ID ...]
"""
import json, re, subprocess, sys, os, html, urllib.parse

out_dir, lang, fmt, tbls = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
BASE = "https://laosis.lsb.gov.la"
CJ = os.path.join(out_dir, ".cookies.txt")

REF = [BASE + "/"]
def curl(url, data=None, out=None, ajax=False):
    cmd = ["curl", "-sS", "-L", "-m", "180", "-A", "Mozilla/5.0", "-c", CJ, "-b", CJ,
           "-e", REF[0], "-H", "Origin: " + BASE, url]
    if ajax:
        cmd += ["-H", "X-Requested-With: XMLHttpRequest"]
    if data is not None:
        cmd += ["--data", urllib.parse.urlencode(data)]
    if out:
        cmd += ["-o", out, "-D", out + ".headers"]
    return subprocess.run(cmd, capture_output=True, check=True).stdout.decode("utf-8", "replace")

for tbl in tbls:
    curl(f"{BASE}/setChangeLocale.do?locale={lang}")
    REF[0] = f"{BASE}/tblInfo/TblInfoList.do"
    surl = f"{BASE}/statHtml/statHtml.do?orgId=856&tblId={tbl}&vw_cd=MT_ATITLE&list_id=&scrId=&seqNo=&language={lang}&obj_var_id=&conn_path=I2&path="
    page = curl(surl)
    REF[0] = surl
    form = re.search(r'<form id="ParamInfo".*?</form>', page, re.S).group(0)
    fields = {}
    for m in re.finditer(r'<input([^>]*)>', form):
        a = m.group(1)
        n = re.search(r'name="([^"]*)"', a); v = re.search(r'value\s*=\s*"([^"]*)"', a)
        if n:
            fields[n.group(1)] = html.unescape(v.group(1)) if v else ""
    items = re.findall(r'name="itemChkLi" type="checkbox"\s*value="([^"]+)"', page)
    classes = re.findall(r'defaultTempClass.push\("([^"]+)"\)', page)
    objvars = sorted({c.split("^")[0] for c in classes})
    per = json.loads(curl(f"{BASE}/statHtml/periodDivSelect.do", ajax=True, data=dict(
        startPrd="1900", endPrd="2100", orgId="856", tblId=tbl, prdSe="Y", dataOpt=lang,
        language=lang, pub="", dbUser="NSI_IN_856.", st="", inheritYn="N", originOrgId="", originTblId="")))
    prds = [x["prdDe"] for x in per["result"]]
    fl = [{"targetId": "PRD", "targetValue": "", "prdValue": "Y," + ",".join(prds) + ",@"}]
    fl += [{"targetId": "ITM_ID", "targetValue": i, "prdValue": ""} for i in items]
    for k, ov in enumerate(objvars, start=1):
        fl += [{"targetId": f"OV_L{k}_ID", "targetValue": c.split("#")[1], "prdValue": ""}
               for c in classes if c.startswith(ov + "^")]
    fields.update(fieldList=json.dumps(fl), view=fmt, viewSubKind={"csv": "2_7_2", "excel": "2_7_1"}[fmt],
                  viewKind="2", dimCo=str(len(prds) * len(items) * len(classes)),
                  itemMultiply=str(len(items)), downLargeFileType=fmt, downLargeSort="asc",
                  downLargeExprType="1", isFirst="N", enableLevelExpr="Y", codeYn="Y")
    print(tbl, "periods", prds[0], "-", prds[-1], len(prds), "items", items, "classes", len(classes), "objvars", objvars, flush=True)
    r = curl(f"{BASE}/statHtml/makeLarge.do", data=fields, ajax=True)
    try:
        fname = json.loads(r)["file"]
    except Exception:
        print("makeLarge failed:", r[:500]); continue
    ext = "csv" if fmt == "csv" else "xlsx"
    out = os.path.join(out_dir, f"LaoSIS_{tbl}_{lang}.{ext}")
    curl(f"{BASE}/statHtml/downLarge.do?file={urllib.parse.quote(fname)}", data=fields, out=out)
    print(" ->", out, os.path.getsize(out), flush=True)
