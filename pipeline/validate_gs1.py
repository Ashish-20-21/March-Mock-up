"""Validation + answer-key verification for GS Paper I (brief section 4).

    python pipeline/ocr_answers.py gs1 10 372    # independent OCR reading of answer letters (once)
    python pipeline/validate_gs1.py              # -> pipeline/reports/gs1_validation_report.md + gs1_review_queue.json

The report holds IDs, counts and letters only (no book text), so it can be committed.
"""
from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).parent))
from blocks import blocks_to_plain                                   # noqa: E402
from check_sources import EXPECTED, find                             # noqa: E402
from validate_csat import SELF_REF, words, max_run                   # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data" / "gs1.json"
BUILD = ROOT / "pipeline" / "work" / "gs1_build_report.json"
OUT = ROOT / "pipeline" / "reports" / "gs1_validation_report.md"
QUEUE = ROOT / "pipeline" / "reports" / "gs1_review_queue.json"
EXPECTED_PER_YEAR = 100

RAW_TAG = re.compile(r"[\[(]\s*(?:asked\s+in\s+)?(?:UPSC\s*[-–]?\s*)?(?:Pre(?:lims)?\s*[-–]?\s*)?((?:19|20)\d{2})"
                     r"\s*(?:[-–]\s*I{1,2})?\s*[\])]|\(\s*Pre\s*\d{2}\s*Set", re.I)

# ---- statement-verdict check -------------------------------------------------------------
ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6}
LABEL = r"([1-9]|VI|IV|V|I{1,3})"
VERDICT = re.compile(r"\b(?:Statement|Pair)\s*" + LABEL + r"\s*(?:is|are)\s*(?:also\s+)?"
                     r"(not\s+correctly\s+matched|incorrectly\s+matched|correctly\s+matched|not\s+correct|incorrect|correct|wrong|right)",
                     re.I)
COUNT_WORDS = {"none": 0, "only one": 1, "only two": 2, "only three": 3, "all three": 3, "all four": 4,
               "all five": 5, "only four": 4, "all the three": 3, "all the four": 4}


def lab(s: str) -> int:
    s = s.upper()
    return ROMAN.get(s, None) or int(s)


def option_set(text: str):
    """'1 and 2 only' -> ('set', {1,2}); 'Only two' -> ('count', 2); unknown -> None."""
    t = re.sub(r"[.\s]+$", "", text.strip()).lower()
    if t in COUNT_WORDS:
        return ("count", COUNT_WORDS[t])
    if re.fullmatch(r"neither\s+\w+\s+nor\s+\w+", t):
        return ("set", frozenset())
    t = re.sub(r"^(both|only)\s+", "", t)
    t = re.sub(r"\s+only$", "", t)
    toks = re.split(r"\s*(?:,|and)\s*", t)
    try:
        return ("set", frozenset(lab(x) for x in toks if x))
    except (ValueError, KeyError):
        return None


def statement_check(q):
    """Returns (implied_letter, reason) or None when the question isn't of the checkable kind."""
    stem = blocks_to_plain(q["stem_blocks"])
    if re.search(r"Statement[- ]?I\b.*explain|Statement-I", stem + " ".join(q["options"].values()), re.I | re.S):
        return None                                     # assertion-reason format
    labels = [lab(it["label"]) for b in q["stem_blocks"] if b["type"] == "ol" for it in b["items"]
              if re.fullmatch(LABEL, it["label"], re.I)]
    if len(labels) < 2:
        return None
    verdict = {}
    for m in VERDICT.finditer(blocks_to_plain(q["explanation_blocks"])):
        v = m.group(2).lower()
        verdict.setdefault(lab(m.group(1)), not re.search(r"not|incorrect|wrong", v))
    if set(labels) - set(verdict):
        return None                                     # explanation does not rule on every statement
    ask_wrong = bool(re.search(r"\b(?:not\s+correct(?:ly)?|incorrect|NOT)\b", stem))
    good = frozenset(k for k in labels if verdict[k] != ask_wrong)
    matches = []
    for k, v in q["options"].items():
        s = option_set(v)
        if s and ((s[0] == "set" and s[1] == good) or (s[0] == "count" and s[1] == len(good))):
            matches.append(k)
    return (matches[0], sorted(good)) if len(matches) == 1 else None


