"""Export the CSAT Decision-Making 'preference' questions (no single official key) to a separate Markdown file.

These items are NOT shipped to the website (owner's decision, 2026-11-29). The aspirant practises them
from this file instead. It contains book text, so it is written to dist/ (git-ignored).

Usage:  python pipeline/export_preference.py
Output: dist/CSAT_Decision_Making_preference_questions.md
"""
from __future__ import annotations

import re
import sys
import tempfile
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).parent))
from prelims import FigureSaver, parse_explanations, parse_questions  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PDF = ROOT / "source_pdfs" / "unacademy_English-Topicwise-Solved-CSAT-2011-2026.pdf"
OUT = ROOT / "dist" / "CSAT_Decision_Making_preference_questions.md"
Q_PAGES, E_PAGES = range(190, 194), range(194, 197)   # from the book's contents page


def md(text: str) -> str:
    return re.sub(r"</?b>", "**", text).replace("<sup>", "^").replace("</sup>", "").replace("<sub>", "_").replace("</sub>", "")


def blocks_md(blocks) -> list[str]:
    out = []
    for b in blocks:
        if b["type"] == "p":
            out.append(md(b["text"]))
        elif b["type"] == "ul":
            out.extend(f"- {md(i)}" for i in b["items"])
        elif b["type"] == "ol":
            out.extend(f"{i['label']}. {md(i['text'])}" for i in b["items"])
        out.append("")
    return out


def main() -> int:
    doc = pymupdf.open(PDF)
    figs = FigureSaver(doc, tempfile.mkdtemp(), "img")
    qs, _ = parse_questions(doc, Q_PAGES, figs, "decision")
    ex = parse_explanations(doc, E_PAGES, figs, "decision")
    items = [(q, ex[q["local_no"]]) for q in qs
             if q["local_no"] in ex and ex[q["local_no"]]["answer_kind"] == "preference"]

    lines = [
        "# CSAT Decision-Making: preference questions (2011–2013)",
        "",
        f"{len(items)} questions from the CSAT book's *Decision-Making and Problem-Solving* chapter.",
        "",
        "These questions have **no single official answer**. In those years UPSC did not apply negative marking to "
        "this section. The book gives a **more preferred** and a **less preferred** option for each, plus its reasoning. "
        "They are left out of the practice website and kept here for separate practice.",
        "",
        "Try each question first, then open the answer.",
        "",
        "---",
        "",
    ]
    for n, (q, e) in enumerate(items, 1):
        p = e["preference"]
        lines += [f"## {n}. Decision-Making Q{q['local_no']} (CSAT {q['year']})", ""]
        lines += blocks_md(q["stem_blocks"])
        lines += [f"- **({k})** {md(v)}" for k, v in sorted(q["options"].items())]
        lines += ["", "<details><summary>Show the book's answer</summary>", "",
                  f"**More preferred: ({p['more']})**  ·  **Less preferred: ({p['less']})**", ""]
        lines += blocks_md(e["explanation_blocks"])
        lines += [f"*Source: CSAT book p.{q['q_page']} (question), p.{e['e_page']} (answer).*", "",
                  "</details>", "", "---", ""]
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"{len(items)} preference questions -> {OUT}")
    print("numbers:", [q["local_no"] for q, _ in items])
    return 0


if __name__ == "__main__":
    sys.exit(main())
