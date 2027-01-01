"""Small text helpers shared by all systems: tokenising, sentence splitting, citations."""
from __future__ import annotations

import re

# A short, fixed English stopword list (kept in the repo so results do not depend on a
# library version). Without it every question would "match" through words like "the",
# and S1 could never abstain.
STOPWORDS = frozenset("""
a about above after again against all am an and any are as at be because been before
being below between both but by can could did do does doing down during each few for
from further had has have having he her here hers herself him himself his how i if in
into is it its itself just me more most my myself no nor not now of off on once only or
other our ours ourselves out over own same she should so some such than that the their
theirs them themselves then there these they this those through to too under until up
very was we were what when where which while who whom why will with would you your
yours yourself yourselves s t don shall may must also upon whether within without
someone somebody anyone anybody something get got let us tell say says said like
""".split())

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    """Lower-case word tokens with stopwords removed (used by BM25)."""
    return [t for t in _TOKEN_RE.findall(text.lower()) if t not in STOPWORDS]


# --- Citations -------------------------------------------------------------
# Accepts [Art. 62], [Art 62(1)(b)], [Article 62], [Arts. 62, 63], [Art. 14; Art. 19]
CITATION_RE = re.compile(r"\[\s*(?:Art(?:icle)?s?\.?)\s*[^\]]*\]", re.IGNORECASE)
_ART_NUM_RE = re.compile(r"\b(\d{1,3})\b")
NOT_ESTABLISHED_RE = re.compile(r"\bNOT[_ ]ESTABLISHED\b")


def articles_in_citation(citation: str) -> list[str]:
    """'[Art. 62(1)(b); Art. 63]' -> ['62', '63'] (clause numbers in brackets are ignored)."""
    inner = re.sub(r"\([^)]*\)", " ", citation)
    return [str(int(n)) for n in _ART_NUM_RE.findall(inner)]


def cited_articles(text: str) -> list[str]:
    """All Article numbers cited anywhere in text, in order, without duplicates."""
    seen: list[str] = []
    for c in CITATION_RE.findall(text):
        for a in articles_in_citation(c):
            if a not in seen:
                seen.append(a)
    return seen


def strip_citations(text: str) -> str:
    text = re.sub(r"\s+", " ", CITATION_RE.sub(" ", text))
    return re.sub(r"\s+([.,;:!?])", r"\1", text).strip()


def split_sentences(text: str) -> list[str]:
    """Split an answer into sentences without breaking inside '[Art. 62]'.

    Newlines (list items, paragraphs) also end a sentence. A citation that follows the
    full stop ('... 40 years. [Art. 62]') is kept with the sentence before it.
    """
    placeholders: list[str] = []

    def _protect(m: re.Match) -> str:
        placeholders.append(m.group(0))
        return f"\x00{len(placeholders) - 1}\x00"

    protected = CITATION_RE.sub(_protect, text.strip())
    pieces: list[str] = []
    for line in protected.splitlines():
        line = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s+", "", line).strip()   # list markers
        if not line:
            continue
        # split after . ! ? when followed by space + a capital letter, digit, quote or bracket
        parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(“])", line)
        pieces.extend(p.strip() for p in parts if p.strip())

    # Re-attach a piece that is only citations to the sentence before it.
    merged: list[str] = []
    for p in pieces:
        if re.fullmatch(r"(?:\x00\d+\x00\s*[.,;]?\s*)+", p) and merged:
            merged[-1] = merged[-1] + " " + p
        else:
            merged.append(p)

    def _restore(s: str) -> str:
        return re.sub(r"\x00(\d+)\x00", lambda m: placeholders[int(m.group(1))], s)

    return [_restore(s) for s in merged]


def sentence_ends_with_citation(sentence: str) -> bool:
    """True if the sentence closes with a citation, allowing trailing punctuation
    on either side: '... 40 years [Art. 62].' or '... 40 years. [Art. 62]'."""
    s = sentence.rstrip()
    s = re.sub(r"[.!?;:,\s]+$", "", s)
    return bool(re.search(r"\[\s*(?:Art(?:icle)?s?\.?)\s*[^\]]*\]$", s, re.IGNORECASE))


def validate_question(q: object) -> str | None:
    """Return an error message for input the agent should reject, else None."""
    from .config import MAX_QUESTION_CHARS
    if not isinstance(q, str):
        return "Please type your question as text."
    if not q.strip():
        return "The question is empty. Please type a question about the 1992 Constitution."
    if len(q) > MAX_QUESTION_CHARS:
        return f"The question is too long (over {MAX_QUESTION_CHARS} characters). Please shorten it."
    if not re.search(r"[A-Za-z]", q):
        return "The question has no words in it. Please type a question in English."
    return None
