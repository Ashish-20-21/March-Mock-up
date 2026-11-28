# GS Paper I validation report

Source: `unacademy_Topicwise-Solved-Paper-I-GS-2013-–-2026.pdf` · data: `site/data/gs1.json` (schema v1)

## 1. Counts

- questions printed: **1453** in 97 chapters, 12 subjects
- printed twice (same question in two chapters, later copy marked `duplicate_of`): **53**
- unique questions: **1400**
- answer kinds: {'single': 1445, 'dropped': 5, 'none': 3}

### Per year (unique questions; expected 100 per paper)

| year | unique | vs 100 |
|---|---:|---:|
| 2005 | 1 | (older paper) |
| 2011 | 1 | (older paper) |
| 2013 | 100 | +0 |
| 2014 | 100 | +0 |
| 2015 | 98 | -2 |
| 2016 | 102 | +2 |
| 2017 | 99 | -1 |
| 2018 | 100 | +0 |
| 2019 | 99 | -1 |
| 2020 | 100 | +0 |
| 2021 | 99 | -1 |
| 2022 | 100 | +0 |
| 2023 | 100 | +0 |
| 2024 | 94 | -6 |
| 2025 | 98 | -2 |
| 2026 | 100 | +0 |
| no year printed | 9 | |

### Per chapter: parsed questions vs. raw year tags on the pages

The raw count is a regex over the page text, independent of the parser. It over-counts when a year in brackets appears inside a statement, and under-counts questions printed without a year.

