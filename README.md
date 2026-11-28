# UPSC Practice (static site)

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

More steps (full build, deploy) are added as each phase lands.
