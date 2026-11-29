# Data schema (v1)

This is the contract between the pipeline (`pipeline/`) and the website (`site/`). The site reads plain JSON only and never touches a PDF. A hand-checked sample lives in `samples/` (see "Sample" at the end).

`schema_version: 1`. Any breaking change bumps it, and the site refuses bundles it doesn't understand.

---

## 1. Bundle layout

```
data-bundle.zip
├── manifest.json
├── gs1.json          Prelims GS Paper I
├── csat.json         Prelims CSAT (Paper II)
├── mains.json        Mains GS I–IV
├── search.json       compact search index
└── img/
    ├── csat/…        figures, explanation crops
    ├── gs1/…
    └── mains/…
```

* Image paths in JSON are **relative to the bundle root** (`img/csat/logical-090-f1.webp`).
* With `--inline-images`, every `src` is a `data:image/webp;base64,…` URI instead and `img/` is absent.
* For local development the same files may sit unzipped under `site/data/`. The loader treats both identically.

### manifest.json
```json
{
  "schema_version": 1,
  "bundle_version": "2026-11-29.1",
  "generated_at": "2026-11-29T03:40:00+05:30",
  "exams": {
    "csat": { "file": "csat.json", "kind": "prelims", "title": "CSAT (Paper II)",
              "questions": 1278, "passages": 160, "years": [2011, 2026],
              "topics": [{ "slug": "comprehension", "name": "Comprehension", "questions": 464 }] },
    "gs1":  { "file": "gs1.json",  "kind": "prelims", "…": "…" },
    "mains": { "file": "mains.json", "kind": "mains", "items": 0,
               "papers": [{ "year": 2026, "paper": "GS1", "items": 20 }] }
  },
  "search": "search.json"
}
```
Exams missing from a bundle are simply absent. The UI shows "not imported yet".

### Prelims exam file (`gs1.json`, `csat.json`)
```json
{
  "exam": "csat",
  "schema_version": 1,
  "topics":    [ Topic ],
  "passages":  [ Passage ],
  "questions": [ Question ]
}
```
`Topic = { "slug", "name", "order", "chapters": [ { "no", "slug", "name" } ] }`. `chapters` is empty for CSAT. For GS, a topic is a subject (e.g. Modern India) and chapters are as in the book's contents.

### Mains file (`mains.json`)
```json
{ "exam": "mains", "schema_version": 1, "papers": [ { "year", "paper", "title" } ], "items": [ MainsItem ] }
```

---

## 2. Content blocks (shared by stems, passages, explanations and Mains answers)

Every rich-text field is an **ordered array of blocks**, so one renderer serves the whole site.

