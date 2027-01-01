"""Settings held fixed across S1, S2 and S3 (M2 proposal, Section 6).

Change a value here only by team decision, and log the change in the weekly log.
Thresholds tau_r / tau_e are NOT set here: they live in config/thresholds.json,
written by `python -m src.tune` from the dev split only.
"""
from __future__ import annotations

import os
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# --- Paths -----------------------------------------------------------------
PROCESSED_DIR = ROOT / "data" / "processed"
ARTICLES_PATH = PROCESSED_DIR / "constitute_1996_articles.jsonl"   # shared with keyword_search.py
CHUNKS_PATH = PROCESSED_DIR / "chunks.jsonl"
MANIFEST_PATH = PROCESSED_DIR / "manifest.json"
QUESTIONS_PATH = ROOT / "data" / "questions" / "questions_draft.csv"
THRESHOLDS_PATH = ROOT / "config" / "thresholds.json"
RESULTS_DIR = ROOT / "results"
RUNS_DIR = RESULTS_DIR / "runs"
LOG_PATH = RESULTS_DIR / "logs" / "query_log.jsonl"
LABELS_DIR = RESULTS_DIR / "labels"
TUNING_DIR = RESULTS_DIR / "tuning"

# --- Corpus ----------------------------------------------------------------
EXPECTED_ARTICLE_COUNT = 299          # Articles 1-299 of the 1992 Constitution
CHUNK_MAX_WORDS = 180                 # fits bge-small's 512-token limit with room to spare
CHUNK_OVERLAP_WORDS = 30              # only used when one clause is longer than CHUNK_MAX_WORDS

# --- Retrieval (identical k for all systems) -------------------------------
TOP_K = 5                             # Articles passed on / shown
HIT_AT = 3                            # hit@3 metric
EMBED_MODEL = "BAAI/bge-small-en-v1.5"
# bge v1.5 recommends this prefix for short queries that retrieve passages.
EMBED_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "

# --- Generator (S2, S3) ----------------------------------------------------
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "qwen3:4b-instruct-2507-q4_K_M")
GEN_OPTIONS = {
    "temperature": 0,
    "seed": 42,
    "num_predict": 300,
    "num_ctx": 4096,
}
OLLAMA_TIMEOUT_S = 300
MAX_CHARS_PER_ARTICLE = 2500          # longer Articles are cut to their retrieved chunks
PROMPT_VERSION = "p1"

# --- Verifier (S3 only) ----------------------------------------------------
NLI_MODEL = "cross-encoder/nli-deberta-v3-base"
NLI_WINDOW_WORDS = 300                # premise window (about 400 tokens) + hypothesis < 512 tokens
NLI_STRIDE_WORDS = 150
# Proposal 6.1 says every answer sentence must carry a citation. If the team decides a
# closing clarifying question ("Which of these do you mean?") may go uncited and
# unchecked, set this to True and record the decision. Default follows the proposal.
EXEMPT_CLARIFYING_QUESTIONS = False

# --- Tuning (dev split only) -----------------------------------------------
OVER_ABSTENTION_CAP = 0.25            # fixed before any results (proposal 6.1)
TAU_R_GRID = [round(0.30 + 0.01 * i, 2) for i in range(61)]   # 0.30 .. 0.90
TAU_E_GRID = [round(0.05 * i, 2) for i in range(20)]          # 0.00 .. 0.95

# --- Input checks (agent spec: observations) -------------------------------
MAX_QUESTION_CHARS = 500

SEED = 42

ABSTAIN_TEXT = (
    "Not established in the Constitution. "
    "The text of the 1992 Constitution I searched does not support an answer to this question. "
    "Please check the official text (for example the Constitute Project or WIPO Lex copy of the "
    "Constitution of the Republic of Ghana, 1992, as amended in 1996) or ask a qualified legal "
    "professional. This tool is a student prototype and is not legal advice."
)


def set_seeds(seed: int = SEED) -> None:
    """Fix every random seed we can reach, so runs are repeatable."""
    random.seed(seed)
    os.environ["PYTHONHASHSEED"] = str(seed)
    try:
        import numpy as np
        np.random.seed(seed)
    except ImportError:
        pass
    try:
        import torch
        torch.manual_seed(seed)
    except ImportError:
        pass
