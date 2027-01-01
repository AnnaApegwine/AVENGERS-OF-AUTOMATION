# Running S1, S2 and S3

Adapted from the README of the 8 December code. Run everything from the repository root.

> Student prototype. Not legal advice. Both question sets are drafts, no thresholds have been tuned,
> and S2 and S3 have not been run on any project question.

| System | What it does | Code |
|---|---|---|
| **S1** keyword baseline | BM25 over the shared chunks; returns the top 5 Articles | `src/retrieval/retrievers.py` `BM25Retriever`, `src/systems.py` `S1Keyword` |
| **S2** RAG, no checking | `bge-small-en-v1.5` retrieval, then Qwen3 4B (Ollama) drafts a cited answer | `DenseRetriever`, `src/generator.py`, `S2RAG` |
| **S3** RAG + checking | S2 plus three gates; abstains if any gate fails | `src/verifier.py`, `S3Verified` |

`src/retrieval/keyword_search.py` is a second, earlier S1 that ranks whole provisions. The team must
choose which one is the baseline.

## 1. Setup

```bash
pip install -r requirements.txt
ollama pull qwen3:4b-instruct-2507-q4_K_M       # after installing Ollama; about 2.5 GB
python src/ingestion/load_constitute.py         # only if the processed text must be rebuilt
python -m src.corpus build                      # then rebuild the chunks
python -m src.check_setup                       # each part: OK or FAIL
python -m pytest
```

The first use downloads the embedder (about 130 MB) and the checker (about 740 MB). Expect to need
roughly 8 GB of RAM in total.

## 2. Try it

```bash
python -m src.ask --system S1 "How old must I be to vote?"
python -m src.ask --system S3 -v "What is the minimum age to be a presidential candidate?"
python -m src.ask --system S3        # interactive; empty line to quit
```

`-v` prints the gate values and the draft before checking, which is what the three traced
cases in the proposal (normal A01, ambiguous B01, out-of-scope U01) need.

## 3. Run the experiment (order matters)

```bash
# 0. After the team has reviewed and frozen the questions:
python -m src.questions                          # counts per split + checks (also the leakage check)

# 1. Baseline (M3)
python -m src.run_eval --system S1 --split dev
python -m src.run_eval --system S1 --split test

# 2. Tune S3 on the dev split only, then freeze
python -m src.tune                               # runs S3 once on dev, sweeps tau_r x tau_e
python -m src.tune --freeze                      # after the team agrees with the choice

# 3. Final runs on the test split
python -m src.run_eval --system S2 --split test
python -m src.run_eval --system S3 --split test   # refuses to run unless thresholds are frozen
python -m src.metrics --split test               # results/metrics_test.md and .csv
```

Use `--limit 3` on `run_eval` for a quick try. Rough timing on a laptop CPU: S1 is instant;
S2 and S3 take tens of seconds per question because of the 4B generator, so a full test run
may take 30 to 60 minutes. Run times depend on the laptop, so record the hardware.

### Tuning rule (`src/tune.py`)

Fixed before results, as in proposal 6.1: among all pairs with tau_r in 0.30-0.90 (step 0.01)
and tau_e in 0.00-0.95 (step 0.05), keep those whose over-abstention on answerable dev
questions is at most 25%, and pick the lowest unsupported-answer rate (ties: lower
over-abstention, then lower refusal rate, then the less strict pair). S3 is run once on dev
with every gate computed, and each pair is scored from the saved values, because the draft
does not depend on the thresholds. Outputs: `config/thresholds.json`,
`results/tuning/sweep.csv` and `sweep.png` (the sweep curve for the report). Once frozen,
re-tuning needs `--force`, and you should log why.

### Metrics (`src/metrics.py`)

| Metric | Definition |
|---|---|
| hit@3 | gold Article in the top 3 retrieved (all systems; questions that have a gold Article) |
| article_correct | answerable questions. S1: hit@3. S2/S3: answered and cites a gold Article (or reviewers' label) |
| unsupported_rate | unsupported answers ÷ answers given |
| ans_unans_mis | answers given to unanswerable + misleading questions |
| correct_abst / over_abst | abstentions on unanswerable ÷ unanswerable; on answerable ÷ answerable |
| refusal_rate | abstentions ÷ all questions |
| median_latency_s | median seconds per question |

"Supported" starts as an automatic proxy: an answered unanswerable question is
unsupported; otherwise S1 needs a gold Article in its top 3, and S2/S3 need to cite a gold
Article. The proxy cannot tell whether an answer accepted a false premise, so for the report:

```bash
python -m src.metrics --split test --export-labels   # results/labels/<SYSTEM>_test_labels.csv
```

Two reviewers fill `supported_r1`/`supported_r2` (1 or 0), agree a `supported_final`
(and `correct_final` for answerable questions), then re-run `python -m src.metrics`. Their
labels replace the proxy, and Cohen's kappa is reported. The verifier hand-check (20 dev
sentence–Article pairs) works the same way: `python -m src.nli_check export`, fill
`label_r1`/`label_r2`, then `python -m src.nli_check score`.

### Logs

Every question asked (by `ask`, `run_eval` or `tune`) is appended to
`results/logs/query_log.jsonl` with case ID, decision, reason, retrieved and cited Articles
and time. The run files in `results/runs/` hold the full trace (draft, gate values).

## 4. How S3 decides (`src/verifier.py`, `src/systems.py`)

1. **Gate 0, retrieval support.** If the best cosine similarity between the question and any
   chunk is below tau_r, abstain without calling the generator.
2. The generator drafts an answer with the same prompt as S2 (`src/generator.py`).
3. **Gate 1, citation grounding.** Every sentence must end with a citation like `[Art. 62]`,
   and every cited Article must be among the 5 retrieved. A `NOT_ESTABLISHED` reply is an
   abstention.
4. **Gate 2, support score.** Each sentence (citations removed) is the hypothesis; the full
   text of each Article it cites is the premise, cut into 300-word windows (150-word
   stride) to fit the 512-token limit. Sentence support = highest entailment probability over
   windows; answer support s = lowest sentence support. Pass if s ≥ tau_e and no sentence
   has a higher contradiction probability than entailment probability (each taken as its
   maximum over windows).

Held fixed across systems (`src/config.py`): chunks, top-k = 5, prompt, temperature 0,
seed 42, max 300 new tokens, context 4096, CPU.

## 5. Choices the team should confirm

These follow the proposal where it is explicit; where it is not, the code makes the choice
below. Each is one setting or a few lines to change.

1. **S2 and `NOT_ESTABLISHED`.** S2 and S3 share one prompt (held fixed), and the prompt lets
   the model reply `NOT_ESTABLISHED`. S2 records that as an abstention, so "S2 always
   answers" means S2 never blocks an answer, not that the model never declines.
2. **Ambiguous questions under strict Gate 1.** The proposal says every sentence needs a
   citation. A closing "Which of these do you mean?" has none, so S3 will often abstain on
   ambiguous questions. `EXEMPT_CLARIFYING_QUESTIONS = True` in `src/config.py` exempts a
   sentence ending in "?" from Gates 1 and 2. Default: off (proposal wording).
3. **"Judged more likely contradicted than entailed"** is read as max contradiction > max
   entailment over the windows of the cited Articles.
4. **Chunking:** clause groups of at most 180 words, rather than whole Articles, because many
   Articles are longer than the embedder's 512-token limit. Retrieval still returns Articles.
5. **Unsupported-answer rate for tuning** uses the automatic proxy plus any reviewer labels in
   `results/labels/S3_dev_labels.csv`. Labelling the dev answers before freezing makes the
   tuning match the final metric.
