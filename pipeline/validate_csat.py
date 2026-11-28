"""Validation + answer-key verification for CSAT (brief section 4). Writes pipeline/reports/csat_validation_report.md.

The report holds IDs, counts and reason codes only (no book text), so it is safe to commit.

Checks
  1 structural   options a-d, answer present, numbering continuous, every answer has a question and vice versa
  2 pairing      the explanation's own words ("correct option is (c)") vs the stored letter;
                 numeric answers: does the explanation contain the chosen option's value (or another option's)?
                 word overlap with the own question vs the neighbouring questions (numbering offset detector)
  3 second read  OCR of the rendered explanation pages (pipeline/ocr_answers.py) vs the stored letter
  5 distribution answer letters per year
"""
from __future__ import annotations

import collections
import glob
import json
import re
import sys
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).parent))
from blocks import blocks_to_plain  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data" / "csat.json"
BUILD = ROOT / "pipeline" / "work" / "csat_build_report.json"
OUT = ROOT / "pipeline" / "reports" / "csat_validation_report.md"
QUEUE = ROOT / "pipeline" / "reports" / "csat_review_queue.json"
PDF = ROOT / "source_pdfs" / "unacademy_English-Topicwise-Solved-CSAT-2011-2026.pdf"
EXPECTED_PER_YEAR = 80

STOP = set("""the and that this with from have been were which their there they them what when where will would
could should about into than then also only such more most other these those your over under after before
being does each many much some very following given statement statements passage option options correct
answer explanation hence therefore because since thus here following select code below above both none""".split())

SELF_REF = [
    re.compile(r"\b(?:correct|right)\s+(?:option|answer|choice)\s+(?:is|will be|would be)\s*:?\s*(?:option\s*)?\(?([a-d])\)", re.I),
    re.compile(r"\boption\s*\(([a-d])\)\s*is\s+(?:the\s+)?(?:correct|right)\b(?!\s*(?:statement))", re.I),
    re.compile(r"\banswer\s+is\s*:?\s*(?:option\s*)?\(([a-d])\)", re.I),
    re.compile(r"\bhence,?\s*(?:the\s+)?(?:option\s*)?\(([a-d])\)\s*(?:is\s+(?:the\s+)?correct)?", re.I),
]
NUM = re.compile(r"(?<![\w.])(\d[\d,]*(?:\.\d+)?)(?!\w|\.\d)")


def words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z][a-z\-]{3,}", text.lower()) if w not in STOP}


def numbers(text: str) -> set[str]:
    return {n.replace(",", "").rstrip(".") for n in NUM.findall(text)}


def raw_tag_counts(build):
    """Independent count of '(CSAT-YYYY)' tags on each topic's question pages (from the text layer, no parsing)."""
    doc = pymupdf.open(PDF)
    tag = re.compile(r"\(\s*CSAT\s*[-–]?\s*((?:19|20)\d{2})\s*\)")
    out = {}
    for topic, rep in build["reports"].items():
        a, b = rep["q_pages"]
        out[topic] = sum(len(tag.findall(doc[p - 1].get_text())) for p in range(a, b + 1))
    return out


