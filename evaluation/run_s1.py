"""Run S1 (keyword search) on evaluation/questions.json and save the results.

Usage: python evaluation/run_s1.py
"""
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
# pylint: disable=wrong-import-position,import-error
from src.retrieval.keyword_search import CORPUS, KeywordSearch, load_corpus  # noqa: E402

QUESTIONS = ROOT / "evaluation" / "questions.json"
OUTPUT = ROOT / "evaluation" / "results" / "s1_keyword_search.json"
TOP_K = 5


def evaluate(engine, questions, k=TOP_K):
    """Return the summary scores and one result row per question."""
    rows = []
    for item in questions:
        found = [record["metadata"]["citation"] for record, _ in engine.search(item["question"], k)]
        expected = {f"Article {n}" for n in item["expected_articles"]}
        rank = next((i for i, citation in enumerate(found, 1) if citation in expected), None)
        rows.append({**item, "rank_of_first_correct": rank, "top_results": found})
    total = len(rows)
    ranks = [row["rank_of_first_correct"] for row in rows]
    summary = {f"hit@{n}": round(sum(r is not None and r <= n for r in ranks) / total, 3)
               for n in (1, 3, 5)}
    summary["mrr@5"] = round(sum(1 / r for r in ranks if r) / total, 3)
    return summary, rows


def main():
    """Run S1 on every question, save the results and list the misses."""
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    summary, rows = evaluate(KeywordSearch(load_corpus()), questions)
    result = {"system": "S1 keyword search (BM25)", "run_date": date.today().isoformat(),
              "corpus": CORPUS.relative_to(ROOT).as_posix(), "questions": len(rows),
              "summary": summary, "results": rows}
    OUTPUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(summary))
    for row in rows:
        if row["rank_of_first_correct"] != 1:
            print(row["id"], row["question"], "| expected", row["expected_articles"],
                  "| rank", row["rank_of_first_correct"], "|", row["top_results"])


if __name__ == "__main__":
    main()
