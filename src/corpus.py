"""The one processed text used by S1, S2 and S3, and its retrieval chunks.

src/ingestion/load_constitute.py writes data/processed/constitute_1996_articles.jsonl (the 1996
text with the three Act 527 overrides). This module reads Articles 1-299 from that file and
splits them into chunks. The preamble, schedules and oaths are not included.

Usage:
  python -m src.corpus build      (run after load_constitute.py)
  python -m src.corpus show 62
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

from . import config


def to_article(record: dict) -> dict:
    """Convert a load_constitute.py record to {article, title, chapter, text}."""
    m = record["metadata"]
    title = m["title"].capitalize() if m["title"].isupper() else m["title"]
    return {"article": str(m["number"]), "title": title,
            "chapter": f"CHAPTER {m['chapter_no']}. {m['chapter']}",
            "text": record["text"].split("\n\n", 1)[1]}


def _split_clauses(text: str) -> list[str]:
    """Split an Article on clause markers '(1)', '(2)' at line starts or after a full stop."""
    parts = re.split(r"(?:(?<=\n)|(?<=[.;:]\s))(?=\(\d+\)\s)", text)
    out: list[str] = []
    for p in parts:
        p = re.sub(r"\s+", " ", p).strip()
        if p:
            out.append(p)
    return out or [re.sub(r"\s+", " ", text).strip()]


def chunk_article(a: dict, max_words: int = config.CHUNK_MAX_WORDS,
                  overlap: int = config.CHUNK_OVERLAP_WORDS) -> list[dict]:
    """Group consecutive clauses into chunks of at most max_words words.
    Each chunk text starts with 'Article N. Title.' so both retrievers see the heading."""
    head = f"Article {a['article']}. {a['title']}.".replace("..", ".") if a["title"] else f"Article {a['article']}."
    pieces: list[str] = []
    for clause in _split_clauses(a["text"]):
        words = clause.split()
        if len(words) <= max_words:
            pieces.append(clause)
        else:   # one very long clause: sliding window
            step = max_words - overlap
            for i in range(0, len(words), step):
                pieces.append(" ".join(words[i:i + max_words]))
                if i + max_words >= len(words):
                    break
    chunks: list[dict] = []
    buf: list[str] = []
    for p in pieces:
        if buf and len(" ".join(buf + [p]).split()) > max_words:
            chunks.append(" ".join(buf))
            buf = []
        buf.append(p)
    if buf:
        chunks.append(" ".join(buf))
    return [
        {"chunk_id": f"{a['article']}-{i}", "article": a["article"], "title": a["title"],
         "body": c, "text": f"{head} {c}"}
        for i, c in enumerate(chunks)
    ]


def _read_jsonl(path: Path, command: str) -> list[dict]:
    if not path.exists():
        raise SystemExit(f"{path.relative_to(config.ROOT)} not found. Run: {command}")
    with open(path, encoding="utf-8") as f:
        return [json.loads(ln) for ln in f if ln.strip()]


def load_articles() -> dict[str, dict]:
    records = _read_jsonl(config.ARTICLES_PATH, "python src/ingestion/load_constitute.py")
    articles = [to_article(r) for r in records if r["metadata"]["kind"] == "article"]
    return {a["article"]: a for a in articles}


def load_chunks() -> list[dict]:
    return _read_jsonl(config.CHUNKS_PATH, "python -m src.corpus build")


def corpus_fingerprint(chunks: list[dict]) -> str:
    h = hashlib.sha256()
    for c in chunks:
        h.update(c["chunk_id"].encode())
        h.update(c["text"].encode())
    return h.hexdigest()[:16]


def build() -> dict:
    """Write chunks.jsonl and manifest.json from the processed Articles."""
    articles = load_articles()
    if list(articles) != [str(n) for n in range(1, config.EXPECTED_ARTICLE_COUNT + 1)]:
        raise SystemExit(f"Expected Articles 1-{config.EXPECTED_ARTICLE_COUNT} in order; "
                         f"got {len(articles)}")
    chunks = [c for a in articles.values() for c in chunk_article(a)]
    with open(config.CHUNKS_PATH, "w", encoding="utf-8", newline="\n") as f:
        for c in chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    manifest = {
        "made_from": config.ARTICLES_PATH.name,
        "n_articles": len(articles),
        "n_chunks": len(chunks),
        "chunk_max_words": config.CHUNK_MAX_WORDS,
        "chunks_fingerprint": corpus_fingerprint(chunks),
    }
    with open(config.MANIFEST_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(manifest, indent=2) + "\n")
    return manifest


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build", help="split the processed Articles into chunks")
    s = sub.add_parser("show", help="print one Article")
    s.add_argument("article")
    args = ap.parse_args(argv)
    if args.cmd == "build":
        m = build()
        print(f"Split {m['n_articles']} Articles into {m['n_chunks']} chunks.")
    else:
        a = load_articles().get(str(int(args.article)))
        if not a:
            raise SystemExit(f"Article {args.article} not in the corpus")
        print(f"Article {a['article']}: {a['title']}\n[{a['chapter']}]\n\n{a['text']}")


if __name__ == "__main__":
    main()