def main() -> int:
    d = json.loads(DATA.read_text())
    build = json.loads(BUILD.read_text())
    qs = d["questions"]
    topics = [t["slug"] for t in d["topics"]]
    tname = {t["slug"]: t["name"] for t in d["topics"]}
    passages = {p["id"]: p for p in d["passages"]}
    excluded = build["excluded_preference"]
    by_topic = collections.defaultdict(list)
    for q in qs:
        by_topic[q["topic"]].append(q)
    for t in by_topic:
        by_topic[t].sort(key=lambda q: q["local_no"])

    L = []                      # report lines
    queue = collections.defaultdict(set)   # id -> reasons (for the review page)
    for q in qs:
        for r in q["review_reasons"]:
            queue[q["id"]].add(r)

    # ------------------------------------------------------------- 1. counts
    tags = raw_tag_counts(build)
    L += ["# CSAT validation report", "",
          f"Source: `{PDF.name}` · data: `site/data/csat.json` (schema v{d['schema_version']})", "",
          "## 1. Counts", "",
          "| topic | pages (q / expl) | year tags in PDF | questions parsed | explanations parsed | on website | excluded (preference) |",
          "|---|---|---:|---:|---:|---:|---:|"]
    ex_by_topic = collections.Counter(x.split("-")[1] for x in excluded)
    tot = collections.Counter()
    for t in topics:
        rep = build["reports"][t]
        row = (tags[t], rep["n_questions_parsed"], rep["n_explanations_parsed"], len(by_topic[t]), ex_by_topic[t])
        tot.update(dict(zip("abcde", row)))
        L.append(f"| {tname[t]} | {rep['q_pages'][0]}–{rep['q_pages'][1]} / {rep['e_pages'][0]}–{rep['e_pages'][1]} | "
                 + " | ".join(str(x) for x in row) + " |")
    L.append(f"| **Total** | | **{tot['a']}** | **{tot['b']}** | **{tot['c']}** | **{tot['d']}** | **{tot['e']}** |")
    L.append("")
    L.append("Year tags are counted straight from the page text, independently of the parser. A tag can be missing or "
             "malformed in print (see `year_missing` below), so the tag column can be slightly lower than the parsed column.")
    L.append("")

    # per-year
    per_year = collections.Counter(q["year"] for q in qs)
    # excluded items' years from the build report are not stored; read them from the export if present
    ex_years = collections.Counter()
    exp_md = ROOT / "dist" / "CSAT_Decision_Making_preference_questions.md"
    if exp_md.exists():
        ex_years.update(int(y) for y in re.findall(r"\(CSAT (\d{4})\)", exp_md.read_text()))
    years = sorted(y for y in set(per_year) | set(ex_years) if y)
    L += ["### Per year (expected 80 per paper)", "", "| year | on website | excluded | total | vs 80 |", "|---|---:|---:|---:|---:|"]
    for y in years:
        total = per_year[y] + ex_years[y]
        L.append(f"| {y} | {per_year[y]} | {ex_years[y] or ''} | {total} | {total - EXPECTED_PER_YEAR:+d} |")
    if per_year[None]:
        L.append(f"| (no year) | {per_year[None]} | | {per_year[None]} | |")
    L.append("")

    # ------------------------------------------------------------- structural
    L += ["## 2. Structural checks", ""]
    for t in topics:
        rep = build["reports"][t]
        nos = [q["local_no"] for q in by_topic[t]] + [int(x.split("-")[2]) for x in excluded if x.split("-")[1] == t]
        gaps = sorted(set(range(1, max(nos) + 1)) - set(nos)) if nos else []
        issues = {k: v for k, v in rep.items() if v and k in ("dupe_question_nos", "dupe_explanation_nos",
                  "explanations_without_question", "passages_unknown_count")}
        if rep.get("directions_count_mismatch"):   # page + stated/attached counts only (no book text in reports)
            issues["directions_count_mismatch"] = [f"p.{p}: says {c}, attached {a}" for p, _t, c, a in rep["directions_count_mismatch"]]
        if gaps:
            issues["numbering_gaps"] = gaps
        if issues:
            L.append(f"- **{tname[t]}**: {json.dumps(issues)}")
    dup_ids = [k for k, v in collections.Counter(q["id"] for q in qs).items() if v > 1]
    L.append(f"- Duplicate IDs: {dup_ids or 'none'}")
    L.append(f"- Every topic numbers 1..N with no gaps: "
             f"{'yes' if not any('numbering_gaps' in l for l in L) else 'no (see above)'}")
    L.append("")

    reasons = collections.Counter(r for q in qs for r in q["review_reasons"])
    L += ["### Flags raised while parsing", "", "| reason | count | IDs |", "|---|---:|---|"]
    for r, n in reasons.most_common():
        ids = [q["id"].replace("csat-", "") for q in qs if r in q["review_reasons"]]
        L.append(f"| `{r}` | {n} | {', '.join(ids[:40])}{' …' if len(ids) > 40 else ''} |")
    L.append("")

    # ------------------------------------------------------------- 2. pairing
    selfref_mismatch, value_mismatch, value_missing, offset_suspects, low_overlap = [], [], [], [], []
    qwords, ewords = {}, {}
    for q in qs:
        side = blocks_to_plain(q["stem_blocks"]) + " " + " ".join(q["options"].values())
        if q["passage_id"]:
            side += " " + blocks_to_plain(passages[q["passage_id"]]["blocks"])
        qwords[q["id"]] = words(side)
        ewords[q["id"]] = words(blocks_to_plain(q["explanation_blocks"]))
        if q["answer_kind"] != "single":
            continue
        etext = blocks_to_plain(q["explanation_blocks"])
        named = {m.group(1).lower() for rx in SELF_REF for m in rx.finditer(etext)}
        if named and q["correct"] not in named:
            selfref_mismatch.append((q["id"], q["correct"], "".join(sorted(named))))
            queue[q["id"]].add("explanation_names_other_option")
        # numeric options: does the explanation END on another option's value? (its last number is the result)
        opt_nums = {k: numbers(v) for k, v in q["options"].items()}
        if not named and all(len(v) == 1 for v in opt_nums.values()) and len({next(iter(v)) for v in opt_nums.values()}) == 4:
            val = {k: next(iter(v)) for k, v in opt_nums.items()}
            seq = [n.replace(",", "").rstrip(".") for n in NUM.findall(etext)]
            last = seq[-1] if seq else None
            if last is None or last not in val.values():
                value_missing.append(q["id"])
            elif last != val[q["correct"]]:
                other = [k for k, v in val.items() if v == last][0]
                value_mismatch.append((q["id"], q["correct"], val[q["correct"]], other))
                queue[q["id"]].add("explanation_ends_on_other_option_value")

    def ov(eid, qid):
        e = ewords[eid]
        return len(e & qwords[qid]) / len(e) if len(e) >= 6 else None

    for t in topics:
        lst = by_topic[t]
        for i, q in enumerate(lst):
            own = ov(q["id"], q["id"])
            if own is None:
                continue
            nb = [ov(q["id"], lst[j]["id"]) for j in (i - 1, i + 1) if 0 <= j < len(lst) and lst[j]["passage_id"] != q["passage_id"] or (0 <= j < len(lst) and not q["passage_id"])]
            nb = [x for x in nb if x is not None]
            if own < 0.08 and t in ("comprehension", "interpersonal", "decision"):
                low_overlap.append(q["id"])
            if nb and max(nb) > own + 0.25 and max(nb) > 2 * own:
                offset_suspects.append((q["id"], round(own, 2), round(max(nb), 2)))
                queue[q["id"]].add("explanation_fits_neighbour_better")

    L += ["## 3. Answer-key verification", "",
          "### 3a. Explanation names a different option", "",
          "The explanation text says e.g. \"the correct option is (c)\" or \"Hence, option (c) is correct\", but the stored letter differs.", ""]
    L += [f"- `{a}`: stored **{b}**, explanation names **{c}**" for a, b, c in selfref_mismatch] or ["- none"]
    L += ["", "### 3b. Numeric answers: the explanation's final number is another option's value", ""]
    L += [f"- `{a}`: stored **{b}** (= {c}); explanation ends on option {o}'s value" for a, b, c, o in value_mismatch] or ["- none"]
    L += ["", f"(Numeric questions whose explanation does not end on any option value, so the check is inconclusive: {len(value_missing)}.)", ""]
    L += ["### 3c. Numbering-offset detector", "",
          "For each explanation, how many of its content words occur in its own question vs. the neighbouring questions. "
          "A run of explanations that fit their neighbour better is the classic \"all answers off by one\" fault.", ""]
    L += [f"- `{a}`: own {b}, neighbour {c}" for a, b, c in offset_suspects] or ["- none"]
    runs = []
    ids = [x[0] for x in offset_suspects]
    L += ["", f"Longest run of consecutive suspects: {max_run(ids, by_topic)}", ""]

    # ------------------------------------------------------------- 3. OCR second reader
    ocr = []
    for f in glob.glob(str(ROOT / "pipeline" / "work" / "ocr_csat_*.json")):
        ocr += json.loads(Path(f).read_text())
    page_topic = {}
    for t, rep in build["reports"].items():
        for p in range(rep["e_pages"][0], rep["e_pages"][1] + 1):
            page_topic[p] = t
    ocr_map = collections.defaultdict(set)
    for r in ocr:
        t = page_topic.get(r["page"])
        if t:
            ocr_map[(t, r["no"])].add(r["letter"])
    agree = disagree = missing = 0
    dis = []
    for q in qs:
        got = ocr_map.get((q["topic"], q["local_no"]))
        if not got:
            missing += 1
            continue
        if q["answer_kind"] == "single" and q["correct"] in got:
            agree += 1
        elif q["answer_kind"] == "none" and got - {"pref"}:
            dis.append((q["id"], None, ",".join(sorted(got))))
            disagree += 1
            queue[q["id"]].add("ocr_found_letter_parser_did_not")
        else:
            dis.append((q["id"], q["correct"], ",".join(sorted(got))))
            disagree += 1
            queue[q["id"]].add("ocr_disagrees")
    pref_ok = sum(1 for x in excluded if "pref" in ocr_map.get((x.split("-")[1], int(x.split("-")[2])), set()))
    L += ["### 3d. Independent second reader (OCR of the rendered pages)", "",
          f"Tesseract read {len(ocr)} answer lines from page images of {len({r['page'] for r in ocr})} explanation pages, without using the PDF text layer.", "",
          f"- agree with stored letter: **{agree}**",
          f"- disagree: **{disagree}**",
          f"- OCR could not read an answer line (no comparison possible): {missing}",
          f"- preference items: OCR also sees \"More preferred\" for {pref_ok} of {len(excluded)}", ""]
    if dis:
        L += ["| id | stored | OCR read |", "|---|---|---|"] + [f"| `{a}` | {b} | {c} |" for a, b, c in dis]
    L.append("")

    # ------------------------------------------------------------- 5. distribution
    L += ["### 3e. Answer-letter distribution per year", "", "| year | a | b | c | d | none | max share |", "|---|---:|---:|---:|---:|---:|---:|"]
    dist_flag = []
    for y in years:
        c = collections.Counter(q["correct"] or "none" for q in qs if q["year"] == y)
        n = sum(c.values())
        share = max(c[k] for k in "abcd") / n if n else 0
        if share > 0.45:
            dist_flag.append(y)
        L.append(f"| {y} | {c['a']} | {c['b']} | {c['c']} | {c['d']} | {c['none']} | {share:.0%} |")
    L += ["", f"Years where one letter exceeds 45%: {dist_flag or 'none'}", ""]

    # ------------------------------------------------------------- watermark
    blob = DATA.read_text()
    wm = re.findall(r"Freepdfhall|Click here -@|search on TG", blob)
    L += ["## 4. Watermark scan", "", f"Occurrences of watermark text in csat.json: **{len(wm)}**", ""]

    # ------------------------------------------------------------- summary + queue
    L += ["## 5. Review queue", "",
          f"{len(queue)} questions carry at least one flag. The full list (id → reasons) is `pipeline/reports/csat_review_queue.json`. "
          "The dev review page (Phase 2) will read it.", ""]
    rc = collections.Counter(r for v in queue.values() for r in v)
    L += [f"- `{r}`: {n}" for r, n in rc.most_common()]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    QUEUE.write_text(json.dumps({k: sorted(v) for k, v in sorted(queue.items())}, indent=1), encoding="utf-8")
    print(f"report -> {OUT}  ({len(queue)} in review queue; OCR agree {agree} / disagree {disagree} / missing {missing})")
    return 0


def max_run(ids, by_topic):
    s = set(ids)
    best = 0
    for lst in by_topic.values():
        run = 0
        for q in lst:
            run = run + 1 if q["id"] in s else 0
            best = max(best, run)
    return best


if __name__ == "__main__":
    sys.exit(main())
