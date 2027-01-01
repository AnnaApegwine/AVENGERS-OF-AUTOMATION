import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# A made-up mini constitution. NOT the real text: it only exercises the systems
# without downloading anything.
FAKE_ARTICLES = [
    ("1", "Supremacy of the Constitution",
     "(1) The power of the land belongs to the people.\n(2) This Constitution is the supreme law."),
    ("2", "Voting rights",
     "Every citizen of eighteen years or above and of sound mind has the right to vote."),
    ("3", "Qualifications of President",
     "(1) A person shall not be qualified for election as President unless he is a citizen by "
     "birth and has attained the age of forty years."),
    ("4", "Arrest",
     "(1) A person who is arrested shall be brought before a court within forty-eight hours."),
    ("5", "Land",
     "(1) No freehold interest in land shall vest in a person who is not a citizen."),
]


class FakeEncoder:
    """Hashing bag-of-words embedder, deterministic, normalised."""
    def encode(self, texts, normalize_embeddings=True, **kw):
        from src.text_utils import tokenize
        out = np.zeros((len(texts), 64), dtype=np.float32)
        for i, t in enumerate(texts):
            for tok in tokenize(t.replace("Represent this sentence for searching relevant passages:", "")):
                out[i, sum(map(ord, tok)) % 64] += 1
        n = np.linalg.norm(out, axis=1, keepdims=True)
        return out / np.where(n == 0, 1, n)


class FakeGenerator:
    def __init__(self, reply):
        self.reply, self.calls = reply, 0

    def generate(self, question, contexts):
        self.calls += 1
        return self.reply(question, contexts) if callable(self.reply) else self.reply


class FakeScorer:
    """Entailment = share of hypothesis words found in the premise."""
    def score(self, pairs):
        from src.text_utils import tokenize
        out = []
        for p, h in pairs:
            ht, pt = set(tokenize(h)), set(tokenize(p))
            e = len(ht & pt) / max(len(ht), 1)
            c = 0.9 if "not" in h.lower().split() and e > 0.5 else 0.05
            out.append({"entail": e, "contra": c, "neutral": max(0.0, 1 - e - c)})
        return out


@pytest.fixture
def corpus():
    from src.corpus import chunk_article
    articles = {n: {"article": n, "title": title, "chapter": "", "text": text}
                for n, title, text in FAKE_ARTICLES}
    chunks = [c for a in articles.values() for c in chunk_article(a)]
    return articles, chunks, {c["chunk_id"]: c for c in chunks}
