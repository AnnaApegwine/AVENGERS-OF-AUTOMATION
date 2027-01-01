"""Retrievers. Both score chunks, then give each Article the score of its best chunk,
and return the top-k Articles. The same chunks and k are used by every system."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .. import config
from ..text_utils import tokenize


@dataclass
class Hit:
    article: str
    title: str
    score: float
    chunk_ids: list[str] = field(default_factory=list)   # matching chunks, best first

    def as_dict(self) -> dict:
        return {"article": self.article, "title": self.title, "score": round(float(self.score), 4),
                "chunk_ids": self.chunk_ids}


def _aggregate(chunks: list[dict], scores: np.ndarray, k: int, keep=lambda s: True) -> list[Hit]:
    order = np.argsort(-scores, kind="stable")
    hits: dict[str, Hit] = {}
    for i in order:
        s = float(scores[i])
        if not keep(s):
            break
        c = chunks[i]
        h = hits.get(c["article"])
        if h is None:
            if len(hits) >= k:
                continue
            hits[c["article"]] = Hit(c["article"], c["title"], s, [c["chunk_id"]])
        else:
            h.chunk_ids.append(c["chunk_id"])
    return list(hits.values())


class BM25Retriever:
    """S1 keyword search (rank_bm25.BM25Okapi, default k1=1.5, b=0.75)."""

    def __init__(self, chunks: list[dict]):
        from rank_bm25 import BM25Okapi
        self.chunks = chunks
        self.tokens = [tokenize(c["text"]) for c in chunks]
        self.vocab = set(t for toks in self.tokens for t in toks)
        self.bm25 = BM25Okapi(self.tokens)

    def retrieve(self, question: str, k: int = config.TOP_K) -> tuple[list[Hit], dict]:
        q = tokenize(question)
        matched = sorted(set(q) & self.vocab)
        if not matched:                       # zero keyword matches -> S1 abstains
            return [], {"query_tokens": q, "matched_tokens": []}
        scores = np.asarray(self.bm25.get_scores(q), dtype=float)
        # A chunk sharing no query word gets no rank (score floor of BM25 can be 0 or tiny).
        has_match = np.array([bool(set(t) & set(matched)) for t in self.tokens])
        scores = np.where(has_match, scores, -np.inf)
        hits = _aggregate(self.chunks, scores, k, keep=lambda s: s != -np.inf)
        return hits, {"query_tokens": q, "matched_tokens": matched}


class DenseRetriever:
    """S2/S3 retrieval with bge-small-en-v1.5; cosine similarity on normalised vectors.

    `encoder` is anything with .encode(list[str], normalize_embeddings=True) -> array
    (a SentenceTransformer, or a stub in tests). Chunk embeddings are cached in
    data/processed/ and rebuilt automatically when the corpus changes.
    """

    def __init__(self, chunks: list[dict], encoder=None, cache_dir: Path | None = config.PROCESSED_DIR):
        self.chunks = chunks
        if encoder is None:
            from sentence_transformers import SentenceTransformer
            encoder = SentenceTransformer(config.EMBED_MODEL, device="cpu")
        self.encoder = encoder
        self.matrix = self._load_or_embed(cache_dir)

    def _load_or_embed(self, cache_dir: Path | None) -> np.ndarray:
        from ..corpus import corpus_fingerprint
        cache = None
        if cache_dir is not None:
            fp = corpus_fingerprint(self.chunks)
            name = config.EMBED_MODEL.replace("/", "_")
            cache = Path(cache_dir) / f"emb_{name}_{fp}.npy"
            if cache.exists():
                return np.load(cache)
        m = np.asarray(self.encoder.encode([c["text"] for c in self.chunks], normalize_embeddings=True,
                                           batch_size=32, show_progress_bar=False), dtype=np.float32)
        if cache is not None:
            np.save(cache, m)
        return m

    def retrieve(self, question: str, k: int = config.TOP_K) -> tuple[list[Hit], dict]:
        qv = np.asarray(self.encoder.encode([config.EMBED_QUERY_PREFIX + question],
                                            normalize_embeddings=True, show_progress_bar=False),
                        dtype=np.float32)[0]
        sims = self.matrix @ qv
        hits = _aggregate(self.chunks, sims, k)
        return hits, {"max_similarity": round(float(sims.max()), 4) if len(sims) else None}
