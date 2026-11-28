# GS Paper I: checks done by eye

IDs and verdicts only (no book text).

## Automatic suspects checked against the rendered page

| id | suspect | verdict |
|---|---|---|
| gs1-polity-c08-006 (2017) | statement verdicts point to (b), key (d) | **Book defect.** The printed solution belongs to a different question. The key (d) fits the statements. Flagged `explanation_belongs_to_other_question`. |
| gs1-economy-c09-002 (2022) | offset detector: solution fits its neighbour better | **Book defect.** The printed solution is about a different topic. The key (c) fits the statements. Flagged `explanation_belongs_to_other_question`. |
| gs1-ancient-c05-001 (2026) | statement verdicts point to (c), key (b) | False alarm. The question asks which pair is *not* correctly matched, and the solution's "correct" means "is the mismatched pair". The key is consistent. |
| gs1-current-c04-001 (2026) | solution says "Option (a)/(b)/(c) is correct", key (d) | False alarm, for the same reason (a "not correctly matched" question). |
| gs1-modern-c06-027 and 29 others | whole-page OCR disagreed | The page prints the stored letter (checked p.24 by eye). Whole-page OCR paired numbers with the wrong answer lines. The line-by-line OCR (`ocr_answer_lines.py`) agrees on all 1,450 readable lines. |

## Visual sample

30 random questions (seed 2026, `pipeline/work/sheet.py 2026 gs1`) were compared with crops of the printed question. All 30 match on year, statements, options and option order. List-style stems (pairs, two items per row) come out as one numbered list.

## Year counts

There are 1,400 unique questions; 53 more are second copies printed in another chapter. Years 2013–2026 have 94–102 each. Nine questions carry no year in the book (the year field is empty, never guessed). Most of 2024's shortfall is probably among them, but that cannot be confirmed from the book alone.
