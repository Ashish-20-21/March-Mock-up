# UPSC Practice (static site)

**Live site:** https://ashish-20-21.github.io/March-Mock-up/ (code only; import your own data bundle the first time)

A static website for practising UPSC Prelims MCQs (GS Paper I and CSAT) and reading Mains questions with model answers. There's no backend and no login. It's hosted on GitHub Pages.

## ⚠️ Content & copyright: read first

This repo contains **code only**. The study material (the source PDFs, extracted JSON and cropped images) is **never committed**. `.gitignore` excludes `source_pdfs/`, `site/data/`, `site/img/` and `dist/`.

The explanations and Mains model answers are Unacademy-authored. A public repo or Pages site would publish them to everyone. The app uses a **"bring your own data"** model instead:

1. Run the pipeline locally: PDFs → `dist/data-bundle.zip`.
2. Open the site and choose **Import data**. The bundle is unpacked into your browser (IndexedDB) and works offline.
3. Keep `data-bundle.zip` somewhere safe (your own cloud drive). Browser storage can be cleared.

Never `git add -f` anything under the ignored folders.

## Layout

```
source_pdfs/      input PDFs (git-ignored)
pipeline/         Python extraction scripts
pipeline/reports/ validation reports
site/             deployable static site
site/data, img/   generated data for local dev (git-ignored)
dist/             data-bundle.zip (git-ignored)
```

## Setup

```bash
pip install -r pipeline/requirements.txt
# put the three PDFs in source_pdfs/
python pipeline/check_sources.py
```

### Commands so far

| command | what it does |
|---|---|
| `python pipeline/check_sources.py` | confirms the three PDFs open with the expected page counts |
| `python pipeline/build.py` | **full data build**: every available book → `site/data/` + `dist/data-bundle.zip` (add `--inline-images` for self-contained JSON) |
| `python pipeline/ocr_answers.py csat 87 124` | independent OCR reading of answer letters from page images (run over all explanation pages before validating) |
| `python pipeline/validate_csat.py` | writes `pipeline/reports/csat_validation_report.md` + `csat_review_queue.json` |
| `python pipeline/make_sample.py` | builds the hand-checked sample bundle in `samples/` (format: `schema.md`) |
| `python pipeline/export_preference.py` | writes the 21 CSAT Decision-Making preference questions (no single official key, kept off the website) to `dist/CSAT_Decision_Making_preference_questions.md` |

| `python pipeline/ocr_answer_lines.py gs1` | GS second reader: OCRs each answer line from the page image (whole-page OCR mis-pairs numbers on the GS layout) |
| `python pipeline/validate_gs1.py` | writes `pipeline/reports/gs1_validation_report.md` + `gs1_review_queue.json` (counts, structure, statement-verdict check, duplicate-key check, OCR, distribution) |
| `python pipeline/validate_mains.py` | writes `pipeline/reports/mains_validation_report.md` (papers, marks totals per paper, numbering gaps, flags, scans) |
| `python pipeline/review_server.py` | **dev-only review page** at http://127.0.0.1:8765/: each question beside its PDF pages, Correct / Wrong / Skip saved to `pipeline/reports/human_review.json` (flagged-only, 30-per-year sample, or all). Re-run `build.py` afterwards to apply the verdicts. Never deployed. |

## Using the site

Open `site/index.html` through any static server (for example `cd site && python -m http.server`), or the GitHub Pages URL once deployed. Choose **Import data** and pick `dist/data-bundle.zip`. If `site/data/` exists (developer mode), the site reads it directly; an imported bundle takes priority.

* **Practice:** by topic or by year, one question at a time, instant answer and explanation. Keys: `a`–`d` answer, `e` show answer, `n`/`p` next/previous, `b` bookmark, `m` review later.
* **Mixed Test / custom test:** pool (GS / CSAT / both), count (default 100), topics and years, prefer unattempted, optional timer (default off, 1.2 min per question), optional UPSC-style marks. Results show score, accuracy, time, a topic breakdown (weakest first) and every question with its explanation.
* **Your data stays in the browser:** attempts, bookmarks, notes and tests are stored in IndexedDB. Use **Download my scores** (JSON, plus a CSV summary of tests) to back up, and **Import progress** to restore or merge on another device.
* Marking constants and test defaults live in `site/js/config.js`. The marks are reference values that are **not confirmed**.
* After changing any site file, bump `VERSION` in `site/sw.js` so installed copies update.

Questions without a single answer key (dropped by UPSC, no answer in the book, passage or options missing in the book, key contradicting its own solution) are readable in practice but never used in tests or scores.

* **Mains reader:** filter by year, paper, marks / word limit, the book's topic tag and your own status (revised, bookmarked); search; the answer stays hidden until **Show answer**. Mark questions revised, bookmark them, keep notes, and print a question with its answer. Keys: `s` show answer, `n`/`p`, `b`, `r`.

## Deploying (GitHub Pages)

`.github/workflows/pages.yml` publishes the `site/` folder on every push to `main` that touches `site/`. The repo's **Settings → Pages → Source** is set to **GitHub Actions** (one-time). The workflow refuses to run if `site/` contains study data (`data/`, `img/`, PDFs or a bundle). To redeploy by hand: **Actions → Deploy site to GitHub Pages → Run workflow**.

After changing any site file, bump `VERSION` in `site/sw.js` so installed copies pick up the new code.

## First use on a phone or laptop

1. Open the live site in Chrome.
2. Choose **Import data** and pick `data-bundle.zip` (keep a copy in your own Google Drive). It is stored in the browser, so the site then works offline.
3. Optional: Chrome menu → **Add to Home screen / Install** to use it like an app.
4. Use **Download my scores** now and then to back up your progress; **Import progress** restores it on another device.

## Updating the data later

Put new or corrected PDFs in `source_pdfs/`, run `python pipeline/build.py`, then re-import the new `dist/data-bundle.zip` on the site. Progress is kept: question IDs don't contain the year, so corrections never orphan your attempts.