def main() -> int:
    d = json.loads(DATA.read_text())
    build = json.loads(BUILD.read_text())
    qs = d["questions"]
    uniq = [q for q in qs if not q.get("duplicate_of")]
    queue: dict[str, set] = collections.defaultdict(set)
    for q in qs:
        for r in q["review_reasons"]:
            queue[q["id"]].add(r)
    chapter_name = {f"gs1-{t['slug']}-c{c['no']:02d}": c["name"] for t in d["topics"] for c in t["chapters"]}
    L = ["# GS Paper I validation report", "",
         f"Source: `{find(EXPECTED['gs1'][0]).name}` · data: `site/data/gs1.json` (schema v{d['schema_version']})", ""]

    # ------------------------------------------------------------- 1. counts
    years = sorted({q["year"] for q in qs if q["year"]})
    L += ["## 1. Counts", "",
          f"- questions printed: **{len(qs)}** in {len(build['reports'])} chapters, {len(d['topics'])} subjects",
          f"- printed twice (same question in two chapters, later copy marked `duplicate_of`): **{len(qs) - len(uniq)}**",
          f"- unique questions: **{len(uniq)}**",
          f"- answer kinds: {dict(collections.Counter(q['answer_kind'] for q in qs))}", "",
          "### Per year (unique questions; expected 100 per paper)", "", "| year | unique | vs 100 |", "|---|---:|---:|"]
    yc = collections.Counter(q["year"] for q in uniq)
    for y in years:
        L.append(f"| {y} | {yc[y]} | {yc[y] - EXPECTED_PER_YEAR:+d} |" if y >= 2013 else f"| {y} | {yc[y]} | (older paper) |")
    L += [f"| no year printed | {yc[None]} | |", ""]

    # independent count of year tags on the question pages (text layer, no parsing)
    doc = pymupdf.open(find(EXPECTED["gs1"][0]))
    L += ["### Per chapter: parsed questions vs. raw year tags on the pages", "",
          "The raw count is a regex over the page text, independent of the parser. It over-counts when a year in brackets "
          "appears inside a statement, and under-counts questions printed without a year.", "",
          "| chapter | name | parsed | with year | raw tags | explanations |", "|---|---|---:|---:|---:|---:|"]
    mism = 0
    for cid, rep in build["reports"].items():
        a, b = rep["q_pages"]
        raw = sum(len(RAW_TAG.findall(doc[p - 1].get_text())) for p in range(a, b + 1))
        cq = [q for q in qs if q["id"].startswith(cid + "-")]
        wy = sum(1 for q in cq if q["year"])
        flag = " ⚠" if raw != wy or rep["n_explanations_parsed"] != len(cq) else ""
        mism += bool(flag)
        L.append(f"| {cid.replace('gs1-', '')}{flag} | {chapter_name.get(cid, '')} | {len(cq)} | {wy} | {raw} | {rep['n_explanations_parsed']} |")
    L += ["", f"Chapters with any difference (⚠): {mism}", ""]

    # ------------------------------------------------------------- 2. structure
    no_expl = [q["id"] for q in qs if "no_explanation_entry" in q["review_reasons"]]
    orphan = [(cid, rep["explanations_without_question"]) for cid, rep in build["reports"].items() if rep["explanations_without_question"]]
    dupe_nos = [(cid, rep["dupe_question_nos"], rep["dupe_explanation_nos"]) for cid, rep in build["reports"].items()
                if rep["dupe_question_nos"] or rep["dupe_explanation_nos"]]
    bad_opts = [q["id"] for q in qs if sorted(k for k, v in q["options"].items() if v) != list("abcd")]
    ids = [q["id"] for q in qs]
    L += ["## 2. Structural checks", "",
          f"- duplicate IDs: {len(ids) - len(set(ids))}",
          f"- questions without exactly four non-empty options: {len(bad_opts)} {bad_opts}",
          f"- `correct` outside a–d for single-answer questions: {sum(1 for q in qs if q['answer_kind'] == 'single' and q['correct'] not in 'abcd')}",
          f"- questions without an explanation entry: {len(no_expl)} {no_expl}",
          f"- explanation entries without a question: {orphan or 0}",
          f"- repeated numbers within a chapter: {dupe_nos or 0}", "",
          "### Flags in the data", "", "| reason | count | ids |", "|---|---:|---|"]
    rc = collections.Counter(r for q in qs for r in q["review_reasons"])
    for r, n in rc.most_common():
        L.append(f"| `{r}` | {n} | {', '.join(q['id'].replace('gs1-', '') for q in qs if r in q['review_reasons'])} |")
    L.append("")

    # ------------------------------------------------------------- 3. pairing / key checks
    selfref, stmt_dis, stmt_ok, stmt_n = [], [], 0, 0
    for q in qs:
        if q["answer_kind"] != "single":
            continue
        et = blocks_to_plain(q["explanation_blocks"])
        named = {m.group(1).lower() for rx in SELF_REF for m in rx.finditer(et)}
        if named and q["correct"] not in named:
            selfref.append((q["id"], q["correct"], "".join(sorted(named))))
            queue[q["id"]].add("explanation_names_other_option")
        r = statement_check(q)
        if r:
            stmt_n += 1
            if r[0] == q["correct"]:
                stmt_ok += 1
            else:
                stmt_dis.append((q["id"], q["correct"], r[0], r[1]))
                queue[q["id"]].add("explanation_statements_imply_other_option")

    by_chapter = collections.defaultdict(list)
    for q in qs:
        by_chapter[q["id"].rsplit("-", 1)[0]].append(q)
    qw = {q["id"]: words(blocks_to_plain(q["stem_blocks"]) + " " + " ".join(q["options"].values())) for q in qs}
    ew = {q["id"]: words(blocks_to_plain(q["explanation_blocks"])) for q in qs}

    def ov(eid, qid):
        e = ew[eid]
        return len(e & qw[qid]) / len(e) if len(e) >= 6 else None

    offset = []
    for lst in by_chapter.values():
        for i, q in enumerate(lst):
            own = ov(q["id"], q["id"])
            if own is None:
                continue
            nb = [x for x in (ov(q["id"], lst[j]["id"]) for j in (i - 1, i + 1) if 0 <= j < len(lst)) if x is not None]
            if nb and max(nb) > own + 0.25 and max(nb) > 2 * own:
                offset.append((q["id"], round(own, 2), round(max(nb), 2)))
                queue[q["id"]].add("explanation_fits_neighbour_better")

    dup_pairs = build.get("duplicates", [])
    by_id = {q["id"]: q for q in qs}
    dup_dis = [(a, b) for a, b in dup_pairs if by_id[a]["correct"] != by_id[b]["correct"]]

    L += ["## 3. Answer-key verification", "",
          "### 3a. Explanation names a different option", ""]
    L += [f"- `{a}`: stored **{b}**, explanation names **{c}**" for a, b, c in selfref] or ["- none"]
    L += ["", "### 3b. Statement verdicts vs. key", "",
          "For statement questions, the explanation's \"Statement N is correct/incorrect\" lines give the set of correct "
          "statements; the option matching that set should be the stored key.", "",
          f"- checkable questions: **{stmt_n}**", f"- agree: **{stmt_ok}**", f"- disagree: **{len(stmt_dis)}**", ""]
    L += [f"- `{a}`: stored **{b}**, statement verdicts point to **{c}** (correct set {s})" for a, b, c, s in stmt_dis]
    L += ["", "### 3c. Questions printed twice: do both copies carry the same key?", "",
          f"{len(dup_pairs)} pairs; keys differ in **{len(dup_dis)}** {dup_dis or ''}", "",
          "### 3d. Numbering-offset detector", ""]
    L += [f"- `{a}`: own {b}, neighbour {c}" for a, b, c in offset] or ["- none"]
    L += ["", f"Longest run of consecutive suspects: {max_run([x[0] for x in offset], by_chapter)}", ""]

    # ------------------------------------------------------------- OCR (line by line, see ocr_answer_lines.py)
    f = ROOT / "pipeline" / "work" / "ocr_gs1_lines.json"
    ocr = json.loads(f.read_text()) if f.exists() else []
    om = {(r["chapter"], r["no"]): r["letter"] for r in ocr}
    agree = disagree = missing = 0
    dis = []
    for q in qs:
        got = om.get((q["id"].rsplit("-", 1)[0], q["local_no"]))
        want = q["correct"] if q["answer_kind"] == "single" else ("x" if q["answer_kind"] == "dropped" else None)
        if got is None:
            missing += 1
        elif got == want:
            agree += 1
        else:
            disagree += 1
            dis.append((q["id"], want, got))
            queue[q["id"]].add("ocr_disagrees")
    L += ["### 3e. Independent second reader (OCR of each rendered answer line)", "",
          (f"Each 'N. Answer: (x)' line was cropped from the page image and read by Tesseract ({len(ocr)} lines); "
           "the PDF text layer is not used for the letter.") if ocr else "OCR has not been run.", "",
          f"- agree: **{agree}**", f"- disagree: **{disagree}**", f"- no letter read / no answer line: {missing}", ""]
    if dis:
        L += ["| id | stored | OCR read |", "|---|---|---|"] + [f"| `{a}` | {b} | {c} |" for a, b, c in dis]
    L.append("")

    L += ["### 3f. Answer-letter distribution per year", "", "| year | a | b | c | d | none | max share |", "|---|---:|---:|---:|---:|---:|---:|"]
    dist_flag = []
    for y in years:
        c = collections.Counter(q["correct"] or "none" for q in uniq if q["year"] == y)
        n = sum(c.values())
        share = max(c[k] for k in "abcd") / n if n else 0
        if share > 0.45:
            dist_flag.append(y)
        L.append(f"| {y} | {c['a']} | {c['b']} | {c['c']} | {c['d']} | {c['none']} | {share:.0%} |")
    L += ["", f"Years where one letter exceeds 45%: {dist_flag or 'none'}", ""]

    # ------------------------------------------------------------- watermark + special characters
    blob = DATA.read_text()
    wm = re.findall(r"Freepdfhall|Click here -@|search on TG", blob)
    odd = collections.Counter(ch for ch in blob if ord(ch) > 0x2000 and ch not in "‘’“”–—…•₹°×÷≤≥→←′″€£")
    pua = [ch for ch in blob if 0xE000 <= ord(ch) <= 0xF8FF]
    L += ["## 4. Watermark and character scan", "",
          f"- watermark text in gs1.json: **{len(wm)}**",
          f"- private-use glyphs (font without a Unicode map): **{len(pua)}**",
          f"- other uncommon characters: {dict(odd.most_common(15)) or 'none'}", ""]

    L += ["## 5. Review queue", "",
          f"{len(queue)} questions carry at least one flag (`pipeline/reports/gs1_review_queue.json`, read by the review page).", ""]
    L += [f"- `{r}`: {n}" for r, n in collections.Counter(r for v in queue.values() for r in v).most_common()]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    QUEUE.write_text(json.dumps({k: sorted(v) for k, v in sorted(queue.items())}, indent=1), encoding="utf-8")
    print(f"report -> {OUT}: {len(queue)} in queue; statements {stmt_ok}/{stmt_n} agree; OCR agree {agree} / disagree {disagree} / missing {missing}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
