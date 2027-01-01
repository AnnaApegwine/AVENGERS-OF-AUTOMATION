"""S1: keyword search (BM25) over the Constitution, one result per provision.

Usage (from the repository root):
    python src/retrieval/keyword_search.py "Can a Ghanaian hold dual citizenship?"
"""
import json
import re
import sys
from pathlib import Path

from rank_bm25 import BM25Okapi

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "data" / "processed" / "constitute_1996_articles.jsonl"

STOPWORDS = frozenset(
    "a an and any are as at be been by can do does for from has have he his how if in is it its "
    "may must no not of on or shall should such that the their there these they this to under "
    "was what when where which who whom will with".split()
)


def tokenize(text):
    """Split text into lowercase words and numbers, without stopwords."""
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOPWORDS]


def load_corpus(path=CORPUS):
    """Read the processed provisions, one JSON record per line."""
    with Path(path).open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


class KeywordSearch:  # pylint: disable=too-few-public-methods
    """BM25 index over a list of provision records."""

    def __init__(self, records):
        self.records = records
        # The first line repeats the document name everywhere, so index title + body only.
        self._bm25 = BM25Okapi([
            tokenize(r["metadata"]["title"] + " " + r["text"].split("\n\n", 1)[1])
            for r in records
        ])

    def search(self, query, k=5):
        """Return up to k (record, score) pairs, best first; [] if no word matches."""
        scores = self._bm25.get_scores(tokenize(query))
        ranked = sorted(range(len(scores)), key=lambda i: (-scores[i], i))
        return [(self.records[i], float(scores[i])) for i in ranked[:k] if scores[i] > 0]


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    for record, score in KeywordSearch(load_corpus()).search(" ".join(sys.argv[1:])):
        meta = record["metadata"]
        print(f"{score:6.2f}  {meta['citation']}: {meta['title']}")
