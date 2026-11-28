"""Parse Prelims question pages and explanation pages (CSAT and GS share the same printed conventions).

    parse_questions(doc, pages, ...) -> (questions, passages)   raw records keyed by local number
    parse_explanations(doc, pages, ...) -> {local_no: entry}

Pairing questions with explanations, IDs and validation happen in the per-book build scripts.
"""
from __future__ import annotations

import os
import re

import pymupdf

from blocks import BlockBuilder, clean
from pdftext import Line, crop, merge_same_row, page_images, page_lines

TITLE_MIN_SIZE = 14.0                     # chapter/topic title banners (24-40pt) are not content
COL_MARGIN = {0: 40.0, 1: 296.0}

Q_START = re.compile(r"^\s*(\d{1,4})\.\s*(?=\S)")
YEAR_TAG = re.compile(r"\(\s*(?:CSAT\s*[-–]\s*)?((?:19|20)\d{2})\s*\)\s*$")
OPT_START = re.compile(r"^\s*\(([a-d])\)")
OPT_SPLIT = re.compile(r"\(([a-d])\)\s*")
DIRECTIONS = re.compile(r"^\s*(Directions\b|For the (next|following)\b)", re.I)
PASSAGE_LABEL = re.compile(r"^\s*Passage\s*(\d+|[IVX]+)?\s*:?\s*$", re.I)
NUM_WORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8}

E_START = re.compile(r"^\s*(\d{1,4})\.\s*(?=(Answer|Solution|Ans)\b)")
E_START_SWAPPED = re.compile(r"^\s*((?:Answer|Solution)\b.*?)\t\s*(\d{1,4})\.\s*$")   # 'Answer: (d)\t6.' (number printed right of answer)
# 2011-13 Decision-Making items carry no single key, only the book's preference, printed three ways:
#   'More preferred (b); less preferred (c)'  'More preferable (a); less preferable (c)'  '(d) more preferable; (c) less preferable'
PREF_RE = re.compile(r"More prefer(?:red|able)\s*\(?([a-d])\)?\s*[;,.]?\s*less prefer(?:red|able)\s*\(?([a-d])\)?", re.I)
PREF_RE_REVERSED = re.compile(r"\(([a-d])\)\s*more prefer(?:red|able)\s*[;,.]?\s*\(([a-d])\)\s*less prefer(?:red|able)", re.I)
LETTER_RE = re.compile(r"^(?:Answer|Solution|Ans)\s*[:.]?\s*(?:The correct (?:option|answer) is (?:option\s*)?)?\(?([a-dA-D])\)", re.I)
LETTER_BARE_RE = re.compile(r"^(?:Answer|Solution)\s*[:.]?\s*([A-D])\b")     # 'Solution: C' (capital, no brackets)
EXPLANATION_LABEL = re.compile(r"^\s*(<b>)?Explanation\s*:?\s*(</b>)?\s*$", re.I)


def margin(ln: Line) -> float:
    return COL_MARGIN[ln.col]


def stream(doc: pymupdf.Document, pages: range) -> list:
    """Lines and figure placeholders across pages, in reading order. Figures are dicts with '_img'."""
    items = []
    for pno in pages:
        page = doc[pno - 1]
        lines = [l for l in merge_same_row(page_lines(page)) if l.size < TITLE_MIN_SIZE]
        imgs = [{"_img": True, "page": pno, "col": c, "rect": r, "y0": r.y0} for c, r in page_images(page)]
        col_items = sorted(lines + imgs, key=lambda o: ((o["col"], o["y0"]) if isinstance(o, dict) else (o.col, o.y0)))
        items.extend(col_items)
    return items


class FigureSaver:
    def __init__(self, doc, out_dir: str, rel_prefix: str):
        self.doc, self.out_dir, self.rel = doc, out_dir, rel_prefix
        os.makedirs(out_dir, exist_ok=True)

    def save(self, img: dict, name: str) -> dict:
        page = self.doc[img["page"] - 1]
        r = img["rect"]
        path = os.path.join(self.out_dir, name + ".png")
        crop(page, r, path, zoom=3.0)
        webp = to_webp(path)
        return {"type": "figure", "src": f"{self.rel}/{os.path.basename(webp)}", "alt": "",
                "w": round(r.width * 3), "h": round(r.height * 3)}


