"""Full CSAT build: PDF -> site/data/csat.json + site/data/img/csat/*.webp (+ excluded preference items).

Topic page ranges are found from the footer title printed on every page:
'<Topic>' for question pages, '<Topic>_Explanations' for explanation pages.

Usage:  python pipeline/build_csat.py            (writes site/data/, pipeline/work/csat_build_report.json)
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).parent))
from assemble import assemble_prelims          # noqa: E402
from pdftext import footer_title               # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PDF = ROOT / "source_pdfs" / "unacademy_English-Topicwise-Solved-CSAT-2011-2026.pdf"
DATA = ROOT / "site" / "data"
WORK = ROOT / "pipeline" / "work"

TOPICS = [  # (slug, name exactly as in the footer)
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
EXPLANATION_IMAGE_TOPICS = {"logical", "gma", "numeracy", "arithmetic", "geometry", "pcp", "tdtw", "di"}
EXPECTED_PER_YEAR = 80


def topic_ranges(doc) -> dict[str, tuple[range, range]]:
    pages: dict[str, list[int]] = {}
    for i in range(doc.page_count):
        t = " ".join(footer_title(doc[i]).split())
        if t:
            pages.setdefault(t, []).append(i + 1)
    out = {}
    for slug, name in TOPICS:
        q = pages.get(name)
        e = pages.get(name + "_Explanations")
        if not q or not e:
            raise SystemExit(f"Could not locate pages for topic {name!r}: q={q} e={e}")
        out[slug] = (range(min(q), max(q) + 1), range(min(e), max(e) + 1))
    return out


def main() -> int:
    doc = pymupdf.open(PDF)
    img_dir = DATA / "img" / "csat"
    if img_dir.exists():
        shutil.rmtree(img_dir)
    img_dir.mkdir(parents=True)
    WORK.mkdir(parents=True, exist_ok=True)

    review_dir = WORK / "review_img" / "csat"      # crops of every question/explanation for the dev review page
    review_dir.mkdir(parents=True, exist_ok=True)
    ranges = topic_ranges(doc)
    questions, passages, excluded, reports = [], [], [], {}
    for slug, name in TOPICS:
        qp, ep = ranges[slug]
        q, p, x, rep = assemble_prelims("csat", doc, slug, None, qp, ep, img_dir, f"csat-{slug}",
                                        explanation_images=slug in EXPLANATION_IMAGE_TOPICS, review_dir=review_dir)
        rep["q_pages"], rep["e_pages"] = [qp.start, qp.stop - 1], [ep.start, ep.stop - 1]
        questions += q
        passages += p
        excluded += x
        reports[slug] = rep
        print(f"{name:45s} q{qp.start}-{qp.stop - 1} e{ep.start}-{ep.stop - 1}: {len(q)} questions, "
              f"{len(p)} passages, {len(x)} excluded, {sum(1 for r in q if r['needs_review'])} flagged")

    junk = re.compile(r"\s*\(\s*C[S5]AT[^)]{0,8}\)\s*")   # stray year tags printed inside options, e.g. '(CSAT»ZOM)'
    for q in questions:
        for k, v in q["options"].items():
            q["options"][k] = junk.sub(" ", v).strip()

    # Source defects confirmed by eye (pipeline/known_issues.json): flagged, never "fixed".
    known = json.loads((Path(__file__).parent / "known_issues.json").read_text())["csat"]
    for q in questions:
        k = known.get(q["id"])
        if k and k["reason"] not in q["review_reasons"]:
            q["needs_review"] = True
            q["review_reasons"].append(k["reason"])
            if k["reason"] == "options_missing_in_source" and "option_count" in q["review_reasons"]:
                q["review_reasons"].remove("option_count")

    csat = {"exam": "csat", "schema_version": 1,
            "topics": [{"slug": s, "name": n, "order": i + 1, "chapters": []} for i, (s, n) in enumerate(TOPICS)],
            "passages": passages, "questions": questions}
    (DATA / "csat.json").write_text(json.dumps(csat, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (WORK / "csat_build_report.json").write_text(json.dumps(
        {"reports": reports, "excluded_preference": [x["id"] for x in excluded]}, indent=1), encoding="utf-8")
    print(f"TOTAL {len(questions)} questions, {len(passages)} passages, {len(excluded)} excluded (preference)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
