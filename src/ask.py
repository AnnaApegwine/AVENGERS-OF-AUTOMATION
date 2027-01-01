"""Ask one question and see the whole trace (for demos and the three traced cases).

  python -m src.ask --system S3 "What is the minimum age to be a presidential candidate?"
  python -m src.ask --system S1            (interactive: type questions, empty line to quit)
"""
from __future__ import annotations

import argparse
import json

from .systems import build_system, log_result


def show(r: dict, verbose: bool) -> None:
    print(f"\n[{r['system']}] {'ABSTAIN' if r['abstained'] else 'ANSWER'}  ({r['reason']})")
    print(r["answer"])
    print("Retrieved:", ", ".join(f"Art. {h['article']} ({h['score']})" for h in r["retrieved"]) or "none")
    if verbose:
        print(json.dumps(r["gates"], indent=2, ensure_ascii=False))
        if r.get("draft"):
            print("Draft before checks:\n" + r["draft"])
    if r.get("latency_s") is not None:
        print(f"Time: {r['latency_s']} s")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("question", nargs="?")
    ap.add_argument("--system", default="S3", choices=["S1", "S2", "S3", "s1", "s2", "s3"])
    ap.add_argument("--tau-r", type=float)
    ap.add_argument("--tau-e", type=float)
    ap.add_argument("-v", "--verbose", action="store_true", help="print gate details and the draft")
    a = ap.parse_args()
    system = build_system(a.system, tau_r=a.tau_r, tau_e=a.tau_e)
    questions = [a.question] if a.question else iter(lambda: input("\nQuestion> ").strip(), "")
    for q in questions:
        r = system.answer(q)
        log_result(r, case_id="manual")
        show(r, a.verbose)


if __name__ == "__main__":
    main()
