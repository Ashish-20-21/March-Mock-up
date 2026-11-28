"""Full GS Paper I build: PDF -> site/data/gs1.json + site/data/img/gs1/*.webp.

Structure is read from the footer title printed on every page:
  '<Chapter>'               question pages
  '<Chapter>-Explanation'   explanation pages
  ''                        subject divider pages (12 subjects, in the order of SUBJECTS)
Chapter names repeat across subjects ("Miscellaneous" x3), so pages are walked in order.

Usage:  python pipeline/build_gs1.py      (writes site/data/, pipeline/work/gs1_build_report.json)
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
from check_sources import EXPECTED, find       # noqa: E402
from pdftext import footer_title               # noqa: E402
from blocks import blocks_to_plain             # noqa: E402
from difflib import SequenceMatcher

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
WORK = ROOT / "pipeline" / "work"
FIRST_CONTENT_PAGE = 8          # pages 1-7: cover, preface, contents

SUBJECTS = [  # (slug, name) in book order
    ("modern", "Modern India"),
    ("ancient", "Ancient India"),
    ("medieval", "Medieval India"),
    ("art", "Art & Culture"),
    ("worldgeo", "World Geography"),
    ("indiageo", "Indian Geography"),
    ("environment", "Environment & Ecology and Disaster Management"),
    ("polity", "Indian Polity and Governance"),
    ("ir", "International Relations"),
    ("economy", "Indian Economy"),
    ("scitech", "Science & Tech and Basic Science"),
    ("current", "Current Affairs and Miscellaneous"),
]


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40]


# Year tags printed inside the stem, mostly in the Economy chapters:
# '[2020]', '[2019 - I]', '[2016-I]', '(Prelims-2020)', '(UPSC-Prelims-2020)', '(UPSC- 2022)',
# '(Asked in UPSC-Pre-2016)', '[asked in UPSC- Prelims-2017]', '(Pre18 Set-D)'.
LOOSE_YEAR = re.compile(
    r"\s*[\[(]\s*(?:asked\s+in\s+)?(?:UPSC\s*[-–]?\s*)?(?:Pre(?:lims)?\s*[-–]?\s*)?"
    r"((?:19|20)\d{2})\s*(?:[-–]\s*I{1,2})?\s*[\])]", re.I)
PRE_SHORT = re.compile(r"\s*\(\s*Pre\s*(\d{2})\s*Set[- ]?[A-D]\s*\)", re.I)


def recover_years(questions) -> int:
    """Reads stem-embedded year tags for questions the shared parser left without a year. Returns how many."""
    fixed = 0
    for q in questions:
        if q["year"] is not None:
            continue
        for b in q["stem_blocks"]:
            texts = [("text", b)] if b["type"] == "p" else []
            for key, holder in texts:
                t = holder[key]
                m = LOOSE_YEAR.search(t) or PRE_SHORT.search(t)
                if not m:
                    continue
                y = int(m.group(1)) if len(m.group(1)) == 4 else 2000 + int(m.group(1))
                holder[key] = (t[:m.start()] + t[m.end():]).strip()
                q["year"] = y
                break
            if q["year"] is not None:
                break
        if q["year"] is not None:
            q["stem_blocks"] = [b for b in q["stem_blocks"] if b["type"] != "p" or b["text"]]
            q["review_reasons"] = [r for r in q["review_reasons"] if r != "year_missing"]
            q["needs_review"] = bool(q["review_reasons"])
            fixed += 1
    return fixed


INNER_OPT = re.compile(r"\s*`?\s*\(([a-d])\)\s*")


def repair_options(questions) -> int:
    """'(a) 1 only(b) 2 only' printed on one line with no separator: split it, but only when that yields exactly a-d."""
    fixed = 0
    for q in questions:
        if "option_count" not in q["review_reasons"]:
            continue
        opts = {}
        for k in sorted(q["options"]):
            parts = INNER_OPT.split(q["options"][k])
            opts[k] = parts[0].strip(" `")
            for i in range(1, len(parts) - 1, 2):
                opts[parts[i]] = parts[i + 1].strip(" `")
        if sorted(opts) == ["a", "b", "c", "d"] and all(opts.values()):
            q["options"] = opts
            q["review_reasons"].remove("option_count")
            q["needs_review"] = bool(q["review_reasons"])
            fixed += 1
    return fixed


def _norm(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", re.sub(r"</?\w+>", "", t.lower())).strip()


def mark_duplicates(questions) -> list[list[str]]:
    """The book prints some questions in two chapters (mostly Economy and Current Affairs).
    Both copies stay (each belongs to its chapter); the later one gets `duplicate_of` so year counts
    and the Mixed Test treat them as one question. Copies whose keys disagree are flagged."""
    by_year: dict = {}
    for q in questions:
        q["duplicate_of"] = None
        by_year.setdefault(q["year"], []).append(q)
    pairs = []
    for year, qs in by_year.items():
        if year is None:
            continue
        stems = [_norm(blocks_to_plain(q["stem_blocks"])) for q in qs]
        # numbered statements only: the Economy chapters reword the lead-in ("Find correct statement(s)")
        stmts = [_norm(" ".join(it["text"] for b in q["stem_blocks"] if b["type"] == "ol" for it in b["items"])) for q in qs]
        opts = [re.sub(r"\bonly\b", "", _norm(" ".join(q["options"].get(k, "") for k in "abcd"))) for q in qs]
        for j in range(len(qs)):
            for i in range(j):
                if qs[i]["duplicate_of"]:
                    continue
                rs = SequenceMatcher(None, stems[i], stems[j]).ratio()
                ro = SequenceMatcher(None, opts[i], opts[j]).ratio()
                rst = SequenceMatcher(None, stmts[i], stmts[j]).ratio() if stmts[i] and stmts[j] else 0
                if (rs >= 0.9 and ro >= 0.7) or (rs >= 0.8 and ro >= 0.85) or (rst >= 0.8 and ro >= 0.9):   # same year, same question
                    qs[j]["duplicate_of"] = qs[i]["id"]
                    pairs.append([qs[i]["id"], qs[j]["id"]])
                    if qs[i]["correct"] != qs[j]["correct"]:
                        for q in (qs[i], qs[j]):
                            q["needs_review"] = True
                            q["review_reasons"].append("duplicate_key_mismatch")
                    break
    return pairs


def structure(doc) -> list[dict]:
    """[{subject, no, name, qpages: range, epages: range}] in book order."""
    chapters, subj, prev_blank = [], -1, True
    for i in range(FIRST_CONTENT_PAGE - 1, doc.page_count):
        t = " ".join(footer_title(doc[i]).split())
        n = i + 1
        if not t:
            prev_blank = True
            continue
        if prev_blank:
            subj += 1
            prev_blank = False
        is_expl = t.endswith("-Explanation")
        name = t[: -len("-Explanation")].strip() if is_expl else t
        cur = chapters[-1] if chapters else None
        if not is_expl and (cur is None or cur["name"] != name or cur["subject"] != subj or cur["e"]):
            chapters.append({"subject": subj, "name": name, "q": [n], "e": []})
        elif not is_expl:
            cur["q"].append(n)
        elif cur and cur["name"] == name and cur["subject"] == subj:
            cur["e"].append(n)
        else:
            raise SystemExit(f"p.{n}: explanation page {t!r} does not follow its chapter")
    if subj + 1 != len(SUBJECTS):
        raise SystemExit(f"found {subj + 1} subjects, expected {len(SUBJECTS)}")
    out, counter = [], {}
    for c in chapters:
        if not c["e"]:
            raise SystemExit(f"chapter {c['name']!r} has no explanation pages")
        counter[c["subject"]] = counter.get(c["subject"], 0) + 1
        out.append({"subject": SUBJECTS[c["subject"]][0], "no": counter[c["subject"]], "name": c["name"],
                    "qpages": range(min(c["q"]), max(c["q"]) + 1), "epages": range(min(c["e"]), max(c["e"]) + 1)})
    return out


def main() -> int:
    doc = pymupdf.open(find(EXPECTED["gs1"][0]))
    img_dir = DATA / "img" / "gs1"
    if img_dir.exists():
        shutil.rmtree(img_dir)
    img_dir.mkdir(parents=True)
    review_dir = WORK / "review_img" / "gs1"
    review_dir.mkdir(parents=True, exist_ok=True)

    chapters = structure(doc)
    questions, passages, reports = [], [], {}
    for c in chapters:
        prefix = f"gs1-{c['subject']}-c{c['no']:02d}"
        q, p, x, rep = assemble_prelims("gs1", doc, c["subject"], c["no"], c["qpages"], c["epages"], img_dir, prefix,
                                        review_dir=review_dir)
        if x:
            raise SystemExit(f"{prefix}: unexpected preference-style answers {[i['id'] for i in x]}")
        rep["q_pages"], rep["e_pages"] = [c["qpages"].start, c["qpages"].stop - 1], [c["epages"].start, c["epages"].stop - 1]
        rep["name"] = c["name"]
        questions += q
        passages += p
        reports[prefix] = rep
        print(f"{prefix:22s} {c['name'][:44]:44s} q{rep['q_pages']} e{rep['e_pages']}: {len(q):3d} questions, "
              f"{sum(1 for r in q if r['needs_review'])} flagged")

    print(f"recovered {recover_years(questions)} stem-embedded year tags; repaired {repair_options(questions)} run-together option rows")
    dups = mark_duplicates(questions)
    print(f"{len(dups)} questions printed twice (later copy marked duplicate_of)")
    known = json.loads((Path(__file__).parent / "known_issues.json").read_text()).get("gs1", {})
    for q in questions:
        k = known.get(q["id"])
        if k and k["reason"] not in q["review_reasons"]:
            q["needs_review"] = True
            q["review_reasons"].append(k["reason"])

    topics = [{"slug": s, "name": n, "order": i + 1,
               "chapters": [{"no": c["no"], "slug": slugify(c["name"]), "name": c["name"]} for c in chapters if c["subject"] == s]}
              for i, (s, n) in enumerate(SUBJECTS)]
    gs1 = {"exam": "gs1", "schema_version": 1, "topics": topics, "passages": passages, "questions": questions}
    (DATA / "gs1.json").write_text(json.dumps(gs1, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (WORK / "gs1_build_report.json").write_text(json.dumps({"reports": reports, "duplicates": dups}, indent=1), encoding="utf-8")
    print(f"TOTAL {len(questions)} questions in {len(chapters)} chapters, {len(passages)} passages")
    return 0


if __name__ == "__main__":
    sys.exit(main())
