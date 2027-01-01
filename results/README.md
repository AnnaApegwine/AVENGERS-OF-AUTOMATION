# Results

**These are not final results.** The expected Articles have not been reviewed by the team, and the
test questions are not frozen.

| File | What it is |
|---|---|
| `runs/S1_dev.jsonl`, `metrics_dev.*` | Chunk-based S1 on the 15 draft dev questions, 1 January 2027. "Supported" is the automatic proxy, not a reviewer's judgement. |
| `logs/query_log.jsonl` | One line per question asked |

S2 and S3 have not been run, nothing has been tuned, and no system in `src/systems.py` has been run
on the test split. The other S1 (`src/retrieval/keyword_search.py`) saves to `evaluation/results/`.
