from conftest import FakeScorer

from src.text_utils import (articles_in_citation, cited_articles, sentence_ends_with_citation,
                            split_sentences, validate_question)
from src.verifier import gate0, gate1, gate2_scores


def test_citation_parsing_and_sentence_split():
    ans = "You must be 40 years old [Art. 62(1)(b)]. You must also be a citizen by birth. [Art. 62; Art. 63]"
    s = split_sentences(ans)
    assert len(s) == 2
    assert all(sentence_ends_with_citation(x) for x in s)
    assert cited_articles(ans) == ["62", "63"]
    assert articles_in_citation("[Arts. 14, 19]") == ["14", "19"]
    assert not sentence_ends_with_citation("Article 62 says 40 years.")


def test_gate1_rules():
    retrieved = ["3", "4"]
    assert gate1("A person must be forty [Art. 3].", retrieved).passed
    r = gate1("A person must be forty [Art. 3]. This is important.", retrieved)
    assert not r.passed and r.uncited_sentences == ["This is important."]
    r = gate1("A person must be forty [Art. 62].", retrieved)
    assert not r.passed and r.cited_not_retrieved == ["62"]
    r = gate1("NOT_ESTABLISHED", retrieved)
    assert not r.passed and r.not_established


def test_gate0_and_gate2(corpus):
    articles, _, _ = corpus
    assert gate0(0.71, 0.70) and not gate0(0.69, 0.70) and not gate0(None, 0.1)
    good = ["A person who is arrested shall be brought before a court within forty-eight hours [Art. 4]."]
    g = gate2_scores(good, articles, FakeScorer())
    assert g.support > 0.9 and g.passed(0.8)
    mixed = good + ["The President earns a big salary [Art. 3]."]
    g = gate2_scores(mixed, articles, FakeScorer())
    assert g.support < 0.5 and not g.passed(0.5)          # answer score = weakest sentence


def test_input_validation():
    assert validate_question("") and validate_question("   ")
    assert validate_question(12345)
    assert validate_question("x" * 600)
    assert validate_question("?!?!") and validate_question("1234")
    assert validate_question("Who can vote?") is None
