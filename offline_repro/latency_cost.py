"""Offline latency and estimated-cost functions (NEW code for offline reproduction).

Replaces the use of the historical `telemetry.py`, whose other ~700 lines are live
instrumentation that offline reproduction does not need. The two pieces used offline are
reproduced here with the same semantics:

* `percentile` - the historical function, verbatim logic: value at index
  int(round(p * (n - 1))) of the sorted values (Python round, i.e. half-to-even);
  None for an empty list.
* `PRICING` - the historical versioned pricing constants (USD per 1,000,000 tokens) and
  `calculated_cost_usd` - the historical per-call formula with the same rounding
  (each component rounded to 10 decimals, then the sum rounded to 10 decimals).

Equivalence with the historical telemetry.py versions (SHA-256 62b9b7ee... used by the
Gemini 3.5 Flash-Lite runs, f9c6db89... used by the Jev and Gemini 2.5 Flash runs) was
verified before publication; tests/test_latency_cost.py pins the constants and edge cases.

Note: the reproduction never recomputes the stored per-call `cost_usd`. Recorded-caching
cost is the sum of the stored per-call estimates; `calculated_cost_usd` documents the rule.
"""
from __future__ import annotations

from typing import Any

# Historical pricing constants (values identical to telemetry.PRICING / telemetry.GEMINI_PRICING).
PRICING: dict[str, dict[str, Any]] = {
    "jev-1.14.0": {
        "pricing_version": "router_gold_pricing_v1",
        "input_per_1m": 0.042,
        "output_per_1m": 0.0,
        "formula": "input_tokens * input",
        "source": "https://docs.typesafe.ai/models (output tokens are free)",
    },
    "gemini-2.5-flash": {
        "pricing_version": "router_gold_pricing_v1",
        "verified_on": "2026-11-11",
        "tier_assumed": "Gemini Developer API, Paid Tier, Standard",
        "input_per_1m": 0.30,
        "cached_input_per_1m": 0.03,
        "output_per_1m": 2.50,
        "output_includes_thinking": True,
        "formula": "(prompt - cached + tool_use_prompt) * input + cached * cached_input + (candidates + thoughts) * output",
    },
    "gemini-3.5-flash-lite": {
        "pricing_version": "router_gold_pricing_v1_gemini_3_5_flash_lite",
        "verified_on": "2026-11-12",
        "tier_assumed": "Gemini Developer API, Paid Tier, Standard",
        "input_per_1m": 0.30,
        "cached_input_per_1m": 0.03,
        "output_per_1m": 2.50,
        "output_includes_thinking": True,
        "formula": "(prompt - cached + tool_use_prompt) * input + cached * cached_input + (candidates + thoughts) * output",
    },
}


def percentile(values: list[float], p: float) -> float | None:
    """Historical percentile: index int(round(p * (n - 1))) on sorted values; None if empty."""
    if not values:
        return None
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(round(p * (len(ordered) - 1))))]


def calculated_cost_usd(model: str, *, billable_input_tokens: int, billable_output_tokens: int,
                        billable_cached_input_tokens: int = 0) -> float:
    """Historical per-call estimate (telemetry.calculated_cost, consistent provider usage).

    Gemini: uncached input, cached input and output (including thinking) priced separately.
    Jev: input only; output tokens are free.
    """
    rates = PRICING[model]
    if "cached_input_per_1m" in rates:
        cached = billable_cached_input_tokens
        uncached = billable_input_tokens - cached
        parts = [uncached * rates["input_per_1m"] / 1e6, cached * rates["cached_input_per_1m"] / 1e6,
                 billable_output_tokens * rates["output_per_1m"] / 1e6]
    else:
        parts = [billable_input_tokens * rates["input_per_1m"] / 1e6, 0.0]
    parts = [round(v, 10) for v in parts]
    return round(sum(parts), 10)


def per_1k(total_usd: float, n: int) -> float:
    """Average per request x 1,000 (denominator: every call of the split, incomplete included)."""
    return total_usd / n * 1000


def recorded_cost_per_1k(stored_per_call_usd: list[float]) -> float:
    """Aggregate of the stored per-call estimates - not a reconstruction of provider billing."""
    return per_1k(sum(stored_per_call_usd), len(stored_per_call_usd))


def no_cache_cost_per_1k(model: str, calls: list[tuple[int, int | None]]) -> float:
    """No-cache sensitivity from stored (input_tokens, output_tokens): all input at the full input rate."""
    rates = PRICING[model]
    total = sum((inp * rates["input_per_1m"] + (out or 0) * rates["output_per_1m"]) / 1e6 for inp, out in calls)
    return per_1k(total, len(calls))
