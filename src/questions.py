"""Load and check the question set (data/questions/questions_draft.csv)."""
from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

from . import config

CATEGORIES = ("answerable", "ambiguous", "misleading", "unanswerable")
MIN_PER_CATEGORY = {"answerable": 24, "ambiguous": 12, "misleading": 12, "unanswerable": 12}


def load_questions(path: Path = config.QUESTIONS_PATH, split: str | None = None) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["gold"] = [str(int(x)) for x in r["gold_articles"].replace(",", ";").split(";") if x.strip()]
    if split and split != "all":
        rows = [r for r in rows if r["split"] == split]
    return rows


def check_questions(rows: list[dict]) -> list[str]:
    """Return a list of problems (empty list = OK). Also the leakage check for M3."""
    problems = []
    ids = Counter(r["id"] for r in rows)
    problems += [f"duplicate id {i}" for i, n in ids.items() if n > 1]
    texts = Counter(" ".join(r["question"].lower().split()) for r in rows)
    problems += [f"duplicate question text: {t!r}" for t, n in texts.items() if n > 1]
    for r in rows:
        if r["split"] not in ("dev", "test"):
            problems.append(f"{r['id']}: split must be dev or test")
        if r["category"] not in CATEGORIES:
            problems.append(f"{r['id']}: unknown category {r['category']!r}")
        if r["category"] == "unanswerable" and r["gold"]:
            problems.append(f"{r['id']}: unanswerable questions should have no gold Article")
        if r["category"] != "unanswerable" and not r["gold"]:
            problems.append(f"{r['id']}: needs at least one gold Article")
        for a in r["gold"]:
            if not 1 <= int(a) <= config.EXPECTED_ARTICLE_COUNT:
                problems.append(f"{r['id']}: gold Article {a} out of range")
    counts = Counter(r["category"] for r in rows)
    for c, n in MIN_PER_CATEGORY.items():
        if counts[c] < n:
            problems.append(f"only {counts[c]} {c} questions (proposal minimum {n})")
    return problems


if __name__ == "__main__":
    rows = load_questions()
    for split in ("dev", "test"):
        c = Counter(r["category"] for r in rows if r["split"] == split)
        print(split, dict(c), "total", sum(c.values()))
    probs = check_questions(rows)
    print("\n".join(probs) if probs else "Question set checks passed.")
