"""Check the verifier against people (proposal 6.1: 20 dev sentence-Article pairs).

  python -m src.nli_check export   -> results/tuning/nli_pairs_to_label.csv
  (two members fill label_r1 and label_r2 with 1 = the Article supports the sentence, 0 = not)
  python -m src.nli_check score    -> agreement of the NLI model with each member, and kappa

Needs results/tuning/S3_dev_diagnostic.jsonl (made by python -m src.tune).
"""
from __future__ import annotations

import argparse
import csv
import json
import random

from . import config
from .corpus import load_articles
from .metrics import _flag, cohen_kappa, load_run
from .text_utils import strip_citations

PAIRS_PATH = config.TUNING_DIR / "nli_pairs_to_label.csv"


def export(n: int = 20) -> None:
    rows = load_run(config.TUNING_DIR / "S3_dev_diagnostic.jsonl")
    arts = load_articles()
    pairs = []
    for r in rows:
        for s in r["gates"].get("sentence_scores", []):
            for a in s["cited"]:
                if a in arts:
                    pairs.append({"id": r["id"], "sentence": strip_citations(s["sentence"]), "article": a,
                                  "article_text": arts[a]["text"], "nli_entail": s["entail"], "nli_contra": s["contra"]})
    random.Random(config.SEED).shuffle(pairs)
    pairs = pairs[:n]
    if PAIRS_PATH.exists():
        raise SystemExit(f"{PAIRS_PATH} exists; not overwriting labels")
    with open(PAIRS_PATH, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(pairs[0].keys()) + ["label_r1", "label_r2"] if pairs else ["id"])
        w.writeheader()
        w.writerows(pairs)
    print(f"Wrote {len(pairs)} pairs to {PAIRS_PATH.relative_to(config.ROOT)}")


def score() -> None:
    with open(PAIRS_PATH, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    th = json.loads(config.THRESHOLDS_PATH.read_text())["tau_e"] if config.THRESHOLDS_PATH.exists() else 0.5
    model = [float(r["nli_entail"]) >= th for r in rows]
    out = {"tau_e_used": th, "n_pairs": len(rows)}
    for who in ("r1", "r2"):
        lab = [_flag(r[f"label_{who}"]) for r in rows]
        keep = [(m, l) for m, l in zip(model, lab) if l is not None]
        out[f"agreement_model_vs_{who}"] = round(sum(m == l for m, l in keep) / len(keep), 3) if keep else None
    both = [(_flag(r["label_r1"]), _flag(r["label_r2"])) for r in rows]
    both = [(x, y) for x, y in both if x is not None and y is not None]
    out["kappa_r1_vs_r2"] = cohen_kappa([x for x, _ in both], [y for _, y in both]) if both else None
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["export", "score"])
    export() if ap.parse_args().cmd == "export" else score()
