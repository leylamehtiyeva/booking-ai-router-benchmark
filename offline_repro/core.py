"""Offline reproduction core (NEW publication code, not part of the historical experiment).

What this module does:
  * imports the unmodified historical scorer, contract and predictions modules from
    ``historical/`` (byte-identical copies, see MANIFEST.json); the five enums that
    predictions.py imports come from the NEW compatibility module in ``compat/``;
  * loads the frozen gold and the saved predictions, checks case-ID coverage and the
    values of the per-call metadata;
  * recomputes the historical metrics and compares them with results/expected_results.json.

Importing this module has no global side effects. In particular it does not touch
``socket`` and does not change ``sys.path``:
  * the historical modules are loaded on first use (``load_historical``). ``sys.path`` is
    extended only while they are imported and restored afterwards. The packages
    ``evaluation`` and ``app`` stay registered in ``sys.modules``, because the historical
    code imports them by those absolute names;
  * the network guard (``offline_guard``) is installed explicitly by the command-line
    scripts (scripts/reproduce.py, scripts/verify_integrity.py) for the duration of a run.
    It replaces the connection functions of Python's ``socket`` module. It is an
    in-process safeguard against accidental network use, not an operating-system sandbox:
    native extensions or subprocesses are not covered by it.

What it adds on top of the historical code (documented in docs/methodology.md):
  * ``literal_action_correct`` - the literal Action Accuracy used by the final report.
    No historical implementation of this function survived; the definition is the one
    stored in results/historical/action_accuracy.json ("definition").
  * recorded-cost aggregation: the sum of the stored per-call ``cost_usd`` estimates.
    This reproduces the aggregate from saved per-call estimates; it is NOT a reconstruction
    of provider billing.
  * no-cache sensitivity: stored token counts x historical pricing constants
    (offline_repro.latency_cost.PRICING), cached tokens priced at the full input rate.
  * latency percentiles via offline_repro.latency_cost.percentile (historical formula).
"""
from __future__ import annotations

import contextlib
import json
import math
import socket
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Iterator, NamedTuple

from offline_repro import latency_cost  # NEW offline latency/cost functions (standard library only)

REPO = Path(__file__).resolve().parents[1]
HISTORICAL = REPO / "historical"
COMPAT = REPO / "compat"
DATA = REPO / "data"
EXPECTED = REPO / "results" / "expected_results.json"

GOLD = {
    "v1_4c": DATA / "gold" / "router_gold_v1_4c_primary.jsonl",  # final gold (rev 2)
    "v1_4": DATA / "gold" / "router_gold_v1_4_primary.jsonl",    # gold used at run time
}
SPLITS = ("dev", "holdout")
SUITES = ("primary", "frozen_v1_4")


class SystemSpec(NamedTuple):
    model: str          # requested and served model id recorded in meta
    record_system: str  # value of the `system` field in the saved prediction records


SYSTEMS = {
    # system id (predictions file name) -> expected record values
    "jev_1_14_0": SystemSpec("jev-1.14.0", "jev"),
    "gemini_2_5_flash": SystemSpec("gemini-2.5-flash", "gemini"),
    "gemini_3_5_flash_lite": SystemSpec("gemini-3.5-flash-lite", "gemini"),
}
REQUIRED_META = ("latency_ms", "cost_usd", "input_tokens", "output_tokens", "model_requested", "model_served")
# Composition of results/expected_results.json for the standard full reproduction:
# (suite, system id) -> number of assertions. 3 x 20 primary + 3 x 14 frozen_v1_4 = 102.
EXPECTED_COMPOSITION = {(suite, system): n for suite, n in (("primary", 20), ("frozen_v1_4", 14)) for system in SYSTEMS}


class OfflineViolation(RuntimeError):
    """Raised when code tries to open a network connection while the guard is active."""


class CoverageError(ValueError):
    """Predictions do not cover the gold split exactly, or required fields are missing or invalid."""


class ExpectedResultsError(ValueError):
    """The expected-results file is empty or malformed, or a selection contains no assertions."""


# --------------------------------------------------------------------------- network guard

_GUARDED = ((socket.socket, "connect"), (socket.socket, "connect_ex"), (socket, "create_connection"),
            (socket, "getaddrinfo"))


def _blocked(*_a: Any, **_k: Any) -> Any:
    raise OfflineViolation("network access is disabled in offline reproduction")


