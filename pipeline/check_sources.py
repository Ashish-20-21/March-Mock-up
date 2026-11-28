"""Phase 0 check: confirm the three source PDFs exist, open, and have the expected page counts.

Usage:  python pipeline/check_sources.py
"""
import sys
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "source_pdfs"

# key -> (filename, expected page count)
EXPECTED = {
    "gs1": ("unacademy_Topicwise-Solved-Paper-I-GS-2013-–-2026.pdf", 372),
    "csat": ("unacademy_English-Topicwise-Solved-CSAT-2011-2026.pdf", 330),
    "mains": ("unacademy_MAINS-PAPER-GS-YEAR-WISE_v7.pdf", 1247),
}


def find(filename: str) -> Path | None:
    p = SRC / filename
    if p.exists():
        return p
    # Tolerate en-dash vs hyphen differences in the GS filename.
    norm = filename.replace("–", "-").lower()
    for cand in SRC.glob("*.pdf"):
        if cand.name.replace("–", "-").lower() == norm:
            return cand
    return None


def main() -> int:
    ok = True
    for key, (name, pages) in EXPECTED.items():
        path = find(name)
        if path is None:
            print(f"[MISSING] {key}: {name}")
            ok = False
            continue
        doc = pymupdf.open(path)
        w, h = doc[0].rect.width, doc[0].rect.height
        status = "OK" if doc.page_count == pages else "MISMATCH"
        if status != "OK":
            ok = False
        print(f"[{status}] {key}: {doc.page_count} pages (expected {pages}), "
              f"page size {w:.0f}x{h:.0f} pt, text on p1: {bool(doc[0].get_text().strip())}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
