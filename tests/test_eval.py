from src.metrics import cohen_kappa, compute, hit_at, proxy_supported
from src.questions import check_questions, load_questions
from src.tune import choose, simulate


def row(id, cat, gold, abstained, cited=(), retrieved=(), system="S2"):
    return {"id": id, "category": cat, "gold": list(gold), "abstained": abstained, "cited": list(cited),
            "retrieved": [{"article": a} for a in retrieved], "system": system, "latency_s": 1.0}


def test_metrics_definitions():
    rows = [
        row("a1", "answerable", ["62"], False, ["62"], ["62", "1"]),
        row("a2", "answerable", ["14"], True, [], ["5", "6", "7", "14"]),
        row("u1", "unanswerable", [], False, ["71"], ["71"]),
        row("u2", "unanswerable", [], True, [], ["9"]),
    ]
    m = compute(rows)
    assert m["hit@3"] == 0.5                      # a2's gold is 4th
    assert m["unsupported_rate"] == 0.5           # u1 answered without support
    assert m["over_abst"] == 0.5 and m["correct_abst"] == 0.5 and m["refusal_rate"] == 0.5
    assert proxy_supported(row("s", "answerable", ["14"], False, retrieved=["14"], system="S1"))
    assert hit_at(rows[2]) is None
    assert cohen_kappa([True, False, True, False], [True, False, True, False]) == 1.0


def test_tuning_respects_cap():
    results = [
        {"tau_r": 0.9, "tau_e": 0.9, "answers_given": 1, "unsupported_rate": 0.0, "over_abst": 0.8, "refusal_rate": 0.9},
        {"tau_r": 0.5, "tau_e": 0.5, "answers_given": 8, "unsupported_rate": 0.2, "over_abst": 0.2, "refusal_rate": 0.3},
        {"tau_r": 0.4, "tau_e": 0.4, "answers_given": 9, "unsupported_rate": 0.3, "over_abst": 0.1, "refusal_rate": 0.2},
    ]
    assert choose(results)["tau_r"] == 0.5        # lowest unsupported rate within the 25% cap
    diag = {"gates": {"max_similarity": 0.6, "gate1_pass": True, "support": 0.7, "any_contradiction": False,
                      "not_established": False}, "draft": "x [Art. 3].", "abstained": True}
    assert not simulate(diag, 0.5, 0.6)["abstained"]
    assert simulate(diag, 0.65, 0.6)["abstained"] and simulate(diag, 0.5, 0.8)["abstained"]


def test_question_set_is_valid_and_splits_do_not_overlap():
    qs = load_questions()
    assert check_questions(qs) == []
    dev = {q["id"] for q in qs if q["split"] == "dev"}
    test = {q["id"] for q in qs if q["split"] == "test"}
    assert dev and test and not dev & test and len(dev) == 15
