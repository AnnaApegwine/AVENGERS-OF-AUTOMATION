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
| `constitute_1996_articles.jsonl` | `constitute_ghana_1996.json`, by `python src/ingestion/load_constitute.py` | 349 records: the preamble, Articles 1-299, 37 First Schedule sections and 12 oaths |
| `constitution_chunks.jsonl` | Not recorded: the script is not in this repository | 408 chunks covering Articles 1-299. Nine Articles also have their 1992 wording, marked `"current": false`; leave those out of searches. |

## 3. Known problems in the Constitute text

The Constitute wording is kept as published. Three Articles differ in ways that matter from Act 527
and carry a `known_issue` note in the processed file: **8, 166 and 211**. `constitution_chunks.jsonl`
has the correct wording for all three. See
[the WIPO comparison](../evaluation/results/wipo_comparison.md).
