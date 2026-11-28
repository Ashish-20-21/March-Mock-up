"""Parse Mains answer pages: 'Q1. <question> (10 marks / 150 words)' + model answer blocks.

Layout (2026 GS I, pp. 8-10): columns start at x~54 / x~318; shaded 'Value Addition' and
'Linked Previous Year Questions' boxes are indented ~9pt; section banners set marks/word limit.
"""
from __future__ import annotations

import re

from blocks import BlockBuilder, clean
from pdftext import Line, merge_same_row, page_lines

COL_MARGIN = {0: 54.0, 1: 318.0}
Q_RE = re.compile(r"^\s*Q\s*(\d{1,2})\s*[.)]\s*")
MARKS_RE = re.compile(r"\(\s*(\d{1,3})\s*marks?\s*/\s*(\d{2,4})\s*words?\s*\)\s*$", re.I)
SECTION_RE = re.compile(r"^\s*SECTION\s+([A-Z])\b(?:\s*[—–-]\s*(\d+)\s*MARKS)?", re.I)
WORDS_BANNER_RE = re.compile(r"ANSWER IN\s+(\d+)\s+WORDS", re.I)
PAGE_HEADER_RE = re.compile(r"^\s*(\d{4} UPSC MAINS GS PAPER [IV]+|ANSWERS AND EXPLANATIONS?)\s*$", re.I)
H2 = {"introduction", "body", "conclusion", "approach", "way forward"}
CALLOUTS = {"value addition", "linked previous year questions", "linked previous year question"}
TITLE_MIN_SIZE = 14.0


def margin(ln: Line) -> float:
    return COL_MARGIN[ln.col]


def parse_mains(doc, pages: range, year: int, paper: str) -> list[dict]:
    items: list[dict] = []
    cur = None
    section, sec_marks, sec_words = None, None, None
    callout = None          # current callout dict (its own BlockBuilder)
    in_question = False

    def finish():
        nonlocal cur, callout
        if cur:
            close_callout()
            cur["answer_blocks"] = cur.pop("_bb").blocks
            items.append(cur)
        cur = None

    def close_callout():
        nonlocal callout
        if callout:
            callout["box"]["blocks"] = callout["bb"].blocks
            callout = None

    for pno in pages:
        for ln in merge_same_row(page_lines(doc[pno - 1])):
            if ln.size >= TITLE_MIN_SIZE:
                continue
            text = clean(ln.text)
            plain = re.sub(r"</?b>", "", text)
            if PAGE_HEADER_RE.match(plain):
                continue
            if sm := SECTION_RE.match(plain):
                finish()
                section = sm.group(1).upper()
                sec_marks = int(sm.group(2)) if sm.group(2) else None
                if wm := WORDS_BANNER_RE.search(plain):
                    sec_words = int(wm.group(1))
                continue
            if wm := WORDS_BANNER_RE.search(plain):
                sec_words = int(wm.group(1))
                continue
            if (qm := Q_RE.match(plain)) and ln.bold:
                finish()
                cur = {"year": year, "paper": paper, "section": section, "q_no": int(qm.group(1)),
                       "marks": sec_marks, "word_limit": sec_words, "question": "",
                       "_bb": BlockBuilder(margin), "page_start": pno, "page_end": pno,
                       "needs_review": False, "review_reasons": []}
                plain = plain[qm.end():]
                in_question = True
            if cur is None:
                continue
            cur["page_end"] = pno
            if in_question:
                mm = MARKS_RE.search(cur["question"] + " " + plain)
                cur["question"] = clean(cur["question"] + " " + plain) if cur["question"] else clean(plain)
                if mm:
                    cur["marks"], cur["word_limit"] = int(mm.group(1)), int(mm.group(2))
                    cur["question"] = MARKS_RE.sub("", cur["question"]).strip()
                    in_question = False
                continue

            low = plain.strip().rstrip(":").lower()
            indented = ln.x0 > margin(ln) + 6
            if ln.bold and low in CALLOUTS:
                close_callout()
                box = {"type": "callout", "title": plain.strip().rstrip(":"), "blocks": []}
                cur["_bb"].blocks.append(box)
                cur["_bb"].prev = None
                callout = {"box": box, "bb": BlockBuilder(lambda l: margin(l) + 9)}
                continue
            if callout and not indented:
                close_callout()
            if callout:
                callout["bb"].add(ln)
                continue
            if ln.bold and not text.startswith("<b>") and len(plain) < 90 and not re.match(r"^\s*y\t", ln.text):
                cur["_bb"].blocks.append({"type": "h", "text": plain.strip(), "level": 2 if low in H2 else 3})
                cur["_bb"].prev = None
                continue
            cur["_bb"].add(ln)
    finish()
    for it in items:
        if it["marks"] is None or it["word_limit"] is None:
            it["needs_review"] = True
            it["review_reasons"].append("marks_or_words_missing")
    return items
