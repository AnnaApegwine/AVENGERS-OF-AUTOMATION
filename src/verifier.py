"""S3 verification gates (M2 proposal, Section 6.1).

Gate 0  retrieval support : best cosine similarity >= tau_r, else abstain before generating
Gate 1  citation grounding: every sentence ends with a citation, and every cited Article
                            is in the retrieved top-k; a NOT_ESTABLISHED reply is an abstention
Gate 2  support score     : NLI (premise = cited Article text in windows, hypothesis =
                            sentence without citations); sentence support = max entailment
                            over windows; answer support s = min over sentences;
                            pass if s >= tau_e and no sentence is more likely contradicted
                            than entailed (max contradiction > max entailment over windows).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import config
from .text_utils import (NOT_ESTABLISHED_RE, cited_articles, sentence_ends_with_citation,
                         split_sentences, strip_citations)


def gate0(max_similarity: float | None, tau_r: float) -> bool:
    return max_similarity is not None and max_similarity >= tau_r


@dataclass
class Gate1Result:
    passed: bool
    not_established: bool
    sentences: list[str] = field(default_factory=list)
    uncited_sentences: list[str] = field(default_factory=list)
    cited: list[str] = field(default_factory=list)
    cited_not_retrieved: list[str] = field(default_factory=list)
    reason: str = ""


def _is_clarifying(sentence: str) -> bool:
    return config.EXEMPT_CLARIFYING_QUESTIONS and strip_citations(sentence).rstrip().endswith("?")


def gate1(answer: str, retrieved_articles: list[str]) -> Gate1Result:
    if NOT_ESTABLISHED_RE.search(answer) or not answer.strip():
        return Gate1Result(False, True, reason="model replied NOT_ESTABLISHED" if answer.strip() else "empty reply")
    sentences = split_sentences(answer)
    uncited = [s for s in sentences if not sentence_ends_with_citation(s) and not _is_clarifying(s)]
    cited = cited_articles(answer)
    outside = [a for a in cited if a not in set(retrieved_articles)]
    reasons = []
    if uncited:
        reasons.append(f"{len(uncited)} sentence(s) without a citation")
    if outside:
        reasons.append(f"cites Article(s) not retrieved: {', '.join(outside)}")
    if not cited:
        reasons.append("no citations")
    return Gate1Result(not reasons, False, sentences, uncited, cited, outside, "; ".join(reasons))


def premise_windows(text: str, window: int = config.NLI_WINDOW_WORDS,
                    stride: int = config.NLI_STRIDE_WORDS) -> list[str]:
    words = text.split()
    if len(words) <= window:
        return [" ".join(words)]
    out = []
    for i in range(0, len(words), stride):
        out.append(" ".join(words[i:i + window]))
        if i + window >= len(words):
            break
    return out


class NLIScorer:
    """cross-encoder/nli-deberta-v3-base via transformers. Returns probabilities for
    entailment / contradiction / neutral for (premise, hypothesis) pairs."""

    def __init__(self, model_name: str = config.NLI_MODEL, device: str = "cpu"):
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer
        self.torch = torch
        self.tok = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_name).to(device).eval()
        self.device = device
        labels = {i: l.lower() for i, l in self.model.config.id2label.items()}
        self.idx = {name: next(i for i, l in labels.items() if l.startswith(name))
                    for name in ("entail", "contra", "neutral")}

    def score(self, pairs: list[tuple[str, str]]) -> list[dict]:
        if not pairs:
            return []
        enc = self.tok([p for p, _ in pairs], [h for _, h in pairs], truncation="only_first",
                       max_length=512, padding=True, return_tensors="pt").to(self.device)
        with self.torch.no_grad():
            probs = self.model(**enc).logits.softmax(-1).cpu().numpy()
        return [{"entail": float(p[self.idx["entail"]]), "contra": float(p[self.idx["contra"]]),
                 "neutral": float(p[self.idx["neutral"]])} for p in probs]


@dataclass
class Gate2Result:
    support: float                      # s = min sentence support
    any_contradiction: bool
    sentences: list[dict]

    def passed(self, tau_e: float) -> bool:
        return self.support >= tau_e and not self.any_contradiction


def gate2_scores(sentences: list[str], articles: dict[str, dict], scorer) -> Gate2Result:
    """Score each cited sentence against the full text of the Article(s) it cites."""
    rows = []
    for s in sentences:
        if _is_clarifying(s):
            continue
        hyp = strip_citations(s)
        cites = cited_articles(s)
        pairs = [(w, hyp) for a in cites if a in articles for w in premise_windows(articles[a]["text"])]
        probs = scorer.score(pairs) if pairs else []
        ent = max((p["entail"] for p in probs), default=0.0)
        con = max((p["contra"] for p in probs), default=0.0)
        rows.append({"sentence": s, "cited": cites, "n_windows": len(pairs),
                     "entail": round(ent, 4), "contra": round(con, 4), "contradicted": con > ent})
    support = min((r["entail"] for r in rows), default=0.0)
    return Gate2Result(round(support, 4), any(r["contradicted"] for r in rows), rows)
