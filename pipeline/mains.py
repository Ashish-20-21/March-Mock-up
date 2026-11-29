"""Parse Mains answer pages: a question + its marks/word-limit tag, then the model answer as content blocks.

Formats seen across 2013-2026 (one parser handles all of them):
  question start   'Q1.'  'Q1.Discuss'  'Q1(a).'  'Q1. (a) ...'  and in some papers a bare '1.'
  marks tag        '(10 marks / 150 words)'  '(10 marks / An-swer in 150 words)'  '(Answer in 150 words)'
                   '(150 words)'  '(150 Words 10 Marks)'  '(200 words, 10 marks)' (often split over two lines)
  section banner   'SECTION A — 10 Marks Each (Answer in 150 words)' (may wrap) -> default marks/words
  older papers     'Tag: Indian culture.' (-> topic_tags) and a shaded 'Decoding the Question' box
  answer           'Answer:' label, Introduction / Body / Conclusion, bold sub-headings, bullets,
                   shaded 'Value Addition' / 'Linked Previous Year Questions' boxes, figures
"""
from __future__ import annotations

import re

from blocks import BULLET_RE, BlockBuilder, clean
from pdftext import Line
from pdftext import merge_same_row, page_images, page_lines
from prelims import TITLE_MIN_SIZE, FigureSaver

FULL_WIDTH = 400      # a figure wider than this spans both columns


def stream(doc, pages: range) -> list:
    """Lines and figures in reading order. A full-width figure splits the page into bands; each band is read
    left column then right column, and the figure sits between its bands (p.223 in the Mains book)."""
    items = []
    for pno in pages:
        page = doc[pno - 1]
        lines = [l for l in merge_same_row(page_lines(page)) if l.size < TITLE_MIN_SIZE]
        imgs = [{"_img": True, "page": pno, "col": c, "rect": r, "y0": r.y0} for c, r in page_images(page)]
        cuts = sorted(i["rect"].y0 for i in imgs if i["rect"].width > FULL_WIDTH)
        def band(y):
            return sum(1 for c in cuts if y >= c)
        def key(o):
            if isinstance(o, dict):
                wide = o["rect"].width > FULL_WIDTH
                return (band(o["y0"]), -1 if wide else o["col"], o["y0"])
            return (band(o.y0), o.col, o.y0)
        items.extend(sorted(lines + imgs, key=key))
    return items

COL_MARGIN = {0: 54.0, 1: 318.0}
# 'Q1.'  'Q1(a).'  'Q1(a)What'  'Q2b.'  'Q 12.'  'Q.12 Explain'  'Q10 The'  'Q1. (a) ...'
Q_RE = re.compile(r"^\s*Q\s*\.?\s*(\d{1,2})\s*(?:\(\s*([a-e])\s*\)\s*[.):]?|([a-e])\s*[.):]|[.):]|(?=\s+[A-Z“\"‘']))"
                  r"\s*(?:\(\s*([a-e])\s*\)\s*)?")
# '4. Discuss'  '18.The'  '4.(b)“Mindless'  '5(b)The'
BARE_Q_RE = re.compile(r"^\s*(\d{1,2})\s*(?:\.\s*(?:\(\s*([a-e])\s*\)\s*)?|\(\s*([a-e])\s*\)\s*\.?\s*)(?=[A-Za-z“”\"‘’'(])")
PART_RE = re.compile(r"^\s*\(\s*([b-e])\s*\)\s*\.?\s*(?=[A-Z“\"‘'])")          # '(b) ...' continuing a Q1(a)
# the tag ends the question; marks are sometimes printed after it: '(Answer in 150 words) 10 Marks'
TAIL_RE = re.compile(r"[(\[]([^()\[\]]*?\b(?:words?|marks?)\b[^()\[\]]*)[)\]]\s*(?:[,.]?\s*(\d{1,3}(?:\.\d)?\s*marks?))?\s*\.?\s*$", re.I)
WORDS_RE = re.compile(r"(\d{2,4})\s*words?", re.I)
MARKS_N_RE = re.compile(r"(\d{1,3}(?:\.\d)?)\s*marks?", re.I)
SECTION_RE = re.compile(r"^\s*(?:SECTION|Section)\s*(?:[-–—]\s*|\s+)([A-Z])\b")   # not 'sections of the society
PAGE_HEADER_RE = re.compile(r"^\s*(\d{4} UPSC MAINS GS PAPER [IV]+|ANSWERS AND EXPLANATIONS?|Table of Contents)\s*$", re.I)
ANSWER_LABEL_RE = re.compile(r"^\s*(?:Model\s+)?Answer\s*:?\s*$", re.I)
TAG_RE = re.compile(r"^\s*Tags?\s*:\s*(.+?)\s*\.?\s*$", re.I)
H2 = {"introduction", "body", "conclusion", "approach", "way forward", "answer"}
CALLOUTS = {"value addition", "linked previous year questions", "linked previous year question",
            "decoding the question", "decoding the questions", "approach"}


