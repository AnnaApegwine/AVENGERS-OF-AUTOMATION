"""Compute the evaluation table from saved runs (M2 proposal, Section 8).

  python -m src.metrics --split test
  python -m src.metrics --split test --export-labels    (sheets for the two human reviewers)

Metrics per system:
  hit@3            gold Article among the top-3 retrieved (questions with a gold Article)
  article_correct  answerable questions: S1 = hit@3; S2/S3 = answered and cites a gold Article
                   (or the reviewers' correct_final label, when filled in)
  unsupported_rate unsupported answers / answers given (reviewers' supported_final label
                   when filled in, otherwise the automatic proxy below)
  ans_unans_mis    answers given to unanswerable + misleading questions
  correct_abst     abstentions on unanswerable / unanswerable questions
  over_abst        abstentions on answerable / answerable questions
  refusal_rate     abstentions / all questions
  median_latency_s

Automatic proxy for "supported" (used until reviewers label the answers):
  unanswerable question answered -> unsupported
  otherwise S1 -> supported if a gold Article is in its top-3 list
            S2/S3 -> supported if the answer cites at least one gold Article
The proxy cannot tell whether an answer to a misleading question accepted the false premise,
so the final report should use the reviewers' labels (and report Cohen's kappa).
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
from pathlib import Path

from . import config

SYSTEMS = ("S1", "S2", "S3")


def load_run(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(ln) for ln in f if ln.strip()]


def load_labels(system: str, split: str) -> dict[str, dict]:
    p = config.LABELS_DIR / f"{system}_{split}_labels.csv"
    if not p.exists():
        return {}
    with open(p, newline="", encoding="utf-8") as f:
        return {r["id"]: r for r in csv.DictReader(f)}


def _flag(v: str | None) -> bool | None:
    v = (v or "").strip().lower()
    if v in ("1", "y", "yes", "true", "supported", "correct"):
        return True
    if v in ("0", "n", "no", "false", "unsupported", "incorrect"):
        return False
    return None


def top_articles(row: dict, n: int = config.HIT_AT) -> list[str]:
    return [h["article"] for h in row["retrieved"][:n]]


def hit_at(row: dict, n: int = config.HIT_AT) -> bool | None:
    if not row["gold"]:
        return None
    return bool(set(row["gold"]) & set(top_articles(row, n)))


def proxy_supported(row: dict) -> bool | None:
    if row["abstained"]:
        return None
    if row["category"] == "unanswerable":
        return False
    if row["system"] == "S1":
        return bool(hit_at(row))
    return bool(set(row["gold"]) & set(row["cited"]))


def supported(row: dict, labels: dict) -> bool | None:
    if row["abstained"]:
        return None
    lab = _flag(labels.get(row["id"], {}).get("supported_final"))
    return lab if lab is not None else proxy_supported(row)


def correct(row: dict, labels: dict) -> bool | None:
    if row["category"] != "answerable":
        return None
    if row["system"] == "S1":
        return bool(hit_at(row))
    if row["abstained"]:
        return False
    lab = _flag(labels.get(row["id"], {}).get("correct_final"))
    return lab if lab is not None else bool(set(row["gold"]) & set(row["cited"]))


def _rate(num: int, den: int) -> float | None:
    return round(num / den, 3) if den else None


def compute(rows: list[dict], labels: dict | None = None) -> dict:
    labels = labels or {}
    by_cat = lambda c: [r for r in rows if r["category"] == c]
    with_gold = [r for r in rows if r["gold"]]
    answered = [r for r in rows if not r["abstained"]]
    sup = [supported(r, labels) for r in answered]
    ans_q = by_cat("answerable")
    unans = by_cat("unanswerable")
    lat = [r["latency_s"] for r in rows if r.get("latency_s") is not None]
    n_labelled = sum(1 for r in answered if _flag(labels.get(r["id"], {}).get("supported_final")) is not None)
    return {
        "n": len(rows),
        "hit@3": _rate(sum(bool(hit_at(r)) for r in with_gold), len(with_gold)),
        "article_correct": _rate(sum(bool(correct(r, labels)) for r in ans_q), len(ans_q)),
        "answers_given": len(answered),
        "unsupported_rate": _rate(sum(s is False for s in sup), len(answered)),
        "ans_unans_mis": sum(1 for r in answered if r["category"] in ("unanswerable", "misleading")),
        "correct_abst": _rate(sum(r["abstained"] for r in unans), len(unans)),
        "over_abst": _rate(sum(r["abstained"] for r in ans_q), len(ans_q)),
        "refusal_rate": _rate(sum(r["abstained"] for r in rows), len(rows)),
        "median_latency_s": round(statistics.median(lat), 3) if lat else None,
        "support_source": f"reviewers {n_labelled}/{len(answered)}, proxy for the rest",
    }


def by_category(rows: list[dict]) -> dict[str, dict]:
    out = {}
    for c in ("answerable", "ambiguous", "misleading", "unanswerable"):
        rs = [r for r in rows if r["category"] == c]
        out[c] = {"n": len(rs), "abstained": sum(r["abstained"] for r in rs),
                  "hit@3": _rate(sum(bool(hit_at(r)) for r in rs if r["gold"]), sum(1 for r in rs if r["gold"]))}
    return out


def cohen_kappa(a: list[bool], b: list[bool]) -> float | None:
    n = len(a)
    if n < 2:
        return None
    po = sum(x == y for x, y in zip(a, b)) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return round((po - pe) / (1 - pe), 3) if pe < 1 else None


def kappa_from_labels(labels: dict) -> float | None:
    pairs = [(_flag(r.get("supported_r1")), _flag(r.get("supported_r2"))) for r in labels.values()]
    pairs = [(x, y) for x, y in pairs if x is not None and y is not None]
    return cohen_kappa([x for x, _ in pairs], [y for _, y in pairs]) if pairs else None


def export_labels(rows: list[dict], system: str, split: str) -> Path:
    p = config.LABELS_DIR / f"{system}_{split}_labels.csv"
    if p.exists():
        raise SystemExit(f"{p} already exists; not overwriting reviewers' work")
    p.parent.mkdir(parents=True, exist_ok=True)
    cols = ["id", "category", "question", "gold", "answer", "cited", "proxy_supported",
            "supported_r1", "supported_r2", "supported_final", "correct_r1", "correct_r2", "correct_final", "notes"]
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            if r["abstained"]:
                continue
            w.writerow({"id": r["id"], "category": r["category"], "question": r["question"],
                        "gold": ";".join(r["gold"]), "answer": r["answer"], "cited": ";".join(r["cited"]),
                        "proxy_supported": int(bool(proxy_supported(r)))})
    return p


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--split", default="test", choices=["dev", "test"])
    ap.add_argument("--export-labels", action="store_true")
    a = ap.parse_args()
    table, cats = {}, {}
    for s in SYSTEMS:
        p = config.RUNS_DIR / f"{s}_{a.split}.jsonl"
        if not p.exists():
            continue
        rows = load_run(p)
        if a.export_labels:
            print("Wrote", export_labels(rows, s, a.split))
            continue
        labels = load_labels(s, a.split)
        table[s] = compute(rows, labels)
        table[s]["kappa_supported"] = kappa_from_labels(labels)
        cats[s] = by_category(rows)
    if a.export_labels:
        return
    if not table:
        raise SystemExit(f"No runs for split '{a.split}' in results/runs/. Run src.run_eval first.")
    cols = list(next(iter(table.values())).keys())
    md = ["| System | " + " | ".join(cols) + " |", "|" + "---|" * (len(cols) + 1)]
    md += [f"| {s} | " + " | ".join("" if v is None else str(v) for v in m.values()) + " |" for s, m in table.items()]
    md += ["", "Abstentions by category (abstained / n):", ""]
    md += ["| System | " + " | ".join(next(iter(cats.values())).keys()) + " |", "|---|---|---|---|---|"]
    md += [f"| {s} | " + " | ".join(f"{v['abstained']}/{v['n']}" for v in c.values()) + " |" for s, c in cats.items()]
    th = config.THRESHOLDS_PATH
    if th.exists():
        md += ["", "S3 thresholds: " + th.read_text().strip().replace("\n", " ")]
    out_md = config.RESULTS_DIR / f"metrics_{a.split}.md"
    out_md.write_text("\n".join(md) + "\n", encoding="utf-8")
    with open(config.RESULTS_DIR / f"metrics_{a.split}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["system"] + cols)
        w.writeheader()
        for s, m in table.items():
            w.writerow({"system": s, **m})
    print("\n".join(md))
    print(f"\nSaved results/metrics_{a.split}.md and .csv")


if __name__ == "__main__":
    main()
