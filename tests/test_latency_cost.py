"""Offline latency/cost functions: historical formula, constants, rounding and edge cases."""
import pytest

from offline_repro import latency_cost as lc


def test_percentile_edge_cases():
    assert lc.percentile([], 0.5) is None
    assert lc.percentile([7.0], 0.5) == 7.0 and lc.percentile([7.0], 0.95) == 7.0
    assert lc.percentile([1.0, 2.0], 0.5) == 1.0       # round(0.5) == 0 (half to even)
    assert lc.percentile([1.0, 2.0, 3.0], 0.5) == 2.0
    assert lc.percentile(list(range(4)), 0.5) == 2      # round(1.5) == 2
    assert lc.percentile(list(range(58)), 0.5) == 28    # round(28.5) == 28
    assert lc.percentile(list(range(58)), 0.95) == 54   # round(54.15) == 54
    assert lc.percentile(list(range(81)), 0.5) == 40
    assert lc.percentile(list(range(81)), 0.95) == 76
    assert lc.percentile([3.0, 1.0, 2.0], 1.0) == 3.0   # unsorted input, top percentile
    assert lc.percentile([3.0, 1.0, 2.0], 0.0) == 1.0


def test_pricing_constants():
    assert lc.PRICING["jev-1.14.0"]["input_per_1m"] == 0.042
    assert lc.PRICING["jev-1.14.0"]["output_per_1m"] == 0.0
    for m in ("gemini-2.5-flash", "gemini-3.5-flash-lite"):
        r = lc.PRICING[m]
        assert (r["input_per_1m"], r["cached_input_per_1m"], r["output_per_1m"]) == (0.30, 0.03, 2.50)
    assert lc.PRICING["gemini-2.5-flash"]["pricing_version"] == "router_gold_pricing_v1"
    assert lc.PRICING["gemini-3.5-flash-lite"]["pricing_version"] == "router_gold_pricing_v1_gemini_3_5_flash_lite"


def test_calculated_cost_formula_and_rounding():
    # one stored historical Gemini 2.5 Flash call: prompt 3470, cached 0, output 157 -> cost 0.0014335
    assert lc.calculated_cost_usd("gemini-2.5-flash", billable_input_tokens=3470, billable_output_tokens=157) == 0.0014335
    # one stored historical Jev call: 924 input tokens -> 3.8808e-05
    assert lc.calculated_cost_usd("jev-1.14.0", billable_input_tokens=924, billable_output_tokens=55) == 3.8808e-05
    got = lc.calculated_cost_usd("gemini-3.5-flash-lite", billable_input_tokens=4000,
                                 billable_cached_input_tokens=1000, billable_output_tokens=100)
    assert got == round(round(3000 * 0.30 / 1e6, 10) + round(1000 * 0.03 / 1e6, 10) + round(100 * 2.50 / 1e6, 10), 10)


def test_recorded_and_no_cache_aggregation():
    assert lc.recorded_cost_per_1k([0.001, 0.003]) == pytest.approx(2.0)
    assert lc.no_cache_cost_per_1k("gemini-2.5-flash", [(1000, 100), (2000, None)]) == pytest.approx(
        ((1000 * 0.30 + 100 * 2.50) / 1e6 + (2000 * 0.30) / 1e6) / 2 * 1000)
    assert lc.no_cache_cost_per_1k("jev-1.14.0", [(1000, 55)]) == pytest.approx(0.042)
