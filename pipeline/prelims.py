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

Q_START = re.compile(r"^\s*(\d{1,4})\s{0,3}\.\s*(?=\S|$)")   # GS p.347 prints '62  .'   # number may stand alone (stem on next line / figure)
# '(CSAT-2023)' and the book's variants '(CSAT2016)', '(CSATV-2015)', '(C5AT-2020)', '(CSE-2018)'; GS uses a bare '(2025)'
YEAR_TAG = re.compile(r"\(\s*(?:C[S5]AT\w?|CSE)\s*[-–]?\s*((?:19|20)\d{2})\s*\)|\(\s*((?:19|20)\d{2})\s*\)\s*$")
YEAR_TAG_OPEN = re.compile(r"\(\s*C[S5]AT\w?\s*[-–]?\s*$")     # tag broken across lines: '(CSAT-' + '2014)'
YEAR_TAG_CLOSE = re.compile(r"^\s*((?:19|20)\d{2})\s*\)")
OPT_START = re.compile(r"^\s*\(([a-d])\)")
OPT_SPLIT = re.compile(r"(?:^|[\t`])\s*\(([a-d])\)\s*")   # GS once uses a backtick as the separator   # a label only at line start or after a layout TAB; "(a), (b) and (c) given above" stays text
DIRECTIONS = re.compile(r"^\s*(Directions?\s*(for|:)|For the (next|following)\b)")   # case-sensitive: passage text can start with "direction"
PASSAGE_LABEL = re.compile(r"^\s*Passage\s*[-–—]?\s*(\d+|[IVX]+)?\s*:?\s*$", re.I)
NUM_WORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8}

E_START = re.compile(r"^\s*(\d{1,4})\.\s*(?=(Answer|Solution|Ans)\b)")
E_START_SWAPPED = re.compile(r"^\s*((?:Answer|Solution)\b.*?)\t\s*(\d{1,4})\.\s*$")   # 'Answer: (d)\t6.' (number printed right of answer)
# 2011-13 Decision-Making items carry no single key, only the book's preference, printed three ways:
#   'More preferred (b); less preferred (c)'  'More preferable (a); less preferable (c)'  '(d) more preferable; (c) less preferable'
PREF_RE = re.compile(r"More prefer(?:red|able)\s*\(?([a-d])\)?\s*[;,.]?\s*less prefer(?:red|able)\s*\(?([a-d])\)?", re.I)
PREF_RE_REVERSED = re.compile(r"\(([a-d])\)\s*more prefer(?:red|able)\s*[;,.]?\s*\(([a-d])\)\s*less prefer(?:red|able)", re.I)
_PREFIX = r"^(?:(?:Answer|Solution|Ans)\s*(?:is\b)?\s*[:.]?\s*)+[:.]?\s*"          # 'Answer:', 'Answer: Answer:', 'Answer: :', 'Answer is'
_PHRASE = r"(?:(?:The\s+)?correct(?:ion)?\s+(?:option|answer|choice)\s+is\s+(?:option\s*)?|Option\s*)?"   # incl. the book's typo 'correction option'
LETTER_RE = re.compile(_PREFIX + _PHRASE + r"\(\s*([a-dA-D])\s*\)", re.I)             # '(c)'
LETTER_BARE_RE = re.compile(_PREFIX + _PHRASE + r"([a-dA-D])\s*(?:\)|(?=\s*(?:[.,;]|is\b|$)))", re.I)   # 'c) ...', 'b', 'Answer is C', 'Option (d) is correct'
LETTER_CAP_RE = re.compile(r"^(?:Answer|Solution)\s*:?\s*([A-D])(?=\s+[A-Z])")          # 'Solution: C Assume these ...' (capital letter, then a sentence)
DROPPED_RE = re.compile(_PREFIX + r"\(?\s*X\s*\)?\s*$")                                  # UPSC key marks a dropped question with X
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

def _plain(text: str) -> str:
    return clean(re.sub(r"</?(b|sup|sub)>", "", text))


def _count_from_directions(text: str):
    m = re.search(r"(?:next|following)\s+(\d+)|(?:next|following)\s+(two|three|four|five|six|seven|eight)\b"
                  r"|\b(two|three|four|five|six)\s+(?:items|questions)", _plain(text), re.I)
    if not m:
        return None
    g = next(x for x in m.groups() if x)
    return int(g) if g.isdigit() else NUM_WORDS[g.lower()]