def margin(ln: Line) -> float:
    return COL_MARGIN[ln.col]


def marks_words(text: str):
    m, w = MARKS_N_RE.search(text), WORDS_RE.search(text)
    marks = float(m.group(1)) if m else None
    if marks is not None and marks.is_integer():
        marks = int(marks)
    return marks, (int(w.group(1)) if w else None)


def parse_mains(doc, pages: range, year: int, paper: str, figs: FigureSaver | None = None) -> list[dict]:
    items: list[dict] = []
    cur = None
    section, sec_marks, sec_words, banner = None, None, None, None
    callout = None
    in_question = False

    lines = [x for x in stream(doc, pages)]
    expected_next = 1
    last_line, head_state = None, None          # previous body line; None / "open" (may wrap) / "done" heading

    def question_follows(i: int, reach: int = 30) -> bool:
        """A bare '4.' starts a question only if a marks/words tag or an 'Answer:' label follows within 30 lines,
        with no bullet in between (answers list their points as bullets or '4. Heading:' lines)."""
        acc = ""
        first = re.sub(r"</?b>", "", clean(lines[i].text))
        if first.rstrip().endswith(":"):
            return False
        for x in lines[i:i + reach]:
            if isinstance(x, dict):
                continue
            if re.match(r"^\s*y\t", x.text):
                return False
            t = re.sub(r"</?b>", "", clean(x.text))
            if x is not lines[i] and x.bold and Q_RE.match(t):
                return False                # reached the next question: this tag is not ours
            if ANSWER_LABEL_RE.match(t):
                return True
            acc = clean(acc + " " + t)
            if TAIL_RE.search(acc):
                return True
        return False

    def finish():
        nonlocal cur
        if cur:
            close_callout()
            if in_question:
                end_question()
            cur["answer_blocks"] = cur.pop("_bb").blocks
            cur.pop("_tag", None)
            cur.pop("_tag_x", None)
            items.append(cur)
        cur = None

    def close_callout():
        nonlocal callout
        if callout:
            callout["box"]["blocks"] = callout["bb"].blocks
            if not callout["box"]["blocks"]:
                cur["_bb"].blocks.remove(callout["box"])
            callout = None

    def end_question():
        nonlocal in_question
        in_question = False
        q = cur["question"]
        if tm := TAIL_RE.search(q):
            mk, wd = marks_words(tm.group(1) + " " + (tm.group(2) or ""))
            cur["question"] = q[: tm.start()].strip()
            if mk is not None:
                cur["marks"] = mk
            if wd is not None:
                cur["word_limit"] = wd

    for idx, it in enumerate(lines):
        if isinstance(it, dict):                       # figure
            if cur is not None and figs is not None and not in_question:
                n = sum(1 for b in cur["_bb"].blocks if b["type"] == "figure") + 1
                fig = figs.save(it, f"{year}-{paper.lower()}-q{cur['q_no']:02d}{cur['part'] or ''}-f{n}")
                (callout["bb"] if callout else cur["_bb"]).figure(fig)
            continue
        ln: Line = it
        if ln.text.lstrip()[:1] in ("○", "\x90"):         # sub-bullet glyphs ('\x90' is a symbol-font diamond)
            ln = Line(**{**ln.__dict__, "text": re.sub(r"^\s*[○\x90]\s*", "\ty\t", ln.text)})
        text = clean(ln.text)
        plain = re.sub(r"</?b>", "", text)
        if PAGE_HEADER_RE.match(plain):
            continue

        # section banner (may wrap onto a second line: '... (Answer in 150' + 'words)')
        if SECTION_RE.match(plain) and ln.bold:
            finish()
            section = SECTION_RE.match(plain).group(1).upper()
            banner = plain
            sec_marks, sec_words = marks_words(banner)
            continue
        if banner is not None and cur is None and ln.bold and not Q_RE.match(plain) and banner.count("(") > banner.count(")"):
            banner += " " + plain
            m, w = marks_words(banner)
            sec_marks, sec_words = m if m is not None else sec_marks, w if w is not None else sec_words
            continue

        qm = Q_RE.match(plain) if ln.bold else None
        if qm is None and ln.bold and ln.x0 <= margin(ln) + 4 and not in_question:
            bm = BARE_Q_RE.match(plain)
            if bm:
                bno, bpart = int(bm.group(1)), next((g for g in bm.groups()[1:] if g), None)
                same_q_next_part = (cur is not None and bno == cur["q_no"] and bpart and cur["part"]
                                    and ord(bpart) == ord(cur["part"]) + 1)
                if (bno == expected_next or same_q_next_part) and question_follows(idx):
                    qm = bm
        pm = PART_RE.match(plain) if (ln.bold and cur is not None and not in_question and ln.x0 <= margin(ln) + 4) else None
        if pm and not question_follows(idx, 70):
            pm = None                    # '(a)'/'(b)' sub-headings inside an answer have no marks tag of their own
        if pm and cur["part"] is None and pm.group(1) == "b" and re.search(r"\(\s*a\s*\)", cur["question"]):
            cur["part"] = "a"            # 'Q3. ... (a) <quote>' then a bare '(b) <quote>': the first item was part (a)
        if pm and not (cur["part"] and ord(pm.group(1)) == ord(cur["part"]) + 1):
            pm = None
        if qm or pm:
            prev_no = cur["q_no"] if cur else None
            finish()
            if qm:
                no, part = int(qm.group(1)), next((g for g in qm.groups()[1:] if g), None)
                rest = plain[qm.end():]
            else:
                no, part, rest = prev_no, pm.group(1), plain[pm.end():]
            expected_next = no + 1
            cur = {"year": year, "paper": paper, "section": section, "q_no": no, "part": part,
                   "marks": sec_marks, "word_limit": sec_words, "question": clean(rest), "topic_tags": [],
                   "_bb": BlockBuilder(margin), "page_start": ln.page, "page_end": ln.page,
                   "needs_review": False, "review_reasons": []}
            banner = None
            in_question = True
            if (tm := TAIL_RE.search(cur["question"])):
                if cur["question"][: tm.start()].strip():
                    end_question()
                else:
                    mk, wd = marks_words(tm.group(1))
                    cur["marks"], cur["word_limit"] = mk if mk is not None else cur["marks"], wd or cur["word_limit"]
                    cur["question"] = ""
            continue
        if cur is None:
            continue
        cur["page_end"] = ln.page

        if in_question:
            if ANSWER_LABEL_RE.match(plain) or TAG_RE.match(plain) or plain.strip().rstrip(":").lower() in CALLOUTS:
                end_question()              # no tag printed: the question ends where the answer begins
            else:
                cur["question"] = clean(cur["question"] + " " + plain) if cur["question"] else clean(plain)
                if (tm := TAIL_RE.search(cur["question"])):
                    if cur["question"][: tm.start()].strip():
                        end_question()
                    else:               # '[Two questions: each with 5 marks, 100 words]' heads the sub-questions
                        mk, wd = marks_words(tm.group(1))
                        cur["marks"], cur["word_limit"] = mk if mk is not None else cur["marks"], wd or cur["word_limit"]
                        cur["question"] = ""
                continue

        if ANSWER_LABEL_RE.match(plain):
            close_callout()
            continue
        if re.match(r"^\s*Tags?\s*:\s*$", plain):
            continue                                     # an empty 'Tag:' label
        if tm := TAG_RE.match(plain):
            cur["_tag"] = tm.group(1)
            cur["_tag_x"] = ln.x0
            cur["topic_tags"] = [t.strip() for t in re.split(r"\s*;\s*", cur["_tag"]) if t.strip()]
            continue
        if cur.get("_tag") is not None:
            # a long tag wraps onto following lines at the same indent, until the box title or the answer
            if abs(ln.x0 - cur["_tag_x"]) < 3 and plain.strip().rstrip(":").lower() not in CALLOUTS:
                cur["_tag"] = clean(cur["_tag"] + " " + plain).rstrip(" .")
                cur["topic_tags"] = [t.strip() for t in re.split(r"\s*;\s*", cur["_tag"]) if t.strip()]
                continue
            cur["_tag"] = None
        low = plain.strip().rstrip(":").strip().lower()
        indented = ln.x0 > margin(ln) + 6
        if ln.bold and low in CALLOUTS:
            close_callout()
            box = {"type": "callout", "title": plain.strip().rstrip(":").strip(), "blocks": []}
            cur["_bb"].blocks.append(box)
            cur["_bb"].prev = None
            callout = {"box": box, "bb": BlockBuilder(lambda l: margin(l) + 9)}
            continue
        if callout and not indented:
            close_callout()
        bb = callout["bb"] if callout else cur["_bb"]
        # A heading is a bold line with extra space above it. A bold line straight under a heading continues it;
        # a bold line with normal spacing continues the paragraph or bullet above (bold run-on text).
        gap = ln.y0 - last_line.y1 if (last_line is not None and (last_line.page, last_line.col) == (ln.page, ln.col)) else 99
        whole_bold = ln.bold and not text.lstrip().startswith("<b>") and not BULLET_RE.match(ln.text)
        if whole_bold and head_state == "open" and gap <= 5 and bb.blocks and bb.blocks[-1]["type"] == "h":
            bb.blocks[-1]["text"] = clean(bb.blocks[-1]["text"] + " " + plain).rstrip(":").strip()
            last_line, head_state = ln, ("done" if plain.rstrip().endswith(":") else "open")
            continue
        if whole_bold and len(plain) < 90 and (gap > 5 or low in H2 or head_state == "done"):
            level = 2 if low in H2 else 3
            bb.blocks.append({"type": "h", "text": plain.strip().rstrip(":").strip(), "level": level})
            bb.prev = None
            # a heading that ends with ':' or is Introduction/Body/Conclusion is complete; others may wrap
            last_line, head_state = ln, ("done" if plain.rstrip().endswith(":") or level == 2 else "open")
            continue
        bb.add(ln)
        last_line, head_state = ln, None
    finish()

    # Some papers end with a list of all their questions ('[10 marks · 150 words] ...'): a repeat of a
    # question already seen, with no answer of its own, is dropped.
    seen, kept = {}, []
    for it in items:
        key = (it["q_no"], it["part"])
        if key in seen and len(it["answer_blocks"]) <= 1:
            seen[key]["_list_copies"] = seen[key].get("_list_copies", 0) + 1
            continue
        seen.setdefault(key, it)
        kept.append(it)
    items[:] = kept
    for it in items:
        it.pop("_list_copies", None)

    for it in items:
        if it["marks"] is None or it["word_limit"] is None:
            it["needs_review"] = True
            it["review_reasons"].append("marks_or_words_missing")
        if not it["answer_blocks"]:
            it["needs_review"] = True
            it["review_reasons"].append("empty_answer")
    return items
