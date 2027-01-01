# Data Directory

This directory contains the source and processed data used by the Ghana Constitutional AI Agent.

- `source/`: original files, kept unchanged. `.gitattributes` stops Git altering them, so the checksums stay valid.
- `processed/`: text prepared for retrieval.

## 1. Source files

| File | What it is | URL | Accessed | Downloaded by |
|---|---|---|---|---|
| `constitute_ghana_1996.json` | Constitute Project, "Ghana 1992 (rev. 1996)", English. **Source for S1.** | https://www.constituteproject.org/service/html?cons_id=Ghana_1996&lang=en (readable page: https://www.constituteproject.org/constitution/Ghana_1996?lang=en) | 31 December 2026 | Claude Code, for Marcel Yeboah |
| `wipo_gh014_page_text.txt` | WIPO Lex GH014: text taken from the web page, with page navigation removed. A scan with many recognition errors; used only for checking. | https://www.wipo.int/wipolex/en/legislation/details/9414 | 31 December 2026 | Claude Code, for Marcel Yeboah |
| `Constitution Of Ghana.pdf` | Scan of Act 527 of 1996 followed by the 1992 Constitution | https://osp.gov.gh/media/Resources/constitutionofghana.pdf (Office of the Special Prosecutor, OSP) | 31 December 2026 | Marcel Yeboah |

### SHA-256 checksums

| File | SHA-256 |
|---|---|
| `source/constitute_ghana_1996.json` | `8502ce7eb569cdfd6977098df9de68f98133639685f2b454501771082e308d56` |
| `source/wipo_gh014_page_text.txt` | `9c50ff2e771cfae829bbefe8b9aa3e9229eb6751470e887e5c26bfe6cfdc5874` |
| `source/Constitution Of Ghana.pdf` | `e588f3eb1dcf3a08a16623c844766e94794cb5ed8decf6697c4257bd53e6e47f` |

To check one: `sha256sum "data/source/constitute_ghana_1996.json"` (Git Bash) or `Get-FileHash` (PowerShell).

The PDF's source was confirmed on 1 January 2027: the file at the URL above has the same checksum.
The OSP website also has a different copy, https://osp.gov.gh/media/Resources/Ghana_Constitution.pdf,
which is not stored here.

## 2. Processed files

| File | Made from | Contents |
|---|---|---|
| `constitute_1996_articles.jsonl` | `constitute_ghana_1996.json`, by `python src/ingestion/load_constitute.py` | **The one text used by S1, S2 and S3.** 349 records: the preamble, Articles 1-299, 37 First Schedule sections and 12 oaths, with the three corrections in section 3 |
| `chunks.jsonl`, `manifest.json` | `constitute_1996_articles.jsonl`, by `python -m src.corpus build` | Articles 1-299 split into 450 chunks of at most 180 words, not counting the "Article N. Title." heading on each |
| `constitution_chunks.jsonl` | Not recorded: the script is not in this repository | **Not used by any system.** 408 chunks covering Articles 1-299. Nine Articles also have their 1992 wording, marked `"current": false`; leave those out of searches. |

## 3. Corrections to the Constitute text

Three Articles in the Constitute copy differ in ways that matter from Act 527 of 1996. Each was
checked on the page images of `Constitution Of Ghana.pdf` on 1 January 2027 and corrected by
`OVERRIDES` in `src/ingestion/load_constitute.py`. The source file is unchanged, and each corrected
record keeps both wordings in its `override` field.

| Clause | Constitute says | Corrected to | Evidence |
|---|---|---|---|
| 8(2)(a) | "Ambassador of High Commissioner" | "Ambassador or High Commissioner" | Act 527, section 1 (PDF page 1) |
| 166(1) | "fifteen members" | "eighteen members" | Act 527, section 5(b) (PDF page 2) |
| 211(a) | "a chairman who shall be appointed by the President acting in consultation with the Council of State" | "a chairman who shall be the President or his nominee" | Act 527, section 9 (PDF page 3) |

Smaller wording differences are left as published, including two missing words in Article 8(3). See
[the WIPO comparison](../evaluation/results/wipo_comparison.md).

## 4. Question sets

Both are drafts written with Claude: [questions.json](../evaluation/questions.json) (24) and
[questions_draft.csv](questions/questions_draft.csv) (60). See
[the comparison](../evaluation/question_comparison.md). Two members must check every expected
Article before the test questions are frozen.