| type | shape | used for |
|---|---|---|
| `p` | `{ "type": "p", "text": "…" }` | paragraph |
| `h` | `{ "type": "h", "text": "…", "level": 2 \| 3 }` | Introduction / Body / Conclusion (2), sub-headings (3) |
| `ul` | `{ "type": "ul", "items": ["…"] }` | bullets (the source's `y` glyph) |
| `ol` | `{ "type": "ol", "items": [ { "label": "1", "text": "…" } ] }` | numbered statements; `label` is kept exactly as printed (`1`, `I`, `A`) because options refer to it |
| `table` | `{ "type": "table", "header": ["…"] \| null, "rows": [["…"]] }` | pair-matching, DI tables (only when extraction is reliable) |
| `figure` | `{ "type": "figure", "src": "img/…", "alt": "", "w": 0, "h": 0 }` | image inline at its position in the text |
| `callout` | `{ "type": "callout", "title": "Value Addition", "blocks": [ … ] }` | shaded boxes; "Linked Previous Year Questions" |

**Inline markup.** Text may contain only `<b>…</b>`, `<sup>…</sup>` and `<sub>…</sub>`. The site must escape everything else. For example, `6<sup>129</sup>` keeps exponents that plain text would flatten into `6129`. `<b>` marks bold lead-ins such as `<b>Statement 1 is correct:</b>`.

---

## 3. Prelims question

```json
{
  "id": "csat-comprehension-001",
  "exam": "csat",
  "topic": "comprehension",
  "chapter": null,
  "local_no": 1,
  "year": 2026,
  "passage_id": "csat-comprehension-p001",
  "stem_blocks": [ Block ],
  "options": { "a": "…", "b": "…", "c": "…", "d": "…" },
  "answer_kind": "single",
  "correct": "b",
  "preference": null,
  "answer_raw": "Answer: (b)",
  "explanation_blocks": [ Block ],
  "explanation_image": null,
  "question_image": null,
  "needs_review": false,
  "review_reasons": [],
  "verified": null,
  "source": { "pdf": "csat", "q_page": 5, "e_page": 87 }
}
```

| field | notes |
|---|---|
| `id` | `{exam}-{topic}-{local_no:03}` for CSAT; `gs1-{subject}-c{chapter:02}-{local_no:03}` for GS. **The year is not in the ID** (unlike the brief's example), so correcting a mis-read year never changes an ID or loses a user's progress. The printed number is unique only within a topic (CSAT) or chapter (GS). |
| `topic` / `chapter` | Slugs from `topics[]`. `chapter` is the chapter number (GS) or `null`. |
| `year` | From `(CSAT-2023)` / `(2025)`. `null` + review flag if missing. |
| `passage_id` | Set when the question belongs to a shared passage or a shared "Directions" group (including DI graphs). |
| `options` | Always exactly `a`–`d`, re-sorted by label. |
| `answer_kind` | `"single"`: one correct letter in `correct`. `"dropped"`: the book prints `Answer: X`, i.e. UPSC dropped the question. `"none"`: the book states no answer letter. For `dropped` and `none`, `correct` is `null`; show the explanation and leave the question out of tests and scoring. (`"preference"` exists only inside the pipeline: see §7.) |
| `answer_raw` | The answer line exactly as printed, for audit. |
| `options` (figure options) | When the four answer figures are drawn inside a stem figure, `options` is `{"a":"","b":"","c":"","d":""}` and `review_reasons` contains `options_in_figure`. The UI shows letter-only answer buttons. |
| `question_image` | `{ "src", "w", "h" }` crop of the printed question (maths-heavy CSAT topics). Font glyphs in those topics often extract wrongly (× as `x`/`%`, ⊗ as `®`, stacked fractions), so the UI offers "view original" next to the text. |
| `explanation_image` | `{ "src", "w", "h" }` crop of the printed solution when the text is unreliable (maths), else `null`. Show it under the text blocks, or instead of them. |
| `needs_review` / `review_reasons` | Codes. Parsing: `option_count`, `year_missing`, `empty_stem`, `no_explanation_entry`, `no_answer_letter`, `explanation_may_be_truncated`, `passage_count_unknown`, `duplicate_question_no`. Source defects (confirmed, listed in `pipeline/known_issues.json`): `stem_exponent_lost_in_source`, `passage_missing_in_source`, `options_missing_in_source`, `option_label_duplicated_in_source`, `key_conflicts_with_explanation` (the book's answer line contradicts its own worked solution), `explanation_belongs_to_other_question` (the printed solution is another question's; the key is fine). Human review: `human_marked_wrong` (a Wrong verdict on the review page). The site leaves `options_missing_in_source`, `passage_missing_in_source`, `key_conflicts_with_explanation` and `human_marked_wrong` questions out of tests, like `dropped` / `none`; the manifest's `scorable` count excludes them. Informational: `options_in_figure`, `dropped_by_upsc`. Verification (added by `validate_csat.py` to the review queue only): `explanation_names_other_option`, `explanation_ends_on_other_option_value`, `explanation_fits_neighbour_better`, `ocr_disagrees`. |
| `duplicate_of` | GS only. The book prints some questions in two chapters; the later copy holds the id of the first. Both stay in topic practice; tests and year counts use only the first copy. |
| `verified` | Set by `build.py`: `"human"` (marked Correct on the review page, `pipeline/reports/human_review.json`), `"auto"` (no flags and not in the validator's review queue), or `null`. |
| `source` | Page numbers are **1-based PDF pages**. They match the printed page numbers in all three books. |

### Passage
```json
{
  "id": "csat-comprehension-p001",
  "exam": "csat",
  "topic": "comprehension",
  "directions": "Directions for the next 3 (three) items: Read the following passage …",
  "blocks": [ Block ],
  "question_ids": ["csat-comprehension-001", "csat-comprehension-002", "csat-comprehension-003"],
  "source": { "pdf": "csat", "page_start": 5, "page_end": 5 }
}
```

---

## 4. Mains item

```json
{
  "id": "mains-2026-gs4-q01a",
  "year": 2026,
  "paper": "GS4",
  "section": "A",
  "q_no": 1,
  "part": "a",
  "marks": 10,
  "word_limit": 150,
  "question": "…",
  "answer_blocks": [ Block ],
  "topic_tags": ["Probity in Governance"],
  "needs_review": false,
  "review_reasons": [],
  "source": { "pdf": "mains", "page_start": 80, "page_end": 81 }
}
```

| field | notes |
|---|---|
| `id` | `mains-{year}-{paper}-q{NN}{part}`. A label printed twice in one paper gets `-2` and the flag `question_label_duplicated_in_source`. |
| `part` | Sub-part letter (`a`, `b`, …) when the book prints `Q1(a)`, `Q2b.` or a bare `(b)` with its own marks tag; else `null`. |
| `section` | From a `SECTION A` banner when the paper has one, else `null`. |
| `marks` / `word_limit` | From the question's tag, which comes in many forms: `(10 marks / 150 words)`, `(150 Words, 10 Marks)`, `(Answer in 150 words) 10 Marks`. When the book prints no marks (all of 2025, some case studies), they are taken from the paper's own pattern and the item carries `marks_inferred`; the UI labels them "marks inferred". |
| `topic_tags` | The book's own `Tag:` line (2013–2022 papers), kept whole; empty when the book has none. |
| `answer_blocks` | Headings (level 2 = Introduction / Body / Conclusion / Way Forward), paragraphs, bullets, figures, and callouts titled `Decoding the Question`, `Approach`, `Value Addition`, `Linked Previous Year Questions`. |

The Mains file also has `papers: [{year, paper, title, pages: [first, last]}]`. Papers are split at the large banner each one opens with; the contents page is used only as a cross-check.

## 5. Search index (`search.json`)

```json
{ "v": 1, "docs": [ ["csat-comprehension-001", "csat", "Which of the following conclusions is/are valid? …"] ] }
```
Each entry holds the question text only (stem plus options for Prelims, the question for Mains), with markup stripped and the text lower-cased. The site builds its own token index from it at load time.

---

## 6. Things the UI must handle (found in the source)

* `answer_kind: "none"`: no right/wrong. Show the book's note and exclude it from tests and scoring.
* Figures inside stems (CSAT reasoning, DI) and inside passages (DI graphs).
* Statement labels in Roman numerals (`I`, `II`) as well as digits.
* `explanation_image` present: show it, and keep the text collapsed beneath it.
* Some stems lost their exponents **in the printed book itself** (e.g. CSAT Basic Numeracy Q1 prints `6129 × 7307` for 6¹²⁹ × 7³⁰⁷). These are flagged `stem_exponent_lost_in_source`. A future human-made corrections file can fix them; the pipeline never guesses.

## 7. Excluded from the website

**CSAT Decision-Making preference questions (21 items, Q5–Q25, 2011–2013).** These have no single official key. The book prints only "More preferred (x); less preferred (y)" (also worded "preferable", or with the letters first). The owner decided on 2026-11-29 that they are **not** shipped in `csat.json`. `pipeline/export_preference.py` writes them, with the book's preferences and reasoning, to `dist/CSAT_Decision_Making_preference_questions.md` for separate practice. The validation report lists them as "excluded by decision", not as missing.

## Sample

`samples/sample-bundle/` holds a hand-checked bundle in exactly this format: 10 CSAT questions (2 passage groups including a DI graph group, 2 figure questions, 1 maths item with an explanation image, 1 current Decision-Making item), 5 GS questions and 2 Mains items. It contains Unacademy text, so it is **git-ignored**. `pipeline/make_sample.py` regenerates it.