def enable_offline_guard() -> list[tuple[Any, str, Any]]:
    """Replace the socket connection functions; returns the previous values for restore_network()."""
    saved = [(owner, name, getattr(owner, name)) for owner, name in _GUARDED]
    for owner, name in _GUARDED:
        setattr(owner, name, _blocked)
    return saved


def restore_network(saved: list[tuple[Any, str, Any]]) -> None:
    for owner, name, value in saved:
        setattr(owner, name, value)


@contextlib.contextmanager
def offline_guard() -> Iterator[None]:
    """Block Python-level network connections for the duration of the block (see module docstring)."""
    saved = enable_offline_guard()
    try:
        yield
    finally:
        restore_network(saved)


# --------------------------------------------------------------------------- historical modules

_historical: SimpleNamespace | None = None


def _inside(module: Any, root: Path) -> bool:
    return Path(module.__file__).resolve().is_relative_to(root.resolve())


def load_historical() -> SimpleNamespace:
    """Import the unmodified historical modules from historical/ and the enums from compat/.

    sys.path is extended only during the import and restored afterwards. The historical modules
    have no function-level imports, so nothing is imported from these directories later.
    """
    global _historical
    if _historical is None:
        saved_path = list(sys.path)
        sys.path[:0] = [str(HISTORICAL), str(COMPAT)]
        try:
            from app.schemas import conversation_route as enums
            from evaluation.tasks.router_gold import predictions, scorer
        finally:
            sys.path[:] = saved_path
        for module, root in ((scorer, HISTORICAL), (predictions, HISTORICAL), (enums, COMPAT)):
            if not _inside(module, root):
                raise ImportError(
                    f"{module.__name__} was imported from {module.__file__}, not from {root}: another package "
                    "named 'evaluation' or 'app' is already loaded in this process")
        _historical = SimpleNamespace(scorer=scorer, predictions=predictions, enums=enums)
    return _historical


def __getattr__(name: str) -> Any:  # PEP 562: core.hist_scorer / core.hist_predictions load on first access
    if name == "hist_scorer":
        return load_historical().scorer
    if name == "hist_predictions":
        return load_historical().predictions
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


# --------------------------------------------------------------------------- data loading

def predictions_path(system: str, split: str) -> Path:
    return DATA / "predictions" / split / f"{system}.jsonl"


def load_gold(split: str, gold: str = "v1_4c") -> list[Any]:
    cases, _sha = load_historical().scorer.load_gold(GOLD[gold], split=split)
    return cases


def _display(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO).as_posix()
    except ValueError:
        return path.name


def _is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def meta_problems(pred: Any, *, expected_system: str | None = None, expected_model: str | None = None) -> list[str]:
    """Value checks for one prediction record; each problem names the case id and the field.

    expected_system / expected_model are optional: without them any non-empty system label and
    model id are accepted (for predictions of other routers); with them the values must match
    exactly (the fixed offline reproduction passes the values in SYSTEMS).
    """
    cid, meta, out = pred.case_id, pred.meta, []
    if not isinstance(pred.system, str) or not pred.system.strip():
        out.append(f"{cid}: system must be a non-empty string, got {pred.system!r}")
    elif expected_system is not None and pred.system != expected_system:
        out.append(f"{cid}: system is {pred.system!r}, expected {expected_system!r}")
    if not isinstance(meta, dict):
        return out + [f"{cid}: meta must be an object, got {type(meta).__name__}"]
    absent = [k for k in REQUIRED_META if k not in meta]
    if absent:
        out.append(f"{cid}: missing meta fields {absent}")
    for key in ("latency_ms", "cost_usd"):
        v = meta.get(key)
        if key in meta and not (_is_number(v) and math.isfinite(v) and v >= 0):
            out.append(f"{cid}: meta.{key} must be a finite non-negative number, got {v!r}")
    for key in ("input_tokens", "output_tokens"):
        v = meta.get(key)
        if key in meta and not (isinstance(v, int) and not isinstance(v, bool) and v >= 0):
            out.append(f"{cid}: meta.{key} must be a non-negative integer, got {v!r}")
    for key in ("model_requested", "model_served"):
        v = meta.get(key)
        if key not in meta:
            continue
        if not isinstance(v, str) or not v.strip():
            out.append(f"{cid}: meta.{key} must be a non-empty string, got {v!r}")
        elif expected_model is not None and v != expected_model:
            out.append(f"{cid}: meta.{key} is {v!r}, expected {expected_model!r}")
    return out


