# CSAT: checks done by eye (2026-11-29)

Companion to `csat_validation_report.md`. IDs and verdicts only. Pages are 1-based PDF pages.

## Random visual sample: 30 questions (seed 2026)

Each question's JSON (stem, statements, options, year, passage link) was compared side by side with a crop of the printed question.
IDs: `pipeline/work/visual_sample_ids.json` (comprehension 244, 211, 458, 006, 166, 227, 201, 024, 431; logical 181, 018, 115, 170, 042, 239, 257;
numeracy 197, 029, 173, 071, 088, 172; arithmetic 018; di 022, 049; pcp 007; tdtw 011, 040; geometry 007; gma 074).

- **Year, option text and option order:** 30/30 match.
- **Answer letters:** covered for all questions by the OCR second reader (1,226 agree, 0 disagree).
- **Found and fixed during the sample:**
  - mid-sentence capital + full stop read as a list label (tdtw-011, di-049)
  - two-column statement grids merged into one item (logical-018)
  - doubled question number (logical-170)
  - statement continuation lost across a page break (comprehension-201)

  Rebuilt and re-checked afterwards.
- **Remaining by design:** numeracy-088's × signs extract as `x`/`X`/`%` (font has no Unicode map). The text is kept for search and `question_image` shows the printed question.

## Answer-key candidates from section 3 of the report

| id | verdict |
|---|---|
| comprehension-167 | Key (d) is consistent with the content. The explanation's option letters are shifted (it calls (c) correct but describes (d)). Keep the key; flag the explanation. |
| comprehension-198 | Key (c). The explanation's first line names (a), but its conclusion is (c). Keep. |
| **logical-115** | **Real conflict in the book.** The answer line says (c). The explanation reasons that statements 2 and 3 are incorrect and concludes "(b)", and the question asks which are *not* correct, so (b) "2 and 3 only" follows. Check against the official UPSC 2017 key before trusting either. |
| logical-215 | Key (c) "27th" is correct. The numeric check was confused by the "th" suffix. |
| numeracy-020 | Key (c) is correct: (1ⁿ+2ⁿ) mod 4 is 3 for n=1 and 1 for n≥2, so there are two distinct remainders. |

## Source defects confirmed (in `pipeline/known_issues.json`)

- numeracy-001: exponents missing from the printed stem
- numeracy-007…011, logical-051: data-sufficiency items printed without options
- comprehension-371…377, 405…409: passages not printed
- di-005: printed solution stops mid-sentence
- p.75: a "following 6 items" header with no items after it
- p.228: Q96's first line overprints Q95's (b)/(d) row (handled by the parser)
- numeracy-060/061, comprehension-107, logical-164: an option label printed twice (not guessed)
- logical-254…262 (2011), comprehension-032/034, numeracy-072, di-036: no explanation entry in the book
