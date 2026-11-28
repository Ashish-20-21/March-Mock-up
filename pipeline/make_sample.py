"""Build the hand-checked sample bundle (schema.md 'Sample') from fixed pages of the three books.

Usage:  python pipeline/make_sample.py
Output: samples/sample-bundle/{manifest,csat,gs1,mains,search}.json + img/   (git-ignored: contains book text)
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).parent))
from blocks import blocks_to_plain                       # noqa: E402
from mains import parse_mains                            # noqa: E402
from prelims import FigureSaver, explanation_crop, parse_explanations, parse_questions  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "source_pdfs"
OUT = ROOT / "samples" / "sample-bundle"
PDF = {
    "csat": SRC / "unacademy_English-Topicwise-Solved-CSAT-2011-2026.pdf",
    "gs1": SRC / "unacademy_Topicwise-Solved-Paper-I-GS-2013-–-2026.pdf",
    "mains": SRC / "unacademy_MAINS-PAPER-GS-YEAR-WISE_v7.pdf",
}

CSAT_TOPICS = [  # (slug, name) in book order; page ranges come from the contents page
    ("comprehension", "Comprehension"),
    ("interpersonal", "Interpersonal Skills, Communication Skills"),
    ("logical", "Logical Reasoning and Analytical Ability"),
    ("decision", "Decision-Making and Problem-Solving"),
    ("gma", "General Mental Ability"),
    ("numeracy", "Basic Numeracy"),
    ("arithmetic", "Arithmetic"),
    ("geometry", "Geometry & Mensuration"),
    ("pcp", "Permutation, Combination & Probability"),
    ("tdtw", "Time and Distance & Time and Work"),
    ("di", "Data Interpretation"),
]
# Topics whose printed explanations are maths-heavy: also ship an image of the printed solution.
EXPLANATION_IMAGE_TOPICS = {"logical", "gma", "numeracy", "arithmetic", "geometry", "pcp", "tdtw", "di"}

# (topic, question pages, explanation pages, local numbers to keep)
CSAT_PICKS = [
    ("comprehension", range(5, 6), range(87, 88), [1, 2, 3]),
    ("logical", range(137, 138), range(171, 172), [90, 91]),
    ("decision", range(190, 191), range(194, 195), [1]),   # 2026 item with a real key (Q5-25 are excluded: see schema §7)
    ("numeracy", range(221, 222), range(236, 237), [1]),
    ("di", range(313, 314), range(323, 324), [3, 4, 5]),
]
GS_PICK = ("modern-india", "Modern India", 2, "Indian Renaissance and Reform Movements",
           range(11, 12), range(12, 13), [1, 2, 3, 5, 7])
MAINS_PICK = (2026, "GS1", range(8, 11), [1, 2])


def build_prelims(exam, doc, topic, chapter, qpages, epages, keep, img_dir, id_prefix):
    rel = f"img/{exam}"
    figs = FigureSaver(doc, str(img_dir), rel)
    fig_prefix = id_prefix.replace(f"{exam}-", "", 1)
    qs, psgs = parse_questions(doc, qpages, figs, fig_prefix)
    ex = parse_explanations(doc, epages, figs, fig_prefix)
    out_q, out_p = [], {}
    for q in qs:
        if q["local_no"] not in keep:
            continue
        if ex.get(q["local_no"], {}).get("answer_kind") == "preference":
            continue   # never shipped to the site (schema §7); see export_preference.py
        qid = f"{id_prefix}-{q['local_no']:03d}"
        e = ex.get(q["local_no"])
        reasons = []
        opts = {k: q["options"][k] for k in sorted(q["options"])}
        if sorted(opts) != ["a", "b", "c", "d"]:
            reasons.append("option_count")
        if q["year"] is None:
            reasons.append("year_missing")
        if e is None:
            reasons.append("no_explanation_entry")
            e = {"answer_kind": "none", "correct": None, "preference": None, "answer_raw": None,
                 "explanation_blocks": [], "e_page": None, "_regions": []}
        if e["answer_kind"] == "none":
            reasons.append("no_answer_letter")
        last_text = blocks_to_plain(e["explanation_blocks"][-1:]).strip()
        if last_text and not last_text.endswith((".", "?", "!", ")", "”", '"', "%")) and not last_text[-1].isdigit():
            reasons.append("explanation_may_be_truncated")
        exp_img = None
        if exam == "csat" and topic in EXPLANATION_IMAGE_TOPICS and e["_regions"]:
            exp_img = explanation_crop(doc, e["_regions"], str(img_dir / f"{fig_prefix}-{q['local_no']:03d}-sol"), rel)
        pid = None
        if q["passage_ref"] is not None:
            p = q["passage_ref"]
            pid = f"{id_prefix}-p{p['_key']}"
            if pid not in out_p:
                out_p[pid] = {"id": pid, "exam": exam, "topic": topic, "directions": p["directions"],
                              "blocks": p["blocks"], "question_ids": [],
                              "source": {"pdf": exam, "page_start": min(p["_pages"]), "page_end": max(p["_pages"])}}
            out_p[pid]["question_ids"].append(qid)
        out_q.append({
            "id": qid, "exam": exam, "topic": topic, "chapter": chapter, "local_no": q["local_no"],
            "year": q["year"], "passage_id": pid, "stem_blocks": q["stem_blocks"], "options": opts,
            "answer_kind": e["answer_kind"], "correct": e["correct"], "preference": e["preference"],
            "answer_raw": e["answer_raw"], "explanation_blocks": e["explanation_blocks"],
            "explanation_image": exp_img, "needs_review": bool(reasons), "review_reasons": reasons,
            "verified": None, "source": {"pdf": exam, "q_page": q["q_page"], "e_page": e["e_page"]},
        })
    return out_q, list(out_p.values())


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "img" / "csat").mkdir(parents=True)
    (OUT / "img" / "gs1").mkdir(parents=True)

    # ---- CSAT
    doc = pymupdf.open(PDF["csat"])
    csat_q, csat_p = [], []
    for topic, qp, ep, keep in CSAT_PICKS:
        q, p = build_prelims("csat", doc, topic, None, qp, ep, keep, OUT / "img" / "csat", f"csat-{topic}")
        csat_q += q
        csat_p += p
    # Known source defect, confirmed by eye on p.221: the book prints '6129 × 7307' for 6^129 × 7^307.
    # Known source defect, confirmed by eye on p.323: the printed DI Q5 solution stops at
    # 'So, their ratio (approximately)'; the auto-check misses it because the text ends in ')'.
    manual = {"csat-numeracy-001": "stem_exponent_lost_in_source",
              "csat-di-005": "explanation_may_be_truncated"}
    for q in csat_q:
        if q["id"] in manual and manual[q["id"]] not in q["review_reasons"]:
            q["needs_review"] = True
            q["review_reasons"].append(manual[q["id"]])
    csat = {"exam": "csat", "schema_version": 1,
            "topics": [{"slug": s, "name": n, "order": i + 1, "chapters": []} for i, (s, n) in enumerate(CSAT_TOPICS)],
            "passages": csat_p, "questions": csat_q}

    # ---- GS Paper I
    gdoc = pymupdf.open(PDF["gs1"])
    subj, subj_name, ch_no, ch_name, qp, ep, keep = GS_PICK
    gs_q, gs_p = build_prelims("gs1", gdoc, subj, ch_no, qp, ep, keep, OUT / "img" / "gs1", f"gs1-{subj}-c{ch_no:02d}")
    gs1 = {"exam": "gs1", "schema_version": 1,
           "topics": [{"slug": subj, "name": subj_name, "order": 1,
                       "chapters": [{"no": ch_no, "slug": "indian-renaissance-and-reform-movements", "name": ch_name}]}],
           "passages": gs_p, "questions": gs_q}

    # ---- Mains
    mdoc = pymupdf.open(PDF["mains"])
    year, paper, pages, keep = MAINS_PICK
    items = [i for i in parse_mains(mdoc, pages, year, paper) if i["q_no"] in keep]
    for it in items:
        it["id"] = f"mains-{year}-{paper.lower()}-q{it['q_no']:02d}"
        it["topic_tags"] = []
        it["source"] = {"pdf": "mains", "page_start": it.pop("page_start"), "page_end": it.pop("page_end")}
    order = ["id", "year", "paper", "section", "q_no", "marks", "word_limit", "question", "answer_blocks",
             "topic_tags", "needs_review", "review_reasons", "source"]
    items = [{k: it[k] for k in order} for it in items]
    mains = {"exam": "mains", "schema_version": 1,
             "papers": [{"year": year, "paper": paper, "title": f"{year} GS Paper I"}], "items": items}

    # ---- search + manifest
    docs = []
    for q in csat_q + gs_q:
        txt = blocks_to_plain(q["stem_blocks"]) + " " + " ".join(q["options"].values())
        docs.append([q["id"], q["exam"], " ".join(txt.lower().split())])
    for it in items:
        docs.append([it["id"], "mains", " ".join(it["question"].lower().split())])

    def topic_counts(qs, topics):
        return [{"slug": t["slug"], "name": t["name"], "questions": sum(1 for q in qs if q["topic"] == t["slug"])}
                for t in topics]

    def years(qs):
        ys = [q["year"] for q in qs if q["year"]]
        return [min(ys), max(ys)] if ys else []

    now = datetime.now(timezone(timedelta(hours=5, minutes=30)))
    manifest = {
        "schema_version": 1, "bundle_version": f"sample-{now:%Y-%m-%d}", "generated_at": now.isoformat(timespec="seconds"),
        "exams": {
            "csat": {"file": "csat.json", "kind": "prelims", "title": "CSAT (Paper II)", "questions": len(csat_q),
                     "passages": len(csat_p), "years": years(csat_q), "topics": topic_counts(csat_q, csat["topics"])},
            "gs1": {"file": "gs1.json", "kind": "prelims", "title": "GS Paper I", "questions": len(gs_q),
                    "passages": len(gs_p), "years": years(gs_q), "topics": topic_counts(gs_q, gs1["topics"])},
            "mains": {"file": "mains.json", "kind": "mains", "title": "Mains GS I–IV", "items": len(items),
                      "papers": [{"year": year, "paper": paper, "items": len(items)}]},
        },
        "search": "search.json",
    }
    for name, data in [("csat", csat), ("gs1", gs1), ("mains", mains), ("manifest", manifest),
                       ("search", {"v": 1, "docs": docs})]:
        (OUT / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")

    # drop crops made for neighbouring questions that aren't in the sample
    used = set()
    for name in ("csat", "gs1"):
        used |= set(__import__("re").findall(r'img/[a-z0-9/._-]+\.webp', (OUT / f"{name}.json").read_text()))
    for f in (OUT / "img").rglob("*.webp"):
        if str(f.relative_to(OUT)) not in used:
            f.unlink()

    # zip, exactly as the real pipeline will ship it
    zpath = shutil.make_archive(str(OUT.parent / "sample-data-bundle"), "zip", OUT)
    print(f"CSAT {len(csat_q)} questions, {len(csat_p)} passages | GS {len(gs_q)} | Mains {len(items)}")
    print("flags:", [(q["id"], q["review_reasons"]) for q in csat_q + gs_q if q["needs_review"]])
    print("zip:", zpath, os.path.getsize(zpath) // 1024, "KB")


if __name__ == "__main__":
    main()
