"""Routing metrics, incomplete handling, literal vs frozen Action Accuracy, latency and cost."""
import pytest

from offline_repro import core


@pytest.fixture(scope="module")
def expected():
    return core.load_expected()


def test_primary_suite_matches_history(expected):
    rows = core.check(expected, suites=("primary",))
    assert len(rows) == 60
    assert [r for r in rows if r["status"] != "MATCH"] == []


def test_frozen_v1_4_suite_matches_frozen_reports(expected):
    rows = core.check(expected, suites=("frozen_v1_4",))
    assert len(rows) == 42
    assert [r for r in rows if r["status"] != "MATCH"] == []


def test_jev_incomplete_in_denominator_and_not_critical():
    expected_ids = {"dev": {"RG1-Q09"}, "holdout": {"RG1-Q05", "RG1-Q06", "RG1-U11"}}
    for split, ids in expected_ids.items():
        cases = core.load_gold(split)
        preds = core.load_predictions_checked(core.predictions_path("jev_1_14_0", split), cases)
        records, _ = core.hist_scorer.score_system(cases, preds)
        assert len(records) == len(cases)  # incomplete records stay in the denominator
        incomplete = {r["case_id"] for r in records if r["outcome"] == "incomplete"}
        assert incomplete == ids
        for r in records:
            if r["case_id"] in ids:
                assert r["severity"] is None  # protocol failure: no semantic severity
                assert not r["strict_correct"] and not r["effective_correct"]
    assert core.compute("jev_1_14_0", "dev").metrics["incomplete"] == 1
    assert core.compute("jev_1_14_0", "holdout").metrics["incomplete"] == 3


def test_literal_and_frozen_action_accuracy_are_different_metrics():
    m = core.compute("jev_1_14_0", "dev").metrics
    assert m["action_accuracy_literal"] == {"n": 55, "of": 58}
    assert m["frozen_action_correct"] == {"n": 51, "of": 56}  # only resolved gold; needs a resolved prediction


def test_recorded_cost_is_sum_of_stored_per_call_estimates():
    cases = core.load_gold("holdout")
    preds = core.load_predictions_checked(core.predictions_path("gemini_2_5_flash", "holdout"), cases)
    total = sum(p.meta["cost_usd"] for p in preds)
    got = core.compute("gemini_2_5_flash", "holdout").metrics["estimated_cost_per_1k_recorded_usd"]
    assert got == pytest.approx(total / 81 * 1000)


def test_no_cache_cost_uses_historical_rates():
    rates = core.rates_for("gemini_3_5_flash_lite")
    assert (rates["input_per_1m"], rates["cached_input_per_1m"], rates["output_per_1m"]) == (0.30, 0.03, 2.50)
    assert core.rates_for("jev_1_14_0")["input_per_1m"] == 0.042
    assert core.rates_for("jev_1_14_0")["output_per_1m"] == 0.0
    m = core.compute("jev_1_14_0", "holdout").metrics
    assert m["estimated_cost_per_1k_no_cache_usd"] == pytest.approx(m["estimated_cost_per_1k_recorded_usd"])


def test_no_cache_exceeds_recorded_when_tokens_were_cached():
    m = core.compute("gemini_2_5_flash", "holdout").metrics
    assert m["estimated_cost_per_1k_no_cache_usd"] > m["estimated_cost_per_1k_recorded_usd"]