def load_predictions_checked(path: Path, cases: list[Any], *, expected_system: str | None = None,
                             expected_model: str | None = None) -> list[Any]:
    """Historical loader plus the coverage and metadata checks the frozen scorer leaves to its caller.

    The frozen scorer rejects duplicate and unknown case IDs, but scores a missing
    record silently as 'missing', and it ignores `meta`. Reproduction must not hide a
    missing record or an unusable latency/cost value, so every check is explicit here.
    """
    if not path.is_file():
        raise CoverageError(f"missing predictions file: {_display(path)}")
    preds = load_historical().predictions.load_predictions(path)
    ids = [p.case_id for p in preds]
    dup = sorted(i for i, n in Counter(ids).items() if n > 1)
    gold_ids = {c.case_id for c in cases}
    missing = sorted(gold_ids - set(ids))
    unknown = sorted(set(ids) - gold_ids)
    problems = []
    if dup:
        problems.append(f"duplicate case ids {dup}")
    if missing:
        problems.append(f"missing predictions for {missing}")
    if unknown:
        problems.append(f"predictions for unknown cases {unknown}")
    for p in preds:
        problems.extend(meta_problems(p, expected_system=expected_system, expected_model=expected_model))
    if problems:
        raise CoverageError(f"{_display(path)}: " + "; ".join(problems))
    return preds


def load_system_predictions(system: str, split: str, cases: list[Any]) -> list[Any]:
    """Saved predictions of one of the three historical systems, with its exact system label and model."""
    spec = SYSTEMS[system]
    return load_predictions_checked(predictions_path(system, split), cases,
                                    expected_system=spec.record_system, expected_model=spec.model)


# --------------------------------------------------------------------------- metrics

def literal_action_correct(case: Any, pred: Any) -> bool:
    """Literal Action Accuracy (final-report definition, results/historical/action_accuracy.json):
    the raw router 'action' equals the gold 'action', before any normalization; a non-complete
    outcome (incomplete / invalid_response / api_error / missing) counts as incorrect."""
    return pred.outcome == "complete" and pred.route["action"] == case.route["action"]


def percentile(values: list[float], p: float) -> float | None:
    """Historical percentile (index int(round(p * (n - 1)))), see offline_repro.latency_cost."""
    return latency_cost.percentile(values, p)


def rates_for(system: str) -> dict[str, Any]:
    return latency_cost.PRICING[SYSTEMS[system].model]


def per_1k(total_usd: float, n: int) -> float:
    return latency_cost.per_1k(total_usd, n)


@dataclass
class SplitResult:
    system: str
    split: str
    gold: str
    metrics: dict[str, Any]


def compute(system: str, split: str, gold: str = "v1_4c") -> SplitResult:
    hist_scorer = load_historical().scorer
    cases = load_gold(split, gold)
    preds = load_system_predictions(system, split, cases)
    records, missing = hist_scorer.score_system(cases, preds)
    if missing:  # unreachable after load_predictions_checked; kept as a guard
        raise CoverageError(f"scorer reported missing records {missing}")
    s = hist_scorer.summarize(records)
    by_id = {p.case_id: p for p in preds}
    n = len(cases)
    literal = sum(1 for c in cases if literal_action_correct(c, by_id[c.case_id]))
    latencies = [p.meta["latency_ms"] for p in preds]
    model = SYSTEMS[system].model
    recorded_1k = latency_cost.recorded_cost_per_1k([p.meta["cost_usd"] for p in preds])
    no_cache_1k = latency_cost.no_cache_cost_per_1k(model, [(p.meta["input_tokens"], p.meta["output_tokens"]) for p in preds])
    metrics = {
        "action_accuracy_literal": {"n": literal, "of": n},
        "strict_accuracy": {"n": s["strict_routing_accuracy"]["n"], "of": n},
        "effective_accuracy": {"n": s["effective_behavior_accuracy"]["n"], "of": n},
        "critical_errors": s["severity"]["critical"]["n"],
        "major_errors": s["severity"]["major"]["n"],
        "minor_errors": s["severity"]["minor"]["n"],
        "incomplete": s["outcomes"]["incomplete"],
        "frozen_action_correct": {"n": s["strict"]["action_accuracy"]["n"], "of": s["strict"]["action_accuracy"]["of"]},
        "latency_p50_ms": percentile(latencies, 0.5),
        "latency_p95_ms": percentile(latencies, 0.95),
        "estimated_cost_per_1k_recorded_usd": recorded_1k,
        "estimated_cost_per_1k_no_cache_usd": no_cache_1k,
    }
    return SplitResult(system, split, gold, metrics)