def parse_questions(doc, pages: range, figs: FigureSaver, fig_prefix: str):
    """Questions + passages. Three passage formats occur in the CSAT book:
      A. 'Directions for the next 2 items: Read the following passage...' + 'Passage' label + text
      B. 'Directions for the following 4 items: Read the following two passages...' + 'Passage-1' ... 'Passage-2' ...
      C. a bare 'Passage' label (older years), no directions
      D. 'Directions for the following 3 items: ... graph ...' + figure, no label (DI, reasoning sets)
    Every 'Passage' label starts a new passage; directions are a *group* header copied onto each of its passages.
    A group with a stated count stops attaching questions once that many have been attached."""
    questions: list[dict] = []
    passages: list[dict] = []
    groups: list[dict] = []
    cur = None          # current question
    psg = None          # passage whose text is being collected (no question yet)
    active = None       # passage that new questions attach to
    group = None        # current directions group
    in_dirs = False     # still reading the directions sentence(s)

    def finish_q():
        nonlocal cur
        if cur:
            cur["stem_blocks"] = cur["_bb"].blocks
            del cur["_bb"]
            questions.append(cur)
        cur = None

    def new_passage(kind, directions, page):
        p = {"_key": f"{len(passages) + 1:03d}", "_bb": BlockBuilder(margin), "directions": directions,
             "_kind": kind, "_count": group["count"] if (kind == "directions" and group) else None,
             "_pages": {page}, "_group": group}
        passages.append(p)
        return p

    for it in stream(doc, pages):
        if isinstance(it, dict):  # figure
            target = psg or cur
            if target is None:
                continue
            n = sum(1 for b in target["_bb"].blocks if b["type"] == "figure") + 1
            base = f'{fig_prefix}-{"p" if target is psg else ""}{target["_key"]}-f{n}'
            target["_bb"].figure(figs.save(it, base))
            target.setdefault("_pages", set()).add(it["page"])
            if target is cur:
                cur["_regions"].append((it["page"], it["col"], it["rect"]))
            in_dirs = False
            continue
        ln: Line = it
        text = ln.text
        plain = _plain(text)
        at_margin = abs(ln.x0 - margin(ln)) < 6

        if DIRECTIONS.match(plain) and at_margin:
            finish_q()
            group = {"directions": plain, "count": _count_from_directions(text), "attached": 0,
                     "page": ln.page, "_last_y1": ln.y1}
            groups.append(group)
            if psg is not None and psg["_kind"] == "label" and not psg["_bb"].blocks and not psg["directions"]:
                # 'Passage' label printed just above its directions (e.g. p.142): one passage, not two
                psg.update(_kind="directions", directions=plain, _count=group["count"], _group=group)
            else:
                psg = new_passage("directions", plain, ln.page)
            active, in_dirs = None, True
            continue

        if PASSAGE_LABEL.match(plain) and at_margin:
            finish_q()
            if psg is not None and psg["_kind"] == "directions" and not psg["_bb"].blocks:
                psg["_kind"] = "label"              # format A/B: the label ends the directions
                psg["_count"] = None
            else:
                in_group = group is not None and (group["count"] is None or group["attached"] < group["count"])
                if not in_group:
                    group = None
                psg = new_passage("label", group["directions"] if group else "", ln.page)
            active, in_dirs = None, False
            continue

        if psg is None:
            # question side: stems are printed bold throughout, so inline <b> carries no meaning and would
            # hide the question number ('<b>12.</b> ...' when one glyph in the line is not bold)
            text = re.sub(r"</?b>", "", text)
            ln = Line(**{**ln.__dict__, "text": text})
        qm = Q_START.match(text)
        # An indented start still counts when it is the next number and the current question is complete
        # (GS p.18: 'Q3.' printed at x=314 instead of the column margin).
        # GS p.217 prints 'Q4.' at the margin but not bold.
        next_after_complete = (qm and (ln.bold or at_margin) and cur is not None and len(cur["options"]) == 4
                               and int(qm.group(1)) == cur["local_no"] + 1)
        if qm and ((at_margin and ln.bold) or next_after_complete):
            finish_q()
            in_dirs = False
            if psg is not None:
                active, psg = psg, None
            if group is not None and group["count"] is not None and group["attached"] >= group["count"]:
                group = None
                if active is not None and active["_kind"] == "directions":
                    active = None
            if active is not None and active.get("_group") is not None and active["_group"] is not group:
                active = None                        # its group is finished
            cur = {"local_no": int(qm.group(1)), "_key": f"{int(qm.group(1)):03d}", "_bb": BlockBuilder(margin),
                   "options": {}, "year": None, "q_page": ln.page, "passage_ref": active, "_opt_x": None,
                   "_regions": []}
            if active is not None and group is not None:
                group["attached"] += 1
            text = text[qm.end():]
            text = re.sub(r"^\s*\d{1,3}\.\s+(?=[A-Z])", "", text)   # book sometimes prints two numbers: '170. 36. Consider ...'
            ln = Line(**{**ln.__dict__, "text": text})

        if psg is not None:
            if in_dirs and not psg["_bb"].blocks and ln.y0 - group["_last_y1"] <= 5:
                group["directions"] = clean(group["directions"] + " " + plain)
                psg["directions"] = group["directions"]
                group["_last_y1"] = ln.y1
            else:
                in_dirs = False
                psg["_bb"].add(ln)
            psg["_pages"].add(ln.page)
            continue
        if cur is None:
            continue
        cur["_regions"].append((ln.page, ln.col, pymupdf.Rect(ln.x0, ln.y0, ln.x1, ln.y1)))

        # year tag (may sit on its own right-aligned line, or end a stem line)
        if cur.get("_tag_open") and (cm := YEAR_TAG_CLOSE.match(clean(text))):
            cur["year"] = int(cm.group(1))
            text = clean(text)[cm.end():]
            cur["_tag_open"] = False
            if not text.strip():
                continue
            ln = Line(**{**ln.__dict__, "text": text})
        ym = YEAR_TAG.search(clean(text)) if cur["year"] is None else None   # first tag wins: '(2000)' inside a statement is text
        if ym:
            cur["year"] = int(ym.group(1) or ym.group(2))
            text = YEAR_TAG.sub("", clean(text), count=1)
            if not text.strip():
                continue
            ln = Line(**{**ln.__dict__, "text": text})
        elif YEAR_TAG_OPEN.search(clean(text)):
            cur["_tag_open"] = True
            text = YEAR_TAG_OPEN.sub("", clean(text))
            ln = Line(**{**ln.__dict__, "text": text})

        if OPT_START.match(text) or (cur["options"] and cur["_opt_x"] is not None and ln.x0 > cur["_opt_x"] + 6 and not OPT_START.match(text)):
            if OPT_START.match(text):
                parts = OPT_SPLIT.split(text)
                letters = [parts[i] for i in range(1, len(parts) - 1, 2)]
                prev = questions[-1] if questions else None
                if (not cur["options"] and prev is not None and prev.get("_opt_row")
                        and (prev["_opt_row"][0], prev["_opt_row"][1]) == (ln.page, ln.col)
                        and 0 < ln.y0 - prev["_opt_row"][2] < 22
                        and set(letters) == {"a", "b", "c", "d"} - set(prev["options"])):
                    # option row overprinted by the next question's first line (e.g. CSAT p.228 Q95/Q96):
                    # it completes the previous question's options exactly, so it belongs there
                    for i in range(1, len(parts) - 1, 2):
                        prev["options"][parts[i]] = clean(parts[i + 1])
                    prev.setdefault("_notes", []).append("option_row_reattached")
                    continue
                # parts = [prefix, 'a', 'text', 'b', 'text', ...]
                for i in range(1, len(parts) - 1, 2):
                    letter, val = parts[i], clean(parts[i + 1])
                    if letter in cur["options"]:
                        cur.setdefault("_dupe_opts", []).append(letter)
                    cur["options"][letter] = val
                    cur["_last_opt"] = letter
                cur["_opt_x"] = ln.x0
                cur["_opt_row"] = (ln.page, ln.col, ln.y0)
            else:   # wrapped continuation of the last option
                k = cur["_last_opt"]
                cur["options"][k] = clean(cur["options"][k] + " " + text)
            continue
        cur["_bb"].add(ln)

    finish_q()
    for p in passages:
        p["blocks"] = p["_bb"].blocks
        p.pop("_group", None)
    return questions, passages, groups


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
        text_nb = re.sub(r"</?b>", "", text)      # GS prints some entries as '<b>23</b>.  <b>Answer: (b)</b>'
        if (m := E_START.match(text_nb)) and (ln.bold or text.lstrip().startswith("<b>")):
            text = text_nb
            start_no, rest = int(m.group(1)), text[m.end():]
        elif (m := E_START.match(text)) and ln.bold:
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
            elif lm := (LETTER_RE.match(rest_c) or LETTER_BARE_RE.match(rest_c) or LETTER_CAP_RE.match(rest_c)):
                cur.update(answer_kind="single", correct=lm.group(1).lower(), preference=None)
                tail = rest_c[lm.end():]
            elif DROPPED_RE.match(rest_c):
                cur.update(answer_kind="dropped", correct=None, preference=None)
                tail = ""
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
        stripped = re.sub(r"^\s*(<b>)?Explanation\s*:\s*(</b>)?\s*", "", text)
        if stripped != text:
            ln = Line(**{**ln.__dict__, "text": stripped})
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
