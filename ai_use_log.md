# AI use log

| Date | Tool | What it was used for | How it was checked | Member |
|---|---|---|---|---|
| 2026-12-08 | Claude (Anthropic), Claude Code | First draft of the S1/S2/S3 code, tuning and evaluation scripts, tests, README, and a draft of 60 evaluation questions with gold Articles | Code: 15 automated tests pass on a fake corpus; not yet run on the real Constitution or the real models. Questions: drafted from memory of the Constitution, NOT yet checked against the text; every gold Article must be verified by two members before freezing | Cassandra |
| 2027-01-01 | Claude Code | Audited the repo; brought the 8 Dec code into it; added the Act 527 overrides and chunk builder; adapted tests; compared the question sets; wrote the related documentation | Overrides read on the OSP page images by Claude Code; automated tests run. I compared the three overrides with the OSP PDF (pages 1-3) on 1 January 2027; all three matched, and the corrected wording appears in the processed text.I also read the main functions for overrides, chunking, Gates 0-2 and the S2/S3 classes, with Claude Code explaining them. All 27 automated tests pass on Python 3.14; the S2 and S3 tests use fake models. Not yet reviewed: retrieval, tuning, metrics and the other scripts. S2 and S3 have not been run with the real models. | Cassandra |

## Models used by the system

| Role | Model | Version / tag | Source | Licence |
|---|---|---|---|---|
| S1 keyword search | rank_bm25 BM25Okapi | rank_bm25 0.2.2 | PyPI | Apache-2.0 |
| Embeddings (S2, S3) | BAAI/bge-small-en-v1.5 | [commit hash after download] | Hugging Face | MIT |
| Generator (S2, S3) | Qwen3-4B-Instruct-2507 | Ollama `qwen3:4b-instruct-2507-q4_K_M` [digest from `ollama list`] | ollama.com | Apache-2.0 |
| Verifier (S3) | cross-encoder/nli-deberta-v3-base | [commit hash after download] | Hugging Face | Apache-2.0 |
