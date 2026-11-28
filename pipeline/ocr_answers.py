"""Independent second reader for answer keys: OCR the *rendered* explanation pages (never the PDF text layer)
and pull out 'N. Answer: (x)' / 'N. Solution: (x)' pairs. Used only to detect disagreements.

    python pipeline/ocr_answers.py csat 87 124      -> pipeline/work/ocr_csat_87-124.json
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent.parent
PDFS = {"csat": "unacademy_English-Topicwise-Solved-CSAT-2011-2026.pdf",
        "gs1": "unacademy_Topicwise-Solved-Paper-I-GS-2013-–-2026.pdf"}
COLS = [(34, 290), (290, 548)]          # column x-ranges in PDF points
BODY = (95, 800)

# OCR commonly reads '(c)' as '(c)', '(e)', 'c)', '(©)'; keep the raw token for the report
ENTRY = re.compile(r"(?m)^\s*(\d{1,3})\s*[.,]?\s*(?:Answer|Solution|Ans)\s*(?:is\b)?\s*[:;.]*\s*(?:Answer\s*[:;.]*\s*)?"
                   r"(?:The correct(?:ion)? (?:option|answer) is (?:option\s*)?|Option\s*)?"
                   r"[(\[{]?\s*([a-dA-D©])\s*(?:[)\]}]|(?=\s*$)|(?=\s+[A-Z]))")
PREF = re.compile(r"(?m)^\s*(\d{1,3})\s*[.,]?\s*Solution\s*[:;.]?\s*More\s+prefer", re.I)


def ocr_page(args):
    pdf, pno = args
    doc = pymupdf.open(pdf)
    page = doc[pno - 1]
    out = []
    for ci, (x0, x1) in enumerate(COLS):
        pix = page.get_pixmap(matrix=pymupdf.Matrix(3, 3), clip=pymupdf.Rect(x0, BODY[0], x1, BODY[1]), colorspace=pymupdf.csGRAY)
        with tempfile.NamedTemporaryFile(suffix=".png") as f:
            pix.save(f.name)
            txt = subprocess.run(["tesseract", f.name, "-", "--psm", "4", "-l", "eng"],
                                 capture_output=True, text=True).stdout
        for m in ENTRY.finditer(txt):
            letter = m.group(2).lower()
            letter = {"©": "c"}.get(letter, letter)   # '(c)' is the usual mis-read
            out.append({"page": pno, "col": ci, "no": int(m.group(1)), "letter": letter, "raw": m.group(0).strip()})
        for m in PREF.finditer(txt):
            out.append({"page": pno, "col": ci, "no": int(m.group(1)), "letter": "pref", "raw": m.group(0).strip()})
    return out


def run(exam: str, first: int, last: int) -> list[dict]:
    pdf = str(ROOT / "source_pdfs" / PDFS[exam])
    with ProcessPoolExecutor() as ex:
        res = list(ex.map(ocr_page, [(pdf, p) for p in range(first, last + 1)]))
    return [r for page in res for r in page]


if __name__ == "__main__":
    exam, a, b = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    rows = run(exam, a, b)
    out = ROOT / "pipeline" / "work" / f"ocr_{exam}_{a}-{b}.json"
    out.write_text(json.dumps(rows, indent=0))
    print(len(rows), "entries ->", out)
