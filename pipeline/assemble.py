"""Pair parsed questions with explanations and produce schema records (schema.md section 3).

Shared by make_sample.py and the full per-book builds.
"""
from __future__ import annotations

import re

from blocks import blocks_to_plain
from prelims import FigureSaver, explanation_crop, parse_explanations, parse_questions

CONTINUES = {"the", "a", "an", "of", "to", "and", "or", "is", "are", "was", "by", "for", "with", "in", "on", "as",
             "that", "than", "from", "be", "their", "its", "which", "but", "so", "if", "then", "because"}


def looks_truncated(last: str) -> bool:
    """True only when the explanation visibly stops mid-sentence (most explanations simply lack a final full stop)."""
    if not last:
        return False
    if last.endswith((",", ":", "=", "(approximately)", "approximately")):
        return True
    w = re.findall(r"[A-Za-z]+$", last)
    return bool(w) and w[0].lower() in CONTINUES


def assemble_prelims(exam, doc, topic, chapter, qpages, epages, img_dir, id_prefix,
                     keep=None, explanation_images=False, review_dir=None):
    """Returns (questions, passages, excluded, report) for one topic/chapter.

    excluded: preference items (schema §7), never shipped.
    report:   numbering problems found while pairing (for validation_report.md).
    """
    rel = f"img/{exam}"
    figs = FigureSaver(doc, str(img_dir), rel)
    fig_prefix = id_prefix.replace(f"{exam}-", "", 1)
    qs, psgs, groups = parse_questions(doc, qpages, figs, fig_prefix)
    ex = parse_explanations(doc, epages, figs, fig_prefix)
    report = {"n_questions_parsed": len(qs), "n_explanations_parsed": len([k for k in ex if k != "_dupes"]),
              "dupe_question_nos": [], "dupe_explanation_nos": ex.pop("_dupes", []),
              "explanations_without_question": [], "passages_unknown_count": []}

    seen = {}
    for q in qs:
        if q["local_no"] in seen:
            report["dupe_question_nos"].append(q["local_no"])
        seen[q["local_no"]] = q
    report["explanations_without_question"] = sorted(set(ex) - set(seen))

    out_q, out_p, excluded = [], {}, []
    used_ids = set()
    for q in qs:
        if keep is not None and q["local_no"] not in keep:
            continue
        qid = f"{id_prefix}-{q['local_no']:03d}"
        if qid in used_ids:                          # duplicate printed number: keep both, flag both
            qid = f"{qid}-dup{sum(1 for i in used_ids if i.startswith(qid)) + 1}"
        used_ids.add(qid)
        e = ex.get(q["local_no"])
        if e and e["answer_kind"] == "preference":
            excluded.append({"id": qid, "question": q, "explanation": e})
            continue
        reasons = []
        opts = {k: q["options"][k] for k in sorted(q["options"])}
        n_figs = sum(1 for b in q["stem_blocks"] if b["type"] == "figure")
        if not opts and n_figs:
            # answer figures (a)-(d) are drawn inside the image: answer buttons carry the letter only
            opts = {k: "" for k in "abcd"}
            reasons.append("options_in_figure")
        elif q.get("_dupe_opts"):
            reasons.append("option_label_duplicated_in_source")   # e.g. '(a) .. (b) .. / (b) .. (d) ..': never guessed
        elif sorted(opts) != ["a", "b", "c", "d"] or any(not v for v in opts.values()):
            reasons.append("option_count")
        if q["year"] is None:
            reasons.append("year_missing")
        if q["local_no"] in report["dupe_question_nos"]:
            reasons.append("duplicate_question_no")
        if not q["stem_blocks"]:
            reasons.append("empty_stem")
        if e is None:
            reasons.append("no_explanation_entry")
            e = {"answer_kind": "none", "correct": None, "preference": None, "answer_raw": None,
                 "explanation_blocks": [], "e_page": None, "_regions": []}
        if e["answer_kind"] == "none":
            reasons.append("no_answer_letter")
        if e["answer_kind"] == "dropped":
            reasons.append("dropped_by_upsc")
        if looks_truncated(blocks_to_plain(e["explanation_blocks"][-1:]).strip()):
            reasons.append("explanation_may_be_truncated")
        exp_img = None
        if explanation_images and e["_regions"]:
            exp_img = explanation_crop(doc, e["_regions"], str(img_dir / f"{fig_prefix}-{q['local_no']:03d}-sol"), rel)
        q_img = None
        if explanation_images and q.get("_regions"):
            q_img = explanation_crop(doc, q["_regions"], str(img_dir / f"{fig_prefix}-{q['local_no']:03d}-q"), rel)
        if review_dir is not None:   # source crops for the dev review page (never shipped)
            if q.get("_regions"):
                explanation_crop(doc, q["_regions"], str(review_dir / f"{qid}-q"), "")
            if e["_regions"]:
                explanation_crop(doc, e["_regions"], str(review_dir / f"{qid}-e"), "")
        pid = None
        if q["passage_ref"] is not None:
            p = q["passage_ref"]
            pid = f"{id_prefix}-p{p['_key']}"
            if pid not in out_p:
                out_p[pid] = {"id": pid, "exam": exam, "topic": topic, "directions": p["directions"],
                              "blocks": p["blocks"], "question_ids": [],
                              "source": {"pdf": exam, "page_start": min(p["_pages"]), "page_end": max(p["_pages"])}}
                if p["_kind"] == "directions" and p["_count"] is None:
                    report["passages_unknown_count"].append(pid)
            out_p[pid]["question_ids"].append(qid)
            if p["_kind"] == "directions" and p["_count"] is None:
                reasons.append("passage_count_unknown")
        out_q.append({
            "id": qid, "exam": exam, "topic": topic, "chapter": chapter, "local_no": q["local_no"],
            "year": q["year"], "passage_id": pid, "stem_blocks": q["stem_blocks"], "options": opts,
            "answer_kind": e["answer_kind"], "correct": e["correct"], "preference": None,
            "answer_raw": e["answer_raw"], "explanation_blocks": e["explanation_blocks"],
            "explanation_image": exp_img, "question_image": q_img, "needs_review": bool(reasons), "review_reasons": reasons,
            "verified": None, "source": {"pdf": exam, "q_page": q["q_page"], "e_page": e["e_page"]},
        })
    # passages whose questions were all filtered out are dropped; passages with a declared count
    # that doesn't match the questions attached are reported
    for pid, p in out_p.items():
        src = next(x for x in psgs if f"{id_prefix}-p{x['_key']}" == pid)
        if src["_count"] is not None and keep is None and len(p["question_ids"]) != src["_count"]:
            report.setdefault("passage_count_mismatch", []).append((pid, src["_count"], len(p["question_ids"])))
    if keep is None:
        bad = [(g["page"], g["directions"][:60], g["count"], g["attached"]) for g in groups
               if g["count"] is not None and g["attached"] != g["count"]]
        if bad:
            report["directions_count_mismatch"] = bad
        orphan = [f"{id_prefix}-p{x['_key']}" for x in psgs if f"{id_prefix}-p{x['_key']}" not in out_p]
        if orphan:
            report["passages_without_questions"] = orphan
    return out_q, list(out_p.values()), excluded, report
