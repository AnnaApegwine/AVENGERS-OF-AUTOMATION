# Evaluation

Use Python 3.12, 3.13 or 3.14. Python 3.15 does not work yet, because `chromadb` cannot be installed on it.
Set up from the repository root (Windows PowerShell):

```
py -3.14 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

In VS Code, choose `.venv` with **Python: Select Interpreter**. Then run from the repository root:

| Command | What it does |
|---|---|
| `python -m pytest` | Runs the tests |
| `python evaluation/run_s1.py` | Runs S1 and saves `results/s1_keyword_search.json` |
| `python evaluation/compare_wipo.py` | Lists word differences from the WIPO copy |

## S1: keyword search

S1 ranks provisions by shared words, using BM25 on the Constitute text. It does not write answers.

This section describes `src/retrieval/keyword_search.py`. To run the chunk-based S1, S2 and S3, see
[the guide](../docs/s1_s2_s3_guide.md). The 24 questions here are compared with the other 60 drafts in
[question_comparison.md](question_comparison.md).

`questions.json` holds 24 draft questions, each with the Article that should answer it. Claude Code wrote
them on 31 December 2026, before S1 was first run, and neither they nor S1 were tuned afterwards.
**The team should review the questions and expected Articles before quoting the scores.**

- **hit@k:** share of questions with an expected Article in the top k results
- **mrr@5:** average of 1 / rank of the first expected Article, or 0 if it is not in the top 5