| chapter | name | parsed | with year | raw tags | explanations |
|---|---|---:|---:|---:|---:|
| modern-c01 | India in the 18th Century | 15 | 15 | 15 | 15 |
| modern-c02 | Indian Renaissance and Reform Movements | 10 | 10 | 10 | 10 |
| modern-c03 | Early Uprising Against the British and Revolt of 1857 | 5 | 5 | 5 | 5 |
| modern-c04 | Rise of Indian National Movement: Moderate and Extremists Phase | 12 | 12 | 12 | 12 |
| modern-c05 | Phases of Revolutionary Nationalism | 3 | 3 | 3 | 3 |
| modern-c06 ⚠ | The Beginning of Gandhian Era | 27 | 27 | 28 | 27 |
| modern-c07 | The National Movement in the 1940s | 11 | 11 | 11 | 11 |
| modern-c08 | Development of Press, Education and Civil Services | 4 | 4 | 4 | 4 |
| modern-c09 | Independence to Partition | 6 | 6 | 6 | 6 |
| ancient-c01 | Prehistoric Period and Indus Valley Civilisation | 6 | 6 | 6 | 6 |
| ancient-c02 | Vedic and Later Vedic Age | 6 | 6 | 6 | 6 |
| ancient-c03 | Mauryan and Post-Mauryan Age | 26 | 26 | 26 | 26 |
| ancient-c04 | Gupta and Post- Gupta Age | 10 | 10 | 10 | 10 |
| ancient-c05 | Sangam Age | 7 | 7 | 7 | 7 |
| medieval-c01 | Delhi Sultanate (1206 AD to 1526 AD) | 8 | 8 | 8 | 8 |
| medieval-c02 | Mughal Empire (1526 AD to 1761 AD) | 7 | 7 | 7 | 7 |
| medieval-c03 | Provincial Kingdoms in Medieval India | 11 | 11 | 11 | 11 |
| medieval-c04 | Religious Movement During Medieval Period | 3 | 3 | 3 | 3 |
| art-c01 | Architecture and Sculpture | 18 | 18 | 18 | 18 |
| art-c02 | Literature: Religious and Scientific | 8 | 8 | 8 | 8 |
| art-c03 | Performing Arts: Dance, Theatre and Music | 9 | 9 | 9 | 9 |
| art-c04 | Visual Arts: Painting, ceramics and drawing | 5 | 5 | 5 | 5 |
| art-c05 | Indian Philosophy and Bhakti & Sufi Movements | 6 | 6 | 6 | 6 |
| art-c06 | Indian Traditions, Festivals, and Calendars | 8 | 8 | 8 | 8 |
| art-c07 | Miscellaneous | 8 | 8 | 8 | 8 |
| worldgeo-c01 | The Earth and the Universe | 12 | 12 | 12 | 12 |
| worldgeo-c02 | Geomorphology | 10 | 10 | 10 | 10 |
| worldgeo-c03 | Climatology | 13 | 13 | 13 | 13 |
| worldgeo-c04 | Oceanography | 9 | 9 | 9 | 9 |
| worldgeo-c05 | World Climatic Regions | 8 | 8 | 8 | 8 |
| worldgeo-c06 | Human and Economic Geography | 3 | 3 | 3 | 3 |
| worldgeo-c07 | World Map | 22 | 22 | 22 | 22 |
| indiageo-c01 | Physiography of India | 11 | 11 | 11 | 11 |
| indiageo-c02 | Drainage System of India | 15 | 15 | 15 | 15 |
| indiageo-c03 ⚠ | Indian Climate | 4 | 4 | 5 | 4 |
| indiageo-c04 | Soils | 5 | 5 | 5 | 5 |
| indiageo-c05 | Natural Vegetation in India | 5 | 5 | 5 | 5 |
| indiageo-c06 | Mineral and Industries | 13 | 13 | 13 | 13 |
| indiageo-c07 | Agriculture in India | 11 | 11 | 11 | 11 |
| indiageo-c08 | Indian Map | 19 | 19 | 19 | 19 |
| environment-c01 | Protected Area Network: NP, WS, BR, etc. | 11 | 11 | 11 | 11 |
| environment-c02 | Ecosystem and Ecology | 36 | 36 | 36 | 36 |
| environment-c03 | Environmental Pollution | 28 | 25 | 25 | 28 |
| environment-c04 | Biodiversity | 43 | 43 | 43 | 43 |
| environment-c05 | Global Conservation Efforts | 26 | 26 | 26 | 26 |
| environment-c06 | National Conservation Efforts | 26 | 26 | 26 | 26 |
| environment-c07 | Climate Change: Causes and Implications | 18 | 17 | 17 | 18 |
| environment-c08 ⚠ | Environment, Sustainable Development and General Issues | 15 | 15 | 15 | 14 |
| environment-c09 | Agriculture | 19 | 19 | 19 | 19 |
| polity-c01 | Historical Background & Making of Indian Constitution | 11 | 11 | 11 | 11 |
| polity-c02 ⚠ | Features of the Indian Constitution | 50 | 50 | 51 | 50 |
| polity-c03 | Legislature | 51 | 49 | 49 | 51 |
| polity-c04 ⚠ | Executive | 23 | 23 | 27 | 23 |
| polity-c05 | Judiciary | 18 | 18 | 18 | 18 |
| polity-c06 | Local Self Government | 9 | 9 | 9 | 9 |
| polity-c07 ⚠ | Governance | 15 | 15 | 16 | 15 |
| polity-c08 | Constitutional and Non-constitutional Bodies | 10 | 10 | 10 | 10 |
| polity-c09 | Judicial & Quasi-Judicial Bodies | 3 | 3 | 3 | 3 |
| ir-c01 | India's Foreign Policy | 2 | 2 | 2 | 2 |
| ir-c02 | India & Its Neighbors | 5 | 5 | 5 | 5 |
| ir-c03 | International Groups and Political Organizations | 33 | 33 | 33 | 33 |
| ir-c04 | Places in news | 14 | 14 | 14 | 14 |
| economy-c01 | 1A1: Money: Barter to Bitcoins | 11 | 11 | 11 | 11 |
| economy-c02 | 1B1: Bank Classification | 37 | 37 | 37 | 37 |
| economy-c03 | 1B2: NPA, Bad-Loans, BASEL | 10 | 10 | 10 | 10 |
| economy-c04 | 1C: Sharemarket, Companies Act | 19 | 19 | 19 | 19 |
| economy-c05 | 1D1: Insurance, Pension, Financial inclusion | 13 | 13 | 13 | 13 |
| economy-c06 | 2A1: Budget Direct Taxes | 7 | 7 | 7 | 7 |
| economy-c07 | 2A2: Budget Indirect Taxes GST | 3 | 3 | 3 | 3 |
| economy-c08 | 2BC: Finance Commission, BlackMoney, Subsidies | 8 | 8 | 8 | 8 |
| economy-c09 | 3A: BoP, CAD Currency Exchange | 36 | 36 | 36 | 36 |
| economy-c10 | 3B: WTO, IMF & other International Organisations & Agreeements | 18 | 18 | 18 | 18 |
| economy-c11 | 4A: Sectors of Economy- Agriculture | 24 | 24 | 24 | 24 |
| economy-c12 | 4B: Sectors- MFG, Services, Ease of Doing Biz, IPR, Startup, MSME | 15 | 15 | 15 | 15 |
| economy-c13 | 4C: NITI, Planning Commission, FYP, Unemployment | 12 | 12 | 12 | 12 |
| economy-c14 | 4D: GDP, GNP | 8 | 8 | 8 | 8 |
| economy-c15 | 4E: Inflation | 10 | 10 | 10 | 10 |
| economy-c16 | 5A: Infra: Energy | 12 | 12 | 12 | 12 |
| economy-c17 | 5B: Infra: Transport, Urban Rural, Communication, Investment, PPP | 12 | 12 | 12 | 12 |
| economy-c18 | 6A: HRD: Census, Health Hunger | 6 | 6 | 6 | 6 |
| economy-c19 | 6B: HRD: Education and Skill | 7 | 7 | 7 | 7 |
| economy-c20 | 6C: HRD: Poverty | 2 | 2 | 2 | 2 |
| economy-c21 | 6D: HRD: Weaker Section, HDI, SDG | 4 | 3 | 3 | 4 |
| economy-c22 | 7: Microeconomics | 4 | 4 | 4 | 4 |
| scitech-c01 | Biotechnology | 28 | 28 | 28 | 28 |
| scitech-c02 | Defence Technology | 13 | 12 | 12 | 13 |
| scitech-c03 | Space Science | 20 | 20 | 20 | 20 |
| scitech-c04 ⚠ | Communication Technology | 26 | 26 | 27 | 26 |
| scitech-c05 | Energy | 10 | 10 | 10 | 10 |
| scitech-c06 | Miscellaneous | 17 | 17 | 17 | 17 |
| scitech-c07 | Physics | 7 | 7 | 7 | 7 |
| scitech-c08 | Chemistry | 8 | 8 | 8 | 8 |
| scitech-c09 | Biology | 20 | 20 | 20 | 20 |
| current-c01 | Current Affairs: India | 74 | 74 | 74 | 74 |
| current-c02 | Current Affairs: World | 52 | 52 | 52 | 52 |
| current-c03 | GK/Persons in News | 9 | 8 | 8 | 9 |
| current-c04 | Miscellaneous | 26 | 26 | 26 | 26 |

