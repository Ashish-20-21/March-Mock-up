# CSAT validation report

Source: `unacademy_English-Topicwise-Solved-CSAT-2011-2026.pdf` · data: `site/data/csat.json` (schema v1)

## 1. Counts

| topic | pages (q / expl) | year tags in PDF | questions parsed | explanations parsed | on website | excluded (preference) |
|---|---|---:|---:|---:|---:|---:|
| Comprehension | 5–86 / 87–124 | 464 | 466 | 464 | 466 | 0 |
| Interpersonal Skills, Communication Skills | 125–125 / 126–127 | 8 | 8 | 8 | 8 | 0 |
| Logical Reasoning and Analytical Ability | 128–155 / 156–188 | 263 | 262 | 253 | 262 | 0 |
| Decision-Making and Problem-Solving | 190–193 / 194–196 | 25 | 25 | 25 | 4 | 21 |
| General Mental Ability | 197–205 / 206–220 | 93 | 93 | 93 | 93 | 0 |
| Basic Numeracy | 221–235 / 236–265 | 198 | 198 | 197 | 198 | 0 |
| Arithmetic | 266–271 / 272–285 | 84 | 84 | 84 | 84 | 0 |
| Geometry & Mensuration | 286–287 / 288–292 | 18 | 18 | 18 | 18 | 0 |
| Permutation, Combination & Probability | 293–295 / 296–300 | 29 | 29 | 29 | 29 | 0 |
| Time and Distance & Time and Work | 301–304 / 305–311 | 47 | 47 | 47 | 47 | 0 |
| Data Interpretation | 312–321 / 322–330 | 52 | 50 | 49 | 50 | 0 |
| **Total** | | **1281** | **1280** | **1267** | **1259** | **21** |

Year tags are counted straight from the page text, independently of the parser. A tag can be missing or malformed in print (see `year_missing` below), so the tag column can be slightly lower than the parsed column.

### Per year (expected 80 per paper)

| year | on website | excluded | total | vs 80 |
|---|---:|---:|---:|---:|
| 2011 | 72 | 8 | 80 | +0 |
| 2012 | 73 | 7 | 80 | +0 |
| 2013 | 74 | 6 | 80 | +0 |
| 2014 | 80 |  | 80 | +0 |
| 2015 | 80 |  | 80 | +0 |
| 2016 | 80 |  | 80 | +0 |
| 2017 | 80 |  | 80 | +0 |
| 2018 | 80 |  | 80 | +0 |
| 2019 | 80 |  | 80 | +0 |
| 2020 | 80 |  | 80 | +0 |
| 2021 | 80 |  | 80 | +0 |
| 2022 | 80 |  | 80 | +0 |
| 2023 | 80 |  | 80 | +0 |
| 2024 | 80 |  | 80 | +0 |
| 2025 | 80 |  | 80 | +0 |
| 2026 | 80 |  | 80 | +0 |

## 2. Structural checks

- **Comprehension**: {"directions_count_mismatch": ["p.75: says 6, attached 0"]}
- Duplicate IDs: none
- Every topic numbers 1..N with no gaps: yes

### Flags raised while parsing

| reason | count | IDs |
|---|---:|---|
| `no_answer_letter` | 22 | comprehension-032, comprehension-034, comprehension-452, logical-199, logical-200, logical-201, logical-214, logical-219, logical-254, logical-255, logical-256, logical-257, logical-258, logical-259, logical-260, logical-261, logical-262, numeracy-072, numeracy-147, arithmetic-084, tdtw-041, di-036 |
| `options_in_figure` | 15 | logical-095, logical-145, logical-148, logical-167, logical-168, logical-170, logical-172, logical-216, logical-217, logical-218, logical-223, logical-236, gma-062, gma-090, arithmetic-012 |
| `no_explanation_entry` | 13 | comprehension-032, comprehension-034, logical-254, logical-255, logical-256, logical-257, logical-258, logical-259, logical-260, logical-261, logical-262, numeracy-072, di-036 |
| `passage_missing_in_source` | 12 | comprehension-371, comprehension-372, comprehension-373, comprehension-374, comprehension-375, comprehension-376, comprehension-377, comprehension-405, comprehension-406, comprehension-407, comprehension-408, comprehension-409 |
| `dropped_by_upsc` | 8 | comprehension-356, comprehension-357, comprehension-358, comprehension-359, comprehension-360, comprehension-361, logical-047, logical-164 |
| `options_missing_in_source` | 6 | logical-051, numeracy-007, numeracy-008, numeracy-009, numeracy-010, numeracy-011 |
| `option_label_duplicated_in_source` | 4 | comprehension-107, logical-164, numeracy-060, numeracy-061 |
| `explanation_may_be_truncated` | 3 | comprehension-205, comprehension-331, di-005 |
| `option_count` | 2 | comprehension-245, arithmetic-029 |
| `key_conflicts_with_explanation` | 1 | logical-115 |
| `stem_exponent_lost_in_source` | 1 | numeracy-001 |

