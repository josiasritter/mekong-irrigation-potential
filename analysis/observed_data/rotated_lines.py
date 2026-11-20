"""Reconstruct text lines for pages whose text is rotated 90 deg (reading bottom-to-top),
as in the LSB 'Yearbook 1975-2005' agriculture tables.
Usage: rotated_lines.py <pdf> <page1based> [...]"""
import sys, pdfplumber
from collections import defaultdict

def lines(page, tol=2.0):
    chars = [c for c in page.chars if not c["upright"]]
    chars.sort(key=lambda c: c["x0"])
    groups = []
    for c in chars:
        if groups and abs(c["x0"] - groups[-1][0]) <= tol:
            groups[-1][1].append(c)
        else:
            groups.append([c["x0"], [c]])
    out = []
    for x, cs in groups:
        cs.sort(key=lambda c: -c["bottom"])  # bottom-to-top reading
        s, prev = "", None
        for c in cs:
            # in reading direction, position along line = page height - bottom
            pos0 = page.height - c["bottom"]
            pos1 = page.height - c["top"]
            if prev is not None and pos0 - prev > c["size"] * 0.25:
                s += " "
            s += c["text"]
            prev = pos1
        out.append((round(x, 1), s))
    return out

if __name__ == "__main__":
    with pdfplumber.open(sys.argv[1]) as pdf:
        for pn in sys.argv[2:]:
            print("===== page", pn)
            for x, s in lines(pdf.pages[int(pn) - 1]):
                print(f"{x:7.1f} | {s}")