Chapters with any difference (⚠): 7

## 2. Structural checks

- duplicate IDs: 0
- questions without exactly four non-empty options: 1 ['gs1-polity-c03-016']
- `correct` outside a–d for single-answer questions: 0
- questions without an explanation entry: 1 ['gs1-environment-c08-014']
- explanation entries without a question: 0
- repeated numbers within a chapter: 0

### Flags in the data

| reason | count | ids |
|---|---:|---|
| `year_missing` | 9 | environment-c03-002, environment-c03-003, environment-c03-004, environment-c07-008, polity-c03-013, polity-c03-014, economy-c21-001, scitech-c02-008, current-c03-002 |
| `dropped_by_upsc` | 5 | modern-c01-002, modern-c06-012, environment-c06-003, economy-c09-005, economy-c22-002 |
| `no_answer_letter` | 3 | environment-c08-014, polity-c05-002, ir-c03-001 |
| `explanation_belongs_to_other_question` | 2 | polity-c08-006, economy-c09-002 |
| `no_explanation_entry` | 1 | environment-c08-014 |
| `option_label_duplicated_in_source` | 1 | polity-c03-016 |

## 3. Answer-key verification

### 3a. Explanation names a different option

- `gs1-current-c04-001`: stored **d**, explanation names **abc**

