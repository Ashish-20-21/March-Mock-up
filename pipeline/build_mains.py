"""Full Mains build: PDF -> site/data/mains.json (+ site/data/img/mains/*.webp for figures).

Segmentation: each paper opens with a large-type banner '<year> UPSC MAINS GS PAPER <n> ANSWERS AND
EXPLANATION' on its true first page (56 banners). The contents (pp.4-6) is only a cross-check: it prints
the book's page number, usually the PDF page minus one. The small running header on other pages is stale
template text and is never used.

Usage:  python pipeline/build_mains.py      (writes site/data/, pipeline/work/mains_build_report.json)
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).parent))
from check_sources import EXPECTED, find       # noqa: E402
from mains import parse_mains                  # noqa: E402
from prelims import FigureSaver                # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
WORK = ROOT / "pipeline" / "work"
CONTENTS_PAGES = range(4, 7)
ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4}
PAPER_RE = re.compile(r"(\d{4}) UPSC MAINS GS PAPER (IV|III|II|I)\b")


def papers_from_contents(doc) -> list[dict]:
    """[{year, paper, start}] from the contents rows ('2026 UPSC MAINS GS PAPER I .... 7')."""
    out = []
    for pno in CONTENTS_PAGES:
        rows: dict[int, list] = {}
        for w in doc[pno - 1].get_text("words"):
            rows.setdefault(round(w[1]), []).append(w)
        for y in sorted(rows):
            ws = sorted(rows[y], key=lambda w: w[0])
            m = PAPER_RE.match(" ".join(w[4] for w in ws))
            nums = [w[4] for w in ws if w[0] > 450 and w[4].isdigit()]
            if m and nums:
                out.append({"year": int(m.group(1)), "paper": f"GS{ROMAN[m.group(2)]}", "start": int(nums[-1])})
    return out


def papers_from_banners(doc, first_page: int) -> list[dict]:
    starts = []
    for pno in range(first_page, doc.page_count + 1):
        big = " ".join(s["text"] for b in doc[pno - 1].get_text("dict")["blocks"] for l in b.get("lines", [])
                       for s in l["spans"] if s["size"] >= 20)
        if m := PAPER_RE.search(big):
            starts.append({"year": int(m.group(1)), "paper": f"GS{ROMAN[m.group(2)]}", "start": pno})
    for i, p in enumerate(starts):
        p["end"] = (starts[i + 1]["start"] - 1) if i + 1 < len(starts) else doc.page_count
    return starts


def infer_marks(items) -> int:
    """Fills marks / word limit the book did not print, from the paper's own pattern; always flagged.
    1. same paper and section, same word limit (or the section's usual value when the word limit is missing)
    2. the book-wide pattern for that kind of paper (GS I-III vs GS IV) in that era (2017+ / earlier)."""
    from collections import Counter
    def kind(i):
        return ("gs4" if i["paper"] == "GS4" else "gs13", i["year"] >= 2017)
    book: dict = {}
    for i in items:
        if i["marks"] is not None and i["word_limit"] is not None:
            book.setdefault(kind(i), Counter())[(i["word_limit"], i["marks"])] += 1
    n = 0
    for k, i in enumerate(items):
        if i["marks"] is not None and i["word_limit"] is not None:
            continue
        # neighbours in the same paper that agree with each other (and with what is printed) win
        prv = items[k - 1] if k > 0 and items[k - 1]["paper"] == i["paper"] and items[k - 1]["year"] == i["year"] else None
        nxt = items[k + 1] if k + 1 < len(items) and items[k + 1]["paper"] == i["paper"] and items[k + 1]["year"] == i["year"] else None
        if prv and nxt and (prv["word_limit"], prv["marks"]) == (nxt["word_limit"], nxt["marks"]) and None not in (prv["marks"], prv["word_limit"]) \
                and i["word_limit"] in (None, prv["word_limit"]) and i["marks"] in (None, prv["marks"]):
            i["word_limit"], i["marks"] = prv["word_limit"], prv["marks"]
            i["review_reasons"] = [r for r in i["review_reasons"] if r != "marks_or_words_missing"] + ["marks_inferred"]
            n += 1
            continue
        peers = Counter((j["word_limit"], j["marks"]) for j in items
                        if j["year"] == i["year"] and j["paper"] == i["paper"] and j["section"] == i["section"]
                        and j["marks"] is not None and j["word_limit"] is not None and j is not i)
        cands = [(w, m) for (w, m), _ in (peers.most_common() + book.get(kind(i), Counter()).most_common())
                 if (i["word_limit"] is None or w == i["word_limit"]) and (i["marks"] is None or m == i["marks"])]
        if not cands:
            continue
        w, m = cands[0]
        i["word_limit"], i["marks"] = w, m
        i["review_reasons"] = [r for r in i["review_reasons"] if r != "marks_or_words_missing"] + ["marks_inferred"]
        n += 1
    return n


def main() -> int:
    doc = pymupdf.open(find(EXPECTED["mains"][0]))
    toc = papers_from_contents(doc)
    papers = papers_from_banners(doc, min(p["start"] for p in toc))
    keys = [(p["year"], p["paper"]) for p in papers]
    if len(papers) != 56 or len(set(keys)) != 56 or len(toc) != 56:
        raise SystemExit(f"banners gave {len(papers)} papers ({len(set(keys))} distinct), contents {len(toc)}; expected 56")
    toc_start = {(p["year"], p["paper"]): p["start"] for p in toc}
    toc_diff = [f"{p['year']}-{p['paper']}: contents {toc_start[(p['year'], p['paper'])]}, banner p.{p['start']}"
                for p in papers if p["start"] - toc_start[(p["year"], p["paper"])] != 1]
    print("contents vs banners (other than the usual +1):", toc_diff or "none")

    img_dir = DATA / "img" / "mains"
    if img_dir.exists():
        shutil.rmtree(img_dir)
    figs = FigureSaver(doc, str(img_dir), "img/mains")
    items, report = [], {}
    for p in papers:
        got = parse_mains(doc, range(p["start"], p["end"] + 1), p["year"], p["paper"], figs)
        for it in got:
            it["id"] = f"mains-{p['year']}-{p['paper'].lower()}-q{it['q_no']:02d}{it['part'] or ''}"
            it["source"] = {"pdf": "mains", "page_start": it.pop("page_start"), "page_end": it.pop("page_end")}
        key = f"{p['year']}-{p['paper']}"
        report[key] = {"pages": [p["start"], p["end"]], "items": len(got),
                       "marks_total": sum(i["marks"] or 0 for i in got),
                       "missing_marks": [i["id"] for i in got if i["marks"] is None or i["word_limit"] is None]}
        items += got
    inferred = infer_marks(items)
    print(f"marks inferred for {inferred} questions (printed tag missing)")
    seen_ids: dict = {}
    for i in items:                 # the book prints one label twice in a paper (2016 GS IV '3b'): keep both, flag both
        if i["id"] in seen_ids:
            first = seen_ids[i["id"]]
            i["id"] += "-2"
            for x in (first, i):
                if "question_label_duplicated_in_source" not in x["review_reasons"]:
                    x["review_reasons"].append("question_label_duplicated_in_source")
        seen_ids.setdefault(i["id"], i)
    for i in items:
        i["needs_review"] = bool(set(i["review_reasons"]) - {"marks_inferred"})
    ids = [i["id"] for i in items]
    dupes = sorted({i for i in ids if ids.count(i) > 1})
    roman = ["I", "II", "III", "IV"]
    out = {"exam": "mains", "schema_version": 1,
           "papers": [{"year": p["year"], "paper": p["paper"], "title": f"{p['year']} GS Paper {roman[int(p['paper'][2]) - 1]}",
                       "pages": [p["start"], p["end"]]} for p in papers],
           "items": [{k: i[k] for k in ("id", "year", "paper", "section", "q_no", "part", "marks", "word_limit", "question",
                                        "answer_blocks", "topic_tags", "needs_review", "review_reasons", "source")} for i in items]}
    (DATA / "mains.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (WORK / "mains_build_report.json").write_text(json.dumps(
        {"papers": report, "duplicate_ids": dupes, "contents_vs_banners": toc_diff}, indent=1))
    print(f"TOTAL {len(items)} items in {len(papers)} papers; duplicate ids: {dupes}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
