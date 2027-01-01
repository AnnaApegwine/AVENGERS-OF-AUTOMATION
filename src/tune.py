"""Choose tau_r and tau_e for S3 on the DEV split only (M2 proposal, Section 6.1).

  python -m src.tune             run S3 once on dev with every gate computed, sweep, report
  python -m src.tune --freeze    same, then mark the chosen pair as frozen for the test run

Rule (fixed before results): among all (tau_r, tau_e) pairs whose over-abstention on
answerable dev questions is <= 25%, pick the lowest unsupported-answer rate. Ties go to
lower over-abstention, then lower refusal rate, then the smaller (less strict) thresholds.

Because the draft answer does not depend on the thresholds, S3 is run once in diagnostic
mode and every pair is scored offline from the saved gate values.
"""
from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone

from . import config
from .metrics import compute, load_labels, load_run
from .questions import load_questions
from .text_utils import cited_articles

DIAG_PATH = config.TUNING_DIR / "S3_dev_diagnostic.jsonl"


def simulate(row: dict, tau_r: float, tau_e: float) -> dict:
    """What S3 would have output for this question with these thresholds."""
    g = row["gates"]
    if row.get("rejected_input"):
        return dict(row)
    ok = (g.get("max_similarity") is not None and g["max_similarity"] >= tau_r
          and not g.get("not_established") and g.get("gate1_pass")
          and g.get("support", -1) >= tau_e and not g.get("any_contradiction"))
    out = dict(row)
    out["abstained"] = not ok
    out["cited"] = cited_articles(row.get("draft") or "") if ok else []
    return out


def sweep(rows: list[dict], labels: dict) -> list[dict]:
    results = []
    for tr in config.TAU_R_GRID:
        for te in config.TAU_E_GRID:
            m = compute([simulate(r, tr, te) for r in rows], labels)
            results.append({"tau_r": tr, "tau_e": te, **{k: m[k] for k in (
                "answers_given", "unsupported_rate", "over_abst", "correct_abst", "refusal_rate", "hit@3")}})
    return results


def choose(results: list[dict], cap: float = config.OVER_ABSTENTION_CAP) -> dict | None:
    feasible = [r for r in results if r["over_abst"] is not None and r["over_abst"] <= cap
                and r["answers_given"] > 0 and r["unsupported_rate"] is not None]
    if not feasible:
        return None
    return min(feasible, key=lambda r: (r["unsupported_rate"], r["over_abst"], r["refusal_rate"], r["tau_r"], r["tau_e"]))


def plot(results: list[dict], best: dict) -> None:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed; skipping the sweep figure")
        return
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for ax, key, fixed_key in ((axes[0], "tau_e", "tau_r"), (axes[1], "tau_r", "tau_e")):
        rs = sorted((r for r in results if r[fixed_key] == best[fixed_key]), key=lambda r: r[key])
        xs = [r[key] for r in rs]
        ax.plot(xs, [r["unsupported_rate"] if r["unsupported_rate"] is not None else float("nan") for r in rs],
                label="unsupported-answer rate")
        ax.plot(xs, [r["over_abst"] for r in rs], label="over-abstention (answerable)")
        ax.axhline(config.OVER_ABSTENTION_CAP, ls=":", c="grey", label="25% cap")
        ax.axvline(best[key], ls="--", c="black", lw=0.8)
        ax.set_xlabel(key)
        ax.set_title(f"{fixed_key} fixed at {best[fixed_key]}")
        ax.set_ylim(-0.02, 1.02)
    axes[0].legend(fontsize=8)
    fig.suptitle("S3 threshold sweep on the dev split")
    fig.tight_layout()
    fig.savefig(config.TUNING_DIR / "sweep.png", dpi=150)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rerun", action="store_true", help="re-run S3 on dev even if a diagnostic file exists")
    ap.add_argument("--freeze", action="store_true", help="freeze the chosen thresholds for the test run")
    ap.add_argument("--force", action="store_true", help="allow replacing frozen thresholds (log why!)")
    a = ap.parse_args()

    if config.THRESHOLDS_PATH.exists() and json.loads(config.THRESHOLDS_PATH.read_text()).get("frozen") and not a.force:
        raise SystemExit("Thresholds are already frozen. Re-tuning after freezing needs --force and a logged reason.")

    dev = load_questions(split="dev")
    assert all(q["split"] == "dev" for q in dev)          # never tune on test questions
    if a.rerun or not DIAG_PATH.exists():
        from .run_eval import run
        from .systems import build_system
        system = build_system("S3", tau_r=0.0, tau_e=0.0, diagnostic=True)
        run(system, dev, DIAG_PATH)
    rows = load_run(DIAG_PATH)
    dev_ids = {q["id"] for q in dev}
    if {r["id"] for r in rows} != dev_ids:
        raise SystemExit("The diagnostic file does not match the current dev questions. Run with --rerun.")

    labels = load_labels("S3", "dev")
    results = sweep(rows, labels)
    config.TUNING_DIR.mkdir(parents=True, exist_ok=True)
    with open(config.TUNING_DIR / "sweep.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        w.writeheader()
        w.writerows(results)
    best = choose(results)
    if best is None:
        raise SystemExit("No threshold pair keeps over-abstention <= 25% on dev. Inspect results/tuning/sweep.csv "
                         "(the generator or retrieval may be failing on answerable questions).")
    plot(results, best)
    out = {
        "tau_r": best["tau_r"], "tau_e": best["tau_e"], "frozen": bool(a.freeze),
        "tuned_on": "dev", "n_dev": len(dev), "over_abstention_cap": config.OVER_ABSTENTION_CAP,
        "dev_metrics": {k: best[k] for k in ("answers_given", "unsupported_rate", "over_abst", "correct_abst", "refusal_rate")},
        "labels_used": f"{len(labels)} reviewer labels" if labels else "automatic proxy only",
        "selected_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    config.THRESHOLDS_PATH.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2))
    print("Saved config/thresholds.json, results/tuning/sweep.csv and sweep.png"
          + ("" if a.freeze else ". Re-run with --freeze once the team agrees."))


if __name__ == "__main__":
    main()
