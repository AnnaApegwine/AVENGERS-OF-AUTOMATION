"""Checks on S1 keyword search and its question file."""
import json
from pathlib import Path

import pytest

from src.retrieval.keyword_search import KeywordSearch, load_corpus, tokenize

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(name="engine", scope="module")
def fixture_engine():
    """S1 over the full corpus."""
    return KeywordSearch(load_corpus())


def test_tokenize_lowercases_and_drops_stopwords():
    """Case, punctuation and common words are ignored."""
    assert tokenize("The Right to VOTE, at 18!") == ["right", "vote", "18"]


def test_exact_title_words_find_the_article(engine):
    """A query using an Article's title returns that Article first."""
    top, _ = engine.search("dual citizenship", k=1)[0]
    assert top["metadata"]["citation"] == "Article 8"


def test_results_are_ranked_and_limited(engine):
    """Results come best first, and no more than k of them."""
    scores = [score for _, score in engine.search("Parliament election", k=3)]
    assert len(scores) == 3
    assert scores == sorted(scores, reverse=True)


def test_unknown_words_return_nothing(engine):
    """A query sharing no words with the text has no results."""
    assert engine.search("xylophone blockchain") == []


def test_questions_are_well_formed():
    """Question ids are unique and expected Articles exist."""
    questions = json.loads((ROOT / "evaluation" / "questions.json").read_text(encoding="utf-8"))
    assert len({q["id"] for q in questions}) == len(questions)
    assert all(q["question"] and set(q["expected_articles"]) <= set(range(1, 300))
               for q in questions)
