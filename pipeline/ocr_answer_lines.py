"""Second reader for answer letters, line by line: for every explanation entry, crop its 'N. Answer: (x)' line
from the RENDERED page and OCR just that line. The parser only says where the line is; the letter is read from
pixels, so a letter mis-extracted from the text layer shows up as a disagreement.

Whole-page OCR (ocr_answers.py) pairs numbers with the wrong answer lines on the GS layout, hence this script.

    python pipeline/ocr_answer_lines.py gs1      -> pipeline/work/ocr_gs1_lines.json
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

sys.path.insert(0, str(Path(__file__).parent))
from check_sources import EXPECTED, find       # noqa: E402
from prelims import FigureSaver, parse_explanations   # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "pipeline" / "work"
LETTER = re.compile(r"Answer\s*[:;.]?\s*[(\[{]?\s*([a-dA-D©X])\s*[)\]}]?", re.I)


def ocr_line(args):
    pdf, page, rect = args
    doc = pymupdf.open(pdf)
    r = pymupdf.Rect(rect)
    clip = pymupdf.Rect(r.x0 - 2, r.y0 - 2, min(r.x0 + 140, doc[page - 1].rect.x1), r.y1 + 2)
    pix = doc[page - 1].get_pixmap(matrix=pymupdf.Matrix(4, 4), clip=clip, colorspace=pymupdf.csGRAY)
    with tempfile.NamedTemporaryFile(suffix=".png") as f:
        pix.save(f.name)
        txt = subprocess.run(["tesseract", f.name, "-", "--psm", "7", "-l", "eng"], capture_output=True, text=True).stdout
    m = LETTER.search(txt)
    letter = m.group(1).lower() if m else None
    return {"©": "c"}.get(letter, letter), txt.strip()


def main(exam: str) -> int:
    pdf = str(find(EXPECTED[exam][0]))
    doc = pymupdf.open(pdf)
    report = json.loads((WORK / f"{exam}_build_report.json").read_text())["reports"]
    jobs, keys = [], []
    with tempfile.TemporaryDirectory() as tmp:
        figs = FigureSaver(doc, tmp, "x")
        for cid, rep in report.items():
            a, b = rep["e_pages"]
            ex = parse_explanations(doc, range(a, b + 1), figs, "x")
            ex.pop("_dupes", None)
            for no, e in ex.items():
                page, _col, rect = e["_regions"][0]          # the 'N. Answer: (x)' line
                jobs.append((pdf, page, tuple(rect)))
                keys.append((cid, no))
    with ProcessPoolExecutor() as pool:
        res = list(pool.map(ocr_line, jobs, chunksize=16))
    out = [{"chapter": k[0], "no": k[1], "letter": r[0], "raw": r[1]} for k, r in zip(keys, res)]
    path = WORK / f"ocr_{exam}_lines.json"
    path.write_text(json.dumps(out, indent=0))
    print(f"{len(out)} answer lines OCR'd, {sum(1 for o in out if o['letter'])} letters read -> {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "gs1"))
