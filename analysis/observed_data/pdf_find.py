"""Print page numbers (1-based) whose text matches a regex. Usage: pdf_find.py <pdf> <regex>"""
import sys, re, pdfplumber
pat = re.compile(sys.argv[2], re.I)
with pdfplumber.open(sys.argv[1]) as pdf:
    print(len(pdf.pages), "pages")
    for i, p in enumerate(pdf.pages, 1):
        t = p.extract_text() or ""
        if pat.search(t):
            line = next((l for l in t.splitlines() if pat.search(l)), "")
            print(i, "|", line[:150])
