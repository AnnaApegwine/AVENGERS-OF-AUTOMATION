import re

from src import config
from src.corpus import chunk_article, load_articles, load_chunks
from src.retrieval.keyword_search import CORPUS


def test_all_systems_share_one_processed_text():
    assert CORPUS == config.ARTICLES_PATH
    articles = load_articles()
    assert list(articles) == [str(n) for n in range(1, 300)]
    assert "eighteen members" in articles["166"]["text"]
    assert "the President or his nominee" in articles["211"]["text"]
    assert "Ambassador or High Commissioner" in articles["8"]["text"]


def test_saved_chunks_are_current_and_lose_no_words():
    articles, chunks = load_articles(), load_chunks()
    assert chunks == [c for a in articles.values() for c in chunk_article(a)]
    assert len({c["chunk_id"] for c in chunks}) == len(chunks)
    assert all(len(c["body"].split()) <= 180 for c in chunks)
    for n, a in articles.items():
        words = set(re.findall(r"\w+", a["text"]))
        kept = set(re.findall(r"\w+", " ".join(c["body"] for c in chunks if c["article"] == n)))
        assert words == kept, f"Article {n}"


def test_long_article_is_chunked_under_limit():
    clauses = " ".join(f"({i}) " + "word " * 70 + "end." for i in range(1, 8))
    art = {"article": "9", "title": "Long", "text": clauses}
    chunks = chunk_article(art, max_words=180)
    assert len(chunks) > 1
    assert all(len(c["body"].split()) <= 180 for c in chunks)
    assert all(c["text"].startswith("Article 9. Long.") for c in chunks)
