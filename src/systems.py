"""S1, S2 and S3. Each .answer(question) returns one result dict, which is also what
gets written to the run file and the query log (handbook: test id, decision, reason/evidence, outcome)."""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone

from . import config
from .generator import build_contexts
from .text_utils import NOT_ESTABLISHED_RE, cited_articles, validate_question
from .verifier import gate0, gate1, gate2_scores


def _base(system: str, question: str) -> dict:
    return {"system": system, "question": question, "abstained": False, "answer": "",
            "retrieved": [], "cited": [], "reason": "", "gates": {},
            "time_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def _rejected(r: dict, msg: str) -> dict:
    r.update(abstained=True, answer=msg, reason="input rejected", rejected_input=True)
    return r


class S1Keyword:
    name = "S1"

    def __init__(self, retriever, articles: dict[str, dict], chunks_by_id: dict[str, dict]):
        self.retriever, self.articles, self.chunks_by_id = retriever, articles, chunks_by_id

    def answer(self, question: str) -> dict:
        r = _base(self.name, question)
        t0 = time.perf_counter()
        if (err := validate_question(question)):
            return _rejected(r, err)
        hits, info = self.retriever.retrieve(question)
        r["retrieved"] = [h.as_dict() for h in hits]
        r["gates"] = {"matched_tokens": info["matched_tokens"]}
        if not hits:
            r.update(abstained=True, answer=config.ABSTAIN_TEXT, reason="no keyword matches")
        else:
            lines = []
            for h in hits:
                snippet = self.chunks_by_id[h.chunk_ids[0]]["body"]
                snippet = snippet if len(snippet) <= 300 else snippet[:300].rsplit(" ", 1)[0] + " ..."
                lines.append(f"Article {h.article} ({h.title}): {snippet}")
            r["answer"] = "Articles to read:\n" + "\n".join(lines)
            r["cited"] = [h.article for h in hits]
            r["reason"] = "keyword results returned"
        r["latency_s"] = round(time.perf_counter() - t0, 3)
        return r


class S2RAG:
    """Retrieve, draft a cited answer, no checking. If the model itself writes
    NOT_ESTABLISHED (the prompt is the same as S3's), that is recorded as an abstention."""
    name = "S2"

    def __init__(self, retriever, generator, articles: dict[str, dict], chunks_by_id: dict[str, dict]):
        self.retriever, self.generator = retriever, generator
        self.articles, self.chunks_by_id = articles, chunks_by_id

    def _retrieve_and_generate(self, r: dict, question: str, generate: bool = True):
        hits, info = self.retriever.retrieve(question)
        r["retrieved"] = [h.as_dict() for h in hits]
        r["gates"]["max_similarity"] = info["max_similarity"]
        if not generate:
            return hits, None
        contexts = build_contexts(hits, self.articles, self.chunks_by_id)
        t = time.perf_counter()
        draft = self.generator.generate(question, contexts)
        r["generation_s"] = round(time.perf_counter() - t, 3)
        r["draft"] = draft
        return hits, draft

    def answer(self, question: str) -> dict:
        r = _base(self.name, question)
        t0 = time.perf_counter()
        if (err := validate_question(question)):
            return _rejected(r, err)
        _, draft = self._retrieve_and_generate(r, question)
        if NOT_ESTABLISHED_RE.search(draft) or not draft.strip():
            r.update(abstained=True, answer=config.ABSTAIN_TEXT, reason="model replied NOT_ESTABLISHED")
        else:
            r.update(answer=draft, cited=cited_articles(draft), reason="answered without checking")
        r["latency_s"] = round(time.perf_counter() - t0, 3)
        return r


class S3Verified(S2RAG):
    """S2 plus Gates 0-2. With diagnostic=True every gate is computed regardless of the
    thresholds (used by src.tune to sweep tau_r/tau_e offline on the dev split)."""
    name = "S3"

    def __init__(self, retriever, generator, scorer, articles, chunks_by_id,
                 tau_r: float, tau_e: float, diagnostic: bool = False):
        super().__init__(retriever, generator, articles, chunks_by_id)
        self.scorer, self.tau_r, self.tau_e, self.diagnostic = scorer, tau_r, tau_e, diagnostic

    def answer(self, question: str) -> dict:
        r = _base(self.name, question)
        r["thresholds"] = {"tau_r": self.tau_r, "tau_e": self.tau_e}
        t0 = time.perf_counter()
        if (err := validate_question(question)):
            return _rejected(r, err)

        def finish(abstain_reason: str | None, draft: str | None = None):
            if abstain_reason:
                r.update(abstained=True, answer=config.ABSTAIN_TEXT, reason=abstain_reason)
            else:
                r.update(answer=draft, cited=cited_articles(draft), reason="passed all gates")
            r["latency_s"] = round(time.perf_counter() - t0, 3)
            return r

        # Gate 0 decides whether we call the generator at all.
        hits, _ = self._retrieve_and_generate(r, question, generate=False)
        g0 = gate0(r["gates"]["max_similarity"], self.tau_r)
        r["gates"]["gate0_pass"] = g0
        if not g0 and not self.diagnostic:
            return finish(f"Gate 0: best retrieval similarity {r['gates']['max_similarity']} < tau_r {self.tau_r}")

        contexts = build_contexts(hits, self.articles, self.chunks_by_id)
        t = time.perf_counter()
        draft = self.generator.generate(question, contexts)
        r["generation_s"] = round(time.perf_counter() - t, 3)
        r["draft"] = draft

        g1 = gate1(draft, [h.article for h in hits])
        r["gates"].update(gate1_pass=g1.passed, gate1_reason=g1.reason, not_established=g1.not_established,
                          uncited_sentences=g1.uncited_sentences, cited_not_retrieved=g1.cited_not_retrieved)
        g2 = None
        if g1.passed:
            g2 = gate2_scores(g1.sentences, self.articles, self.scorer)
            r["gates"].update(support=g2.support, any_contradiction=g2.any_contradiction,
                              sentence_scores=g2.sentences, gate2_pass=g2.passed(self.tau_e))

        if not g0:
            return finish(f"Gate 0: best retrieval similarity {r['gates']['max_similarity']} < tau_r {self.tau_r}")
        if g1.not_established:
            return finish("model replied NOT_ESTABLISHED")
        if not g1.passed:
            return finish(f"Gate 1: {g1.reason}")
        if not g2.passed(self.tau_e):
            why = "a sentence is more likely contradicted than entailed" if g2.any_contradiction \
                else f"support {g2.support} < tau_e {self.tau_e}"
            return finish(f"Gate 2: {why}")
        return finish(None, draft)


# ---------------------------------------------------------------------------
def load_thresholds(require_frozen: bool = False) -> dict:
    if not config.THRESHOLDS_PATH.exists():
        if require_frozen:
            raise SystemExit("config/thresholds.json not found. Tune on the dev split first: python -m src.tune")
        return {"tau_r": 0.0, "tau_e": 0.0, "frozen": False}
    th = json.loads(config.THRESHOLDS_PATH.read_text())
    if require_frozen and not th.get("frozen"):
        raise SystemExit("Thresholds are not frozen. Run python -m src.tune --freeze before the test run.")
    return th


def build_system(name: str, *, tau_r=None, tau_e=None, diagnostic=False, require_frozen=False):
    """Build S1/S2/S3 with the real models (downloads them on first use)."""
    from .corpus import load_articles, load_chunks
    config.set_seeds()
    articles, chunks = load_articles(), load_chunks()
    chunks_by_id = {c["chunk_id"]: c for c in chunks}
    name = name.upper()
    if name == "S1":
        from .retrieval.retrievers import BM25Retriever
        return S1Keyword(BM25Retriever(chunks), articles, chunks_by_id)
    from .generator import OllamaGenerator
    from .retrieval.retrievers import DenseRetriever
    retriever = DenseRetriever(chunks)
    if name == "S2":
        return S2RAG(retriever, OllamaGenerator(), articles, chunks_by_id)
    if name == "S3":
        from .verifier import NLIScorer
        if tau_r is None or tau_e is None:
            th = load_thresholds(require_frozen=require_frozen)
            tau_r = th["tau_r"] if tau_r is None else tau_r
            tau_e = th["tau_e"] if tau_e is None else tau_e
        return S3Verified(retriever, OllamaGenerator(), NLIScorer(), articles, chunks_by_id,
                          tau_r=tau_r, tau_e=tau_e, diagnostic=diagnostic)
    raise SystemExit(f"Unknown system {name}; use S1, S2 or S3")


def log_result(r: dict, case_id: str | None = None) -> None:
    config.LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    entry = {"case_id": case_id, "system": r["system"], "time_utc": r["time_utc"],
             "question": r["question"], "decision": "abstain" if r["abstained"] else "answer",
             "reason": r["reason"], "retrieved": [h["article"] for h in r["retrieved"]],
             "cited": r["cited"], "latency_s": r.get("latency_s")}
    with open(config.LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
