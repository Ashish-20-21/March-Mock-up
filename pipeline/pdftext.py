"""Shared PDF text helpers for all three Unacademy books.

Pages are A4 (595x842 pt) with two columns: left ~x40-281, right ~x296-538, gutter near x=290.
Each page carries noise that must never reach the JSON:
  * header box   "Click here -@Freepdfhall"     (y < ~60, Times-Roman)
  * rotated mark "search on TG-@Freepdfhall"    (non-horizontal text direction)
  * footer bar   page number + chapter title    (y > ~795)

`page_lines(page)` returns clean body lines in reading order: left column top-to-bottom, then right.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import pymupdf

GUTTER_X = 290.0
HEADER_MAX_Y = 90.0   # body text starts at ~y=100 on every page seen so far
FOOTER_MIN_Y = 795.0
WATERMARK_RE = re.compile(r"(Freepdfhall|Click here\s*-?@|search on TG)", re.I)


@dataclass
class Line:
    page: int          # 1-based page number
    col: int           # 0 = left, 1 = right
    x0: float
    y0: float
    x1: float
    y1: float
    text: str
    bold: bool         # True if the first non-blank span is bold
    size: float


def _is_bold(span: dict) -> bool:
    return "Bold" in span["font"] or bool(span["flags"] & 16)


def spans_to_text(spans: list[dict]) -> str:
    """Join spans, marking small raised/lowered spans as <sup>/<sub>.

    Exponents such as 6^129 are printed as a separate 5.2pt span set ~3pt above the 9pt baseline.
    Plain joining would turn them into '6129'. Only <sup>, <sub> (and later <b>) are ever emitted;
    see schema.md 'Inline markup'."""
    if not spans:
        return ""
    body = max(spans, key=lambda s: len(s["text"].strip()))
    base_size, base_y = body["size"], body["origin"][1]
    vis = [s for s in spans if s["text"].strip()]
    mixed_bold = any(_is_bold(s) for s in vis) and not all(_is_bold(s) for s in vis)
    parts = []
    for s in spans:
        t = s["text"]
        if t.strip() and s["size"] < 0.75 * base_size:
            dy = s["origin"][1] - base_y
            if dy < -1.0:
                t = f"<sup>{t.strip()}</sup>"
            elif dy > 1.0:
                t = f"<sub>{t.strip()}</sub>"
        elif mixed_bold and t.strip() and _is_bold(s):
            lead = len(t) - len(t.lstrip())
            t = t[:lead] + f"<b>{t.strip()}</b>" + (" " if t != t.rstrip() else "")
        parts.append(t)
    return "".join(parts).replace("</b><b>", "").replace("</b> <b>", " ")


def footer_title(page: pymupdf.Page) -> str:
    """Chapter/topic title printed in the footer bar (used to locate sections)."""
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            if l["bbox"][1] > FOOTER_MIN_Y and l["dir"] == (1.0, 0.0):
                t = "".join(s["text"] for s in l["spans"]).strip()
                if t and not t.isdigit():
                    return t
    return ""


def page_lines(page: pymupdf.Page) -> list[Line]:
    out: list[Line] = []
    pno = page.number + 1
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            dx, dy = l["dir"]
            if abs(dy) > 0.01 or dx < 0.99:          # rotated watermark
                continue
            x0, y0, x1, y1 = l["bbox"]
            if y1 < HEADER_MAX_Y or y0 > FOOTER_MIN_Y:  # header / footer bands
                continue
            text = spans_to_text(l["spans"])
            if not text.strip() or WATERMARK_RE.search(text):
                continue
            first = next((s for s in l["spans"] if s["text"].strip()), l["spans"][0])
            col = 0 if x0 < GUTTER_X else 1
            out.append(Line(pno, col, x0, y0, x1, y1, text, _is_bold(first), first["size"]))
    out.sort(key=lambda ln: (ln.col, ln.y0, ln.x0))
    return out


def merge_same_row(lines: list[Line], tol: float = 2.5) -> list[Line]:
    """Join lines that sit on the same baseline in the same column (e.g. '1.' + 'Answer: (b)',
    or option grids '(a) ...   (b) ...') into one line, left to right, separated by a tab."""
    rows: list[list[Line]] = []
    for ln in lines:
        prev = rows[-1][0] if rows else None
        if prev and prev.page == ln.page and prev.col == ln.col and abs(prev.y0 - ln.y0) <= tol:
            rows[-1].append(ln)
        else:
            rows.append([ln])
    merged: list[Line] = []
    for row in rows:
        row.sort(key=lambda l: l.x0)          # left to right within the row
        first = Line(**row[0].__dict__)
        for ln in row[1:]:
            first.text = first.text.rstrip() + "\t" + ln.text.lstrip()
            first.x1 = max(first.x1, ln.x1)
            first.bold = first.bold or ln.bold
        merged.append(first)
    return merged


def page_images(page: pymupdf.Page) -> list[tuple[int, pymupdf.Rect]]:
    """(col, bbox) of every raster image in the body area (skips the logo glyph in the header)."""
    res = []
    for img in page.get_images(full=True):
        for r in page.get_image_rects(img[0]):
            if r.y1 < HEADER_MAX_Y + 40 or r.y0 > FOOTER_MIN_Y:
                continue
            res.append((0 if r.x0 < GUTTER_X else 1, r))
    return res


def crop(page: pymupdf.Page, rect: pymupdf.Rect, out_path: str, zoom: float = 3.0) -> None:
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=rect)
    pix.save(out_path)