## 3. Answer-key verification

### 3a. Explanation names a different option

The explanation text says e.g. "the correct option is (c)" or "Hence, option (c) is correct", but the stored letter differs.

- `csat-comprehension-167`: stored **d**, explanation names **c**
- `csat-comprehension-198`: stored **c**, explanation names **a**
- `csat-logical-115`: stored **c**, explanation names **b**

### 3b. Numeric answers: the explanation's final number is another option's value

- `csat-logical-215`: stored **c** (= 27); explanation ends on option b's value
- `csat-numeracy-020`: stored **c** (= 2); explanation ends on option d's value

(Numeric questions whose explanation does not end on any option value, so the check is inconclusive: 23.)

### 3c. Numbering-offset detector

For each explanation, how many of its content words occur in its own question vs. the neighbouring questions. A run of explanations that fit their neighbour better is the classic "all answers off by one" fault.

- none

Longest run of consecutive suspects: 0

### 3d. Independent second reader (OCR of the rendered pages)

Tesseract read 1247 answer lines from page images of 161 explanation pages, without using the PDF text layer.

- agree with stored letter: **1226**
- disagree: **0**
- OCR could not read an answer line (no comparison possible): 33
- preference items: OCR also sees "More preferred" for 20 of 21


### 3e. Answer-letter distribution per year

| year | a | b | c | d | none | max share |
|---|---:|---:|---:|---:|---:|---:|
| 2011 | 10 | 13 | 20 | 18 | 11 | 28% |
| 2012 | 13 | 22 | 18 | 20 | 0 | 30% |
| 2013 | 13 | 21 | 19 | 15 | 6 | 28% |
| 2014 | 9 | 24 | 25 | 16 | 6 | 31% |
| 2015 | 18 | 20 | 24 | 17 | 1 | 30% |
| 2016 | 17 | 27 | 15 | 21 | 0 | 34% |
| 2017 | 15 | 26 | 23 | 16 | 0 | 32% |
| 2018 | 22 | 19 | 21 | 18 | 0 | 28% |
| 2019 | 10 | 28 | 18 | 22 | 2 | 35% |
| 2020 | 15 | 19 | 28 | 18 | 0 | 35% |
| 2021 | 12 | 26 | 23 | 19 | 0 | 32% |
| 2022 | 19 | 11 | 22 | 26 | 2 | 32% |
| 2023 | 22 | 17 | 19 | 22 | 0 | 28% |
| 2024 | 16 | 16 | 25 | 23 | 0 | 31% |
| 2025 | 12 | 18 | 25 | 23 | 2 | 31% |
| 2026 | 17 | 23 | 17 | 23 | 0 | 29% |

Years where one letter exceeds 45%: none

## 4. Watermark scan

Occurrences of watermark text in csat.json: **0**

## 5. Review queue

77 questions carry at least one flag. The full list (id → reasons) is `pipeline/reports/csat_review_queue.json`. The dev review page (Phase 2) will read it.

- `no_answer_letter`: 22
- `options_in_figure`: 15
- `no_explanation_entry`: 13
- `passage_missing_in_source`: 12
- `dropped_by_upsc`: 8
- `options_missing_in_source`: 6
- `option_label_duplicated_in_source`: 4
- `explanation_may_be_truncated`: 3
- `explanation_names_other_option`: 3
- `option_count`: 2
- `explanation_ends_on_other_option_value`: 2
- `key_conflicts_with_explanation`: 1
- `stem_exponent_lost_in_source`: 1
