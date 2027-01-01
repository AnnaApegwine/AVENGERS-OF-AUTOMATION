"""Check that this laptop can run S1, S2 and S3 before a real run.

  python -m src.check_setup

Downloads the two Hugging Face models on first use (about 130 MB + 740 MB) and checks
that Ollama answers with the generator model.
"""
from __future__ import annotations

import sys
import time

from . import config


def step(name, fn):
    t = time.perf_counter()
    try:
        msg = fn()
        print(f"[ OK ] {name} ({time.perf_counter() - t:.1f}s) {msg or ''}")
        return True
    except Exception as e:   # noqa: BLE001 - report every failure plainly
        print(f"[FAIL] {name}: {e}")
        return False


def corpus():
    from .corpus import load_articles, load_chunks
    a, c = load_articles(), load_chunks()
    note = "" if len(a) == config.EXPECTED_ARTICLE_COUNT else f" WARNING: expected {config.EXPECTED_ARTICLE_COUNT}"
    return f"{len(a)} Articles, {len(c)} chunks{note}"


def embedder():
    from sentence_transformers import SentenceTransformer
    m = SentenceTransformer(config.EMBED_MODEL, device="cpu")
    v = m.encode(["test"], normalize_embeddings=True)
    return f"dim {v.shape[1]}"


def nli():
    from .verifier import NLIScorer
    s = NLIScorer()
    yes = s.score([("A person must be forty years old to be President.", "The President must be at least forty.")])[0]
    no = s.score([("A person must be forty years old to be President.", "The President can be eighteen years old.")])[0]
    if not (yes["entail"] > 0.5 and no["contra"] > no["entail"]):
        raise RuntimeError(f"unexpected NLI output: {yes} / {no}")
    return f"entail {yes['entail']:.2f} on a supported pair, contradiction {no['contra']:.2f} on a false one"


def ollama():
    from .generator import OllamaGenerator
    out = OllamaGenerator().generate(
        "What is the minimum age for President?",
        [{"article": "62", "title": "Qualifications of President",
          "text": "A person shall not be qualified for election as President unless he has attained the age of forty years."}])
    return f"reply: {out[:120]!r}"


if __name__ == "__main__":
    ok = all([step("Parsed corpus", corpus), step(f"Embedder {config.EMBED_MODEL}", embedder),
              step(f"Verifier {config.NLI_MODEL}", nli), step(f"Ollama {config.OLLAMA_MODEL}", ollama)])
    sys.exit(0 if ok else 1)
