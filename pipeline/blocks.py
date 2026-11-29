"""Turn cleaned PDF lines into schema content blocks (see schema.md section 2).

Used for stems, passages, explanations and Mains answers. Keeps the rules in one place:
  * paragraph breaks come from vertical gaps, column/page changes and bold lead-ins
  * the symbol-font bullet that extracts as 'y<TAB>' becomes a `ul` item
  * numbered/roman statements become `ol` items with their printed label kept
"""
from __future__ import annotations

import re

from pdftext import Line

BULLET_RE = re.compile(r"^\s*y(?:\t|\s+(?=<b>|[A-Z]))\s*")                      # '\ty\t' symbol bullet (never a real word: it's followed by a TAB)
# A list label is followed by a layout TAB in this book ('1.<TAB>text', 'II.<TAB> text'). Ordinary prose that happens
# to start a line with 'B. A is 10 km ...' has a plain space, so it is not a list item.
OL_RE = re.compile(r"^\s*((?:\d{1,2})|(?:[IVX]{1,4})|(?:[A-D]))\.\t\s*(?=\S)")
OL_INNER = re.compile(r"\t\s*((?:\d{1,2})|(?:[IVX]{1,4})|(?:[A-D]))\.\t\s*")   # 2nd item on the same row (statement grids)
PARA_GAP = 1.5          # pt between one line's bottom and the next line's top that starts a new paragraph
TERMINAL = (".", "?", ":", ";", "!", ")", "”", "\"")


def clean(text: str) -> str:
    """Normalise whitespace in one line of text (tabs come from PDF layout, not content)."""
    t = text.replace("­", "").replace("\u200b", "").replace("\ufeff", "").replace("\t", " ")
    t = re.sub(r"[  ]{2,}", " ", t)
    return t.strip()


def join(a: str, b: str) -> str:
    """Join two wrapped lines. A trailing hyphen is kept with no space ('SARS-' + 'CoV-2' -> 'SARS-CoV-2')."""
    if not a:
        return b
    if a.endswith("-") and not a.endswith(" -"):
        return a + b
    return a + " " + b


class BlockBuilder:
    """Feed lines (and figures) in reading order; read `.blocks` at the end."""

    def __init__(self, margin_of):
        self.blocks: list[dict] = []
        self.margin_of = margin_of        # callable(Line) -> left margin x of that line's column
        self.prev: Line | None = None
        self._item_x: float | None = None  # indent (x0 minus column margin) of the current list item's first line

    def _new_para(self, ln: Line) -> bool:
        p = self.prev
        if p is None:
            return True
        if (p.page, p.col) != (ln.page, ln.col):
            # column/page break: continue the paragraph only if the last one clearly didn't end
            return clean(p.text).endswith(TERMINAL)
        if ln.y0 - p.y1 > PARA_GAP:
            return True
        return ln.text.lstrip().startswith("<b>")

    def figure(self, fig: dict) -> None:
        self.blocks.append(fig)
        self.prev = None
        self._item_x = None

    def add(self, ln: Line) -> None:
        raw = ln.text
        text = clean(raw)
        if not text:
            return
        last = self.blocks[-1] if self.blocks else None

        if BULLET_RE.match(raw):
            item = clean(BULLET_RE.sub("", raw))
            if last and last["type"] == "ul":
                last["items"].append(item)
            else:
                self.blocks.append({"type": "ul", "items": [item]})
            self._item_x = ln.x0 - self.margin_of(ln)
        elif (m := OL_RE.match(raw)) and ln.x0 > self.margin_of(ln) + 8:
            parts = OL_INNER.split(raw[m.end():])          # [text1, label2, text2, ...]
            items = [{"label": m.group(1), "text": clean(parts[0])}]
            items += [{"label": parts[i], "text": clean(parts[i + 1])} for i in range(1, len(parts) - 1, 2)]
            if last and last["type"] == "ol":
                last["items"].extend(items)
            else:
                self.blocks.append({"type": "ol", "items": items})
            self._item_x = ln.x0 - self.margin_of(ln)
        elif last and last["type"] in ("ul", "ol") and self._item_x is not None and ln.x0 - self.margin_of(ln) > self._item_x + 8 \
                and not (self.prev and ln.y0 - self.prev.y1 > 45 and (self.prev.page, self.prev.col) == (ln.page, ln.col)):
            # hanging-indent continuation of the current list item
            if last["type"] == "ul":
                last["items"][-1] = join(last["items"][-1], text)
            else:
                last["items"][-1]["text"] = join(last["items"][-1]["text"], text)
        elif last and last["type"] == "p" and not self._new_para(ln):
            last["text"] = join(last["text"], text)
        else:
            self.blocks.append({"type": "p", "text": text})
            self._item_x = None
        self.prev = ln


def blocks_to_plain(blocks: list[dict]) -> str:
    """Plain text of blocks (markup stripped), for search and overlap checks."""
    out = []
    for b in blocks:
        if b["type"] in ("p", "h"):
            out.append(b["text"])
        elif b["type"] == "ul":
            out.extend(b["items"])
        elif b["type"] == "ol":
            out.extend(f'{i["label"]}. {i["text"]}' for i in b["items"])
        elif b["type"] == "callout":
            out.append(blocks_to_plain(b["blocks"]))
        elif b["type"] == "table":
            out.extend(" ".join(r) for r in b["rows"])
    return re.sub(r"</?(b|sup|sub)>", "", "\n".join(out))