def to_webp(png_path: str) -> str:
    from PIL import Image
    out = png_path[:-4] + ".webp"
    Image.open(png_path).save(out, "WEBP", quality=82, method=6)
    os.remove(png_path)
    return out


# ---------------------------------------------------------------- questions

def parse_questions(doc, pages: range, figs: FigureSaver, fig_prefix: str):
    questions: list[dict] = []
    passages: list[dict] = []
    cur = None          # current question dict
    psg = None          # passage being collected (before its questions start)
    pending_passage = None  # (passage, remaining count)

    def finish_q():
        nonlocal cur
        if cur:
            cur["stem_blocks"] = cur["_bb"].blocks
            del cur["_bb"]
            questions.append(cur)
        cur = None

    for it in stream(doc, pages):
        if isinstance(it, dict):  # figure
            target = psg or cur
            if target is None:
                continue
            n = sum(1 for b in target["_bb"].blocks if b["type"] == "figure") + 1
            base = f'{fig_prefix}-{"p" if target is psg else ""}{target["_key"]}-f{n}'
            target["_bb"].figure(figs.save(it, base))
            target.setdefault("_pages", set()).add(it["page"])
            continue
        ln: Line = it
        text = ln.text
        at_margin = abs(ln.x0 - margin(ln)) < 6

        if DIRECTIONS.match(clean(text)) and at_margin:
            finish_q()
            psg = {"_key": f"{len(passages) + 1:03d}", "_bb": BlockBuilder(margin), "directions": clean(text),
                   "_in_directions": True, "_pages": {ln.page}}
            passages.append(psg)
            m = re.search(r"next\s+(\d+)|following\s+(\d+)|next\s+(two|three|four|five|six|seven|eight)|(two|three|four|five|six)\s+(?:items|questions)", text, re.I)
            n = None
            if m:
                g = next(x for x in m.groups() if x)
                n = int(g) if g.isdigit() else NUM_WORDS[g.lower()]
            psg["_count"] = n
            continue

        qm = Q_START.match(text)
        if qm and at_margin and ln.bold:
            finish_q()
            if psg is not None:
                pending_passage = [psg, psg["_count"]]
                psg = None
            cur = {"local_no": int(qm.group(1)), "_key": f"{int(qm.group(1)):03d}", "_bb": BlockBuilder(margin),
                   "options": {}, "year": None, "q_page": ln.page, "passage_ref": None, "_opt_x": None}
            if pending_passage and (pending_passage[1] is None or pending_passage[1] > 0):
                cur["passage_ref"] = pending_passage[0]
                if pending_passage[1] is not None:
                    pending_passage[1] -= 1
            elif pending_passage:
                pending_passage = None
            text = text[qm.end():]
            ln = Line(**{**ln.__dict__, "text": text})

        if psg is not None:
            if psg["_in_directions"]:
                if PASSAGE_LABEL.match(clean(text)):
                    psg["_in_directions"] = False
                elif not psg["_bb"].blocks and ln.y0 - psg.get("_last_y1", ln.y0) <= 4:
                    psg["directions"] += " " + clean(text) if psg["directions"] != clean(text) else ""
                else:
                    psg["_in_directions"] = False
                    psg["_bb"].add(ln)
                psg["_last_y1"] = ln.y1
            else:
                psg["_bb"].add(ln)
            psg["_pages"].add(ln.page)
            continue
        if cur is None:
            continue

        # year tag (may sit on its own right-aligned line, or end a stem line)
        ym = YEAR_TAG.search(clean(text))
        if ym:
            cur["year"] = int(ym.group(1))
            text = YEAR_TAG.sub("", clean(text))
            if not text.strip():
                continue
            ln = Line(**{**ln.__dict__, "text": text})

        if OPT_START.match(text) or (cur["options"] and cur["_opt_x"] is not None and ln.x0 > cur["_opt_x"] + 6 and not OPT_START.match(text)):
            if OPT_START.match(text):
                parts = OPT_SPLIT.split(text)
                # parts = [prefix, 'a', 'text', 'b', 'text', ...]
                for i in range(1, len(parts) - 1, 2):
                    letter, val = parts[i], clean(parts[i + 1])
                    if letter in cur["options"]:
                        cur.setdefault("_dupe_opts", []).append(letter)
                    cur["options"][letter] = val
                    cur["_last_opt"] = letter
                cur["_opt_x"] = ln.x0
            else:   # wrapped continuation of the last option
                k = cur["_last_opt"]
                cur["options"][k] = clean(cur["options"][k] + " " + text)
            continue
        cur["_bb"].add(ln)

    finish_q()
    for p in passages:
        p["blocks"] = p["_bb"].blocks
    return questions, passages


