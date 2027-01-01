"""Run one system over a split and save every result.

  python -m src.run_eval --system S1 --split dev
  python -m src.run_eval --system S3 --split test     (needs frozen thresholds)
  python -m src.run_eval --system S2 --split dev --limit 3   (quick try)

Writes results/runs/<SYSTEM>_<split>.jsonl and appends to results/logs/query_log.jsonl.
"""
from __future__ import annotations

import argparse
import json

from . import config
from .questions import load_questions
from .systems import build_system, log_result


def run(system, questions: list[dict], out_path) -> list[dict]:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    with open(out_path, "w", encoding="utf-8") as f:
        for i, q in enumerate(questions, 1):
            r = system.answer(q["question"])
            row = {"id": q["id"], "split": q["split"], "category": q["category"], "gold": q["gold"], **r}
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            log_result(r, case_id=q["id"])
            rows.append(row)
            print(f"{i:>3}/{len(questions)} {q['id']:<6} {'ABSTAIN' if r['abstained'] else 'answer ':<8} {r['reason'][:70]}")
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--system", required=True, choices=["S1", "S2", "S3"])
    ap.add_argument("--split", default="dev", choices=["dev", "test"])
    ap.add_argument("--limit", type=int, help="only the first N questions (for a quick check)")
    a = ap.parse_args()
    qs = load_questions(split=a.split)
    if a.limit:
        qs = qs[:a.limit]
    system = build_system(a.system, require_frozen=(a.system == "S3" and a.split == "test"))
    suffix = f"_first{a.limit}" if a.limit else ""
    out = config.RUNS_DIR / f"{a.system}_{a.split}{suffix}.jsonl"
    run(system, qs, out)
    print(f"Saved {out.relative_to(config.ROOT)}. Next: python -m src.metrics --split {a.split}")


if __name__ == "__main__":
    main()
