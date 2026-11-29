"""Validation for the Mains book. Writes pipeline/reports/mains_validation_report.md (IDs and counts only).

    python pipeline/build_mains.py && python pipeline/validate_mains.py
"""
from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data" / "mains.json"
BUILD = ROOT / "pipeline" / "work" / "mains_build_report.json"
OUT = ROOT / "pipeline" / "reports" / "mains_validation_report.md"


def main() -> int:
    d = json.loads(DATA.read_text())
    build = json.loads(BUILD.read_text())
    items = d["items"]
    by = collections.defaultdict(list)
    for i in items:
        by[(i["year"], i["paper"])].append(i)
    L = ["# Mains validation report", "",
         f"- papers: **{len(d['papers'])}** (expected 56: 14 years × GS I–IV)",
         f"- question items (sub-parts counted separately): **{len(items)}**",
         f"- every item has marks and a word limit: **{all(i['marks'] is not None and i['word_limit'] is not None for i in items)}**",
         f"- marks inferred because the book prints no tag (flag `marks_inferred`): **{sum('marks_inferred' in i['review_reasons'] for i in items)}**",
         f"- items with the book's topic tag: {sum(1 for i in items if i['topic_tags'])}",
         f"- figures: {sum(1 for i in items for b in i['answer_blocks'] if b['type'] == 'figure')}",
         f"- empty answers: {[i['id'] for i in items if not i['answer_blocks']] or 0}",
         f"- duplicate ids: {build['duplicate_ids'] or 0}", "",
         "## Segmentation", "",
         "Papers are split at the large-type banner each one opens with. The contents page is a cross-check: it prints the "
         "book's page number, which is the PDF page minus one. Differences beyond that:", ""]
    L += [f"- {x}" for x in build["contents_vs_banners"]] or ["- none"]
    L += ["", "## Per paper", "",
          "UPSC papers carry 250 marks. Rows marked ⚠ total something else or have a gap in the question numbers.", "",
          "| paper | pages | items | questions | marks total | inferred | numbering |", "|---|---|---:|---:|---:|---:|---|"]
    bad = 0
    for p in d["papers"]:
        its = by[(p["year"], p["paper"])]
        nos = sorted({i["q_no"] for i in its})
        gaps = sorted(set(range(1, max(nos) + 1)) - set(nos)) if nos else []
        tot = sum(i["marks"] or 0 for i in its)
        warn = " ⚠" if tot != 250 or gaps else ""
        bad += bool(warn)
        L.append(f"| {p['year']} {p['paper']}{warn} | {p['pages'][0]}–{p['pages'][1]} | {len(its)} | {len(nos)} | {tot:g} | "
                 f"{sum('marks_inferred' in i['review_reasons'] for i in its)} | {'gaps ' + str(gaps) if gaps else 'ok'} |")
    L += ["", f"Papers with ⚠: {bad}", "", "## Answer structure", ""]
    bt = collections.Counter(b["type"] for i in items for b in i["answer_blocks"])
    L += [f"- {k}: {v}" for k, v in bt.most_common()]
    ct = collections.Counter(b["title"] for i in items for b in i["answer_blocks"] if b["type"] == "callout")
    L += ["", "Callout boxes: " + ", ".join(f"{k} ({v})" for k, v in ct.most_common())]
    blob = DATA.read_text()
    L += ["", "## Scans", "",
          f"- watermark text: **{len(re.findall(r'Freepdfhall|Click here -@|search on TG', blob))}**",
          f"- stray bullet glyphs ('y ' at the start of a text): {len(re.findall(r'(?:^|\")y\\s', blob))}",
          f"- private-use glyphs: {sum(1 for ch in blob if 0xE000 <= ord(ch) <= 0xF8FF)}", ""]
    rr = collections.Counter(r for i in items for r in i["review_reasons"])
    L += ["## Flags", ""] + [f"- `{r}`: {n} {[i['id'] for i in items if r in i['review_reasons']] if n < 10 else ''}" for r, n in rr.most_common()]
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"report -> {OUT}: {len(d['papers'])} papers, {len(items)} items, {bad} papers flagged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