# --------------------------------------------------------------------------- expected values

def load_expected(path: Path = EXPECTED) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _assertions(expected: Any) -> list[dict[str, Any]]:
    items = expected.get("assertions") if isinstance(expected, dict) else None
    if not isinstance(items, list) or not items:
        raise ExpectedResultsError("expected results contain no assertions")
    return items


def check_expected_composition(expected: dict[str, Any]) -> None:
    """The expected-results file must hold exactly the standard set: 102 assertions with unique ids,
    20 primary and 14 frozen_v1_4 per system (EXPECTED_COMPOSITION)."""
    items = _assertions(expected)
    ids = [a.get("id") for a in items]
    dup = sorted(str(i) for i, n in Counter(ids).items() if n > 1)
    if dup:
        raise ExpectedResultsError(f"duplicate assertion ids {dup}")
    got = Counter((a.get("suite"), a.get("system")) for a in items)
    want = Counter(EXPECTED_COMPOSITION)
    if got != want:
        diff = {f"{suite}/{system}": f"{got.get((suite, system), 0)} (expected {want.get((suite, system), 0)})"
                for suite, system in sorted(set(got) | set(want), key=str)
                if got.get((suite, system), 0) != want.get((suite, system), 0)}
        raise ExpectedResultsError(f"unexpected composition of expected results: {diff}")


def expected_count(suites: tuple[str, ...] = SUITES, exclude_systems: tuple[str, ...] = ()) -> int:
    """Number of assertions the standard set holds for a selection."""
    return sum(n for (suite, system), n in EXPECTED_COMPOSITION.items()
               if suite in suites and system not in exclude_systems)


def select_assertions(expected: dict[str, Any], suites: tuple[str, ...] = SUITES,
                      exclude_systems: tuple[str, ...] = ()) -> list[dict[str, Any]]:
    """Assertions of the selected suites, without the excluded systems. A selection that matches
    nothing is an error: a run that checks nothing must not report success."""
    items = _assertions(expected)
    bad_suites = sorted(set(suites) - set(SUITES))
    bad_systems = sorted(set(exclude_systems) - set(SYSTEMS))
    if not suites or bad_suites:
        raise ExpectedResultsError(f"unknown or empty suite selection {list(suites)}; known suites: {list(SUITES)}")
    if bad_systems:
        raise ExpectedResultsError(f"unknown systems {bad_systems}; known systems: {sorted(SYSTEMS)}")
    selected = [a for a in items if a.get("suite") in suites and a.get("system") not in exclude_systems]
    if not selected:
        raise ExpectedResultsError(
            f"no assertions selected (suites={list(suites)}, excluded systems={list(exclude_systems)})")
    return selected


def _matches(actual: Any, expected: Any, comparison: str) -> bool:
    if comparison == "exact":
        return actual == expected
    if comparison == "round4":
        return round(float(actual), 4) == round(float(expected), 4)
    raise ValueError(f"unknown comparison {comparison!r}")


def check(expected: dict[str, Any], *, suites: tuple[str, ...] = SUITES,
          exclude_systems: tuple[str, ...] = ()) -> list[dict[str, Any]]:
    """Compare recomputed values with every expected assertion of the selected suites.

    Partial selections (one suite, some systems excluded) are allowed; an empty selection raises
    ExpectedResultsError. The composition of the whole file is checked by the scripts
    (check_expected_composition), not here, so that a partial or custom expected file can still
    be compared.
    """
    cache: dict[tuple[str, str, str], SplitResult] = {}
    rows = []
    for a in select_assertions(expected, suites, exclude_systems):
        key = (a["system"], a["split"], a["gold"])
        if key not in cache:
            cache[key] = compute(*key)
        actual = cache[key].metrics[a["metric"]]
        rows.append({**{k: a[k] for k in ("id", "suite", "system", "split", "metric", "comparison")},
                     "expected": a["expected"], "actual": actual,
                     "status": "MATCH" if _matches(actual, a["expected"], a["comparison"]) else "MISMATCH"})
    return rows