# ---------------------------------------------------------------- explanations

def parse_explanations(doc, pages: range, figs: FigureSaver, fig_prefix: str) -> dict[int, dict]:
    entries: dict[int, dict] = {}
    dupes: list[int] = []
    cur = None

    for it in stream(doc, pages):
        if isinstance(it, dict):
            if cur:
                n = sum(1 for b in cur["_bb"].blocks if b["type"] == "figure") + 1
                cur["_bb"].figure(figs.save(it, f'{fig_prefix}-{cur["local_no"]:03d}-e{n}'))
                cur["_regions"].append((it["page"], it["col"], it["rect"]))
            continue
        ln: Line = it
        text = ln.text
        start_no, rest = None, None
        if (m := E_START.match(text)) and ln.bold:
            start_no, rest = int(m.group(1)), text[m.end():]
        elif (m := E_START_SWAPPED.match(text)) and ln.bold:
            start_no, rest = int(m.group(2)), m.group(1)
        if start_no is not None:
            if start_no in entries:
                dupes.append(start_no)
            cur = {"local_no": start_no, "e_page": ln.page, "_bb": BlockBuilder(margin), "_regions": []}
            entries[start_no] = cur
            rest_c = clean(re.sub(r"</?b>", "", rest))
            cur["answer_raw"] = rest_c
            if pm := (PREF_RE.search(rest_c) or PREF_RE_REVERSED.search(rest_c)):
                cur.update(answer_kind="preference", correct=None, preference={"more": pm.group(1).lower(), "less": pm.group(2).lower()})
                tail = rest_c[pm.end():]
            elif lm := (LETTER_RE.match(rest_c) or LETTER_BARE_RE.match(rest_c)):
                cur.update(answer_kind="single", correct=lm.group(1).lower(), preference=None)
                tail = rest_c[lm.end():]
            else:
                cur.update(answer_kind="none", correct=None, preference=None)
                tail = re.sub(r"^(Answer|Solution)\s*:?", "", rest_c)
            cur["_regions"].append((ln.page, ln.col, pymupdf.Rect(ln.x0, ln.y0, ln.x1, ln.y1)))
            tail = tail.strip(" .")
            if tail:
                cur["_bb"].add(Line(**{**ln.__dict__, "text": tail, "bold": False}))
            continue
        if cur is None:
            continue
        cur["_regions"].append((ln.page, ln.col, pymupdf.Rect(ln.x0, ln.y0, ln.x1, ln.y1)))
        if EXPLANATION_LABEL.match(clean(text)):
            continue
        cur["_bb"].add(ln)

    for e in entries.values():
        e["explanation_blocks"] = e.pop("_bb").blocks
    if dupes:
        entries["_dupes"] = dupes
    return entries


def explanation_crop(doc, regions, out_path_noext: str, rel_prefix: str) -> dict:
    """Crop the printed explanation (all its column segments, stacked vertically) as one image."""
    from PIL import Image
    segs: dict[tuple, pymupdf.Rect] = {}
    for page, col, r in regions:
        key = (page, col)
        segs[key] = segs[key] | r if key in segs else pymupdf.Rect(r)
    tiles = []
    for (page, col), r in sorted(segs.items()):
        x0 = COL_MARGIN[col] - 4
        rect = pymupdf.Rect(x0, r.y0 - 3, x0 + 252, r.y1 + 3)
        pix = doc[page - 1].get_pixmap(matrix=pymupdf.Matrix(2.5, 2.5), clip=rect)
        tiles.append(Image.frombytes("RGB", (pix.width, pix.height), pix.samples))
    w = max(t.width for t in tiles)
    h = sum(t.height for t in tiles)
    canvas = Image.new("RGB", (w, h), "white")
    y = 0
    for t in tiles:
        canvas.paste(t, (0, y))
        y += t.height
    out = out_path_noext + ".webp"
    canvas.save(out, "WEBP", quality=80, method=6)
    return {"src": f"{rel_prefix}/{os.path.basename(out)}", "w": w, "h": h}