### 3b. Statement verdicts vs. key

For statement questions, the explanation's "Statement N is correct/incorrect" lines give the set of correct statements; the option matching that set should be the stored key.

- checkable questions: **190**
- agree: **188**
- disagree: **2**

- `gs1-ancient-c05-001`: stored **b**, statement verdicts point to **c** (correct set [1, 3])
- `gs1-polity-c08-006`: stored **d**, statement verdicts point to **b** (correct set [2])

### 3c. Questions printed twice: do both copies carry the same key?

53 pairs; keys differ in **0** 

### 3d. Numbering-offset detector

- `gs1-economy-c09-002`: own 0.05, neighbour 0.45

Longest run of consecutive suspects: 1

### 3e. Independent second reader (OCR of each rendered answer line)

Each 'N. Answer: (x)' line was cropped from the page image and read by Tesseract (1452 lines); the PDF text layer is not used for the letter.

- agree: **1450**
- disagree: **0**
- no letter read / no answer line: 3


### 3f. Answer-letter distribution per year

| year | a | b | c | d | none | max share |
|---|---:|---:|---:|---:|---:|---:|
| 2005 | 0 | 1 | 0 | 0 | 0 | 100% |
| 2011 | 0 | 1 | 0 | 0 | 0 | 100% |
| 2013 | 21 | 25 | 29 | 25 | 0 | 29% |
| 2014 | 20 | 31 | 31 | 18 | 0 | 31% |
| 2015 | 18 | 31 | 28 | 20 | 1 | 32% |
| 2016 | 18 | 29 | 29 | 26 | 0 | 28% |
| 2017 | 25 | 30 | 24 | 20 | 0 | 30% |
| 2018 | 22 | 30 | 28 | 20 | 0 | 30% |
| 2019 | 29 | 24 | 21 | 25 | 0 | 29% |
| 2020 | 29 | 22 | 19 | 29 | 1 | 29% |
| 2021 | 22 | 31 | 22 | 24 | 0 | 31% |
| 2022 | 20 | 35 | 20 | 24 | 1 | 35% |
| 2023 | 22 | 27 | 27 | 23 | 1 | 27% |
| 2024 | 25 | 18 | 22 | 26 | 3 | 28% |
| 2025 | 29 | 19 | 29 | 21 | 0 | 30% |
| 2026 | 22 | 32 | 29 | 16 | 1 | 32% |

Years where one letter exceeds 45%: [2005, 2011]

## 4. Watermark and character scan

- watermark text in gs1.json: **0**
- private-use glyphs (font without a Unicode map): **0**
- other uncommon characters: {'₂': 41, '○': 9, '−': 4, '₄': 4, '₃': 3, '‐': 2, '\u202f': 1, 'ₓ': 1, '≈': 1}

## 5. Review queue

22 questions carry at least one flag (`pipeline/reports/gs1_review_queue.json`, read by the review page).

- `year_missing`: 9
- `dropped_by_upsc`: 5
- `no_answer_letter`: 3
- `explanation_statements_imply_other_option`: 2
- `explanation_belongs_to_other_question`: 2
- `no_explanation_entry`: 1
- `option_label_duplicated_in_source`: 1
- `explanation_fits_neighbour_better`: 1
- `explanation_names_other_option`: 1
