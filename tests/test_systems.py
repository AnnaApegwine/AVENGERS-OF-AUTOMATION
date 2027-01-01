from conftest import FakeEncoder, FakeGenerator, FakeScorer

from src.retrieval.retrievers import BM25Retriever, DenseRetriever
from src.systems import S1Keyword, S2RAG, S3Verified


def _dense(chunks):
    return DenseRetriever(chunks, encoder=FakeEncoder(), cache_dir=None)


def test_s1_returns_articles_or_abstains_on_zero_matches(corpus):
    articles, chunks, by_id = corpus
    s1 = S1Keyword(BM25Retriever(chunks), articles, by_id)
    r = s1.answer("How old to qualify for election as President?")
    assert not r["abstained"] and r["retrieved"][0]["article"] == "3"
    r = s1.answer("zebra xylophone quokka")
    assert r["abstained"] and r["reason"] == "no keyword matches"


def test_s2_always_drafts(corpus):
    articles, chunks, by_id = corpus
    gen = FakeGenerator("You must be forty [Art. 3]. Also rich.")
    r = S2RAG(_dense(chunks), gen, articles, by_id).answer("President age?")
    assert not r["abstained"] and gen.calls == 1 and r["cited"] == ["3"]   # unchecked answer goes out


def test_s3_gate0_skips_generator(corpus):
    articles, chunks, by_id = corpus
    gen = FakeGenerator("anything [Art. 3].")
    s3 = S3Verified(_dense(chunks), gen, FakeScorer(), articles, by_id, tau_r=1.01, tau_e=0.5)
    r = s3.answer("Which party won the 2020 election?")
    assert r["abstained"] and r["reason"].startswith("Gate 0") and gen.calls == 0


def test_s3_gate1_and_gate2_and_pass(corpus):
    articles, chunks, by_id = corpus
    mk = lambda reply: S3Verified(_dense(chunks), FakeGenerator(reply), FakeScorer(), articles, by_id, tau_r=0.0, tau_e=0.6)
    q = "How soon must an arrested person see a court?"
    r = mk("A person who is arrested shall be brought before a court within forty-eight hours [Art. 4].").answer(q)
    assert not r["abstained"], r["reason"]
    assert mk("Within two days. [Art. 4]. Courts are busy.").answer(q)["reason"].startswith("Gate 1")
    assert mk("The police can keep you for a month [Art. 4].").answer(q)["reason"].startswith("Gate 2")
    assert mk("NOT_ESTABLISHED").answer(q)["reason"] == "model replied NOT_ESTABLISHED"


def test_s3_diagnostic_mode_records_all_gates(corpus):
    articles, chunks, by_id = corpus
    gen = FakeGenerator("A person who is arrested shall be brought before a court within forty-eight hours [Art. 4].")
    s3 = S3Verified(_dense(chunks), gen, FakeScorer(), articles, by_id, tau_r=1.01, tau_e=0.99, diagnostic=True)
    r = s3.answer("arrested court hours")
    assert r["abstained"] and gen.calls == 1 and "support" in r["gates"]
