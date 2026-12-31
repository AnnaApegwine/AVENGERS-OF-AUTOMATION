import json
from pathlib import Path

import pytest

from retrieval.keyword_search import KeywordSearch, load_corpus, tokenize

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def engine():
    return KeywordSearch(load_corpus())


def test_tokenize_lowercases_and_drops_stopwords():
    assert tokenize("The Right to VOTE, at 18!") == ["right", "vote", "18"]


def test_exact_title_words_find_the_article(engine):
    top, _ = engine.search("dual citizenship", k=1)[0]
    assert top["metadata"]["citation"] == "Article 8"


def test_results_are_ranked_and_limited(engine):
    scores = [score for _, score in engine.search("Parliament election", k=3)]
    assert len(scores) == 3
    assert scores == sorted(scores, reverse=True)


def test_unknown_words_return_nothing(engine):
    assert engine.search("xylophone blockchain") == []


def test_questions_are_well_formed():
    questions = json.loads((ROOT / "evaluation" / "questions.json").read_text(encoding="utf-8"))
    assert len({q["id"] for q in questions}) == len(questions)
    assert all(q["question"] and set(q["expected_articles"]) <= set(range(1, 300))
               for q in questions)
