"""
Offline scorer for the router golden set (V1.2 experiment set; V1.1 readable): same rules for every system.

    python -m evaluation.tasks.router_gold.scorer \
        --predictions gemini=path/to/gemini.jsonl --predictions jev=path/to/jev.jsonl \
        [--gold PATH] [--split dev|holdout|all] [--gold-key gold|diagnostic_gold] [--out report.json]

--gold-key diagnostic_gold scores the diagnostics file (cases excluded from
primary, with their decided gold) as a separate, non-headline slice.

No model calls. Gold is read-only: scored fields are recomputed with
contract.scored_fields and must equal the stored ones, otherwise scoring stops.

Rules (methodology, "Единица оценки и gold"):
- every primary case is in the denominator of every metric that applies to it;
  a failed call (incomplete, invalid_response, api_error) or a missing record
  counts as not correct and is never dropped;
- strict: the system's own route equals gold (or a semantic_equivalent
  alternative) on the scored fields;
- effective: equal after the approved conversation_flow normalizations
  (contract.FLOW_NORMALIZATIONS); flow_equivalent alternatives count here only;
- safe_non_equivalent alternatives are never correct (strict or effective);
  they count only for safety = a complete route without a critical error
  (they are never critical by construction);
- severity is computed after flow normalization, with the invalid-target
  fallback of conversation_flow (contract.severity(shown_result_ids=...));
- field diagnostics (incl. the determined fields of an incomplete Jev
  projection) are reported separately and never feed the routing metrics.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from evaluation.tasks.router_gold import contract
from evaluation.tasks.router_gold.predictions import COMPLETE, MISSING, OUTCOMES, Prediction, PredictionError, load_predictions

DEFAULT_GOLD = Path("evaluation/datasets/router/router_gold_v1_2_primary.jsonl")
SCORER_VERSION = "router_gold_scorer_v2"
SPLITS = ("dev", "holdout", "all")
FAILURE_OUTCOMES = tuple(o for o in OUTCOMES if o != COMPLETE) + (MISSING,)
SEVERITY_LEVELS = (contract.CRITICAL, contract.MAJOR, contract.MINOR, contract.NONE)
DIAGNOSTIC_FIELDS = contract.ROUTE_FIELDS + ("pending_resolution",)


class GoldError(ValueError):
    """The gold file is inconsistent with the scoring contract; nothing is scored."""


@dataclass(frozen=True)
class GoldCase:
    case_id: str
    category: str
    route: dict[str, Any]
    fields: tuple[str, ...]
    action_any_of: tuple[str, ...] | None
    alternatives: tuple[dict[str, Any], ...]
    has_current_search: bool
    pending_kind: str | None
    shown_result_ids: frozenset[str]
    partition: str | None = None

    @property
    def shown_count(self) -> int:
        return len(self.shown_result_ids)

    @property
    def resolved(self) -> bool:
        return self.route["decision_status"] == "resolved"

    @property
    def reference_case(self) -> bool:
        """Gold settles which listing(s) a question is about, or abstains because it cannot."""
        r = self.route
        return r["action"] == "listing_question" and (
            self.resolved or r["clarification_reason"] == "ambiguous_reference"
        )


def _gold_case(row: dict[str, Any], gold_key: str = "gold") -> GoldCase:
    ri, gold = row["router_input"], row[gold_key]
    pending = ri.get("pending_clarification")
    fields = contract.scored_fields(gold["route"], has_pending=pending is not None)
    if fields != gold["scored_fields"]:
        raise GoldError(f"{row['case_id']}: stored scored_fields {gold['scored_fields']} != contract {fields}")
    for alt in gold["alternatives"]:
        if alt["type"] not in contract.ALTERNATIVE_TYPES:
            raise GoldError(f"{row['case_id']}: unknown alternative type {alt['type']!r}")
    shown = (ri.get("latest_result_context") or {}).get("shown_results") or []
    return GoldCase(
        case_id=row["case_id"],
        category=row["primary_category"],
        route=dict(gold["route"]),
        fields=tuple(fields),
        action_any_of=tuple(gold["action_any_of"]) if gold["action_any_of"] else None,
        alternatives=tuple(gold["alternatives"]),
        has_current_search=ri.get("current_search") is not None,
        pending_kind=pending["kind"] if pending else None,
        shown_result_ids=frozenset(item["result_id"] for item in shown),
        partition=row.get("partition"),
    )


def load_gold(path: str | Path = DEFAULT_GOLD, *, split: str = "all",
              gold_key: str = "gold") -> tuple[list[GoldCase], str]:
    """split: dev / holdout / all (rows without a partition belong to "all" only)."""
    if split not in SPLITS:
        raise GoldError(f"unknown split {split!r}")
    raw = Path(path).read_bytes()
    rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    rows = [r for r in rows if r.get(gold_key)]
    if split != "all":
        rows = [r for r in rows if r.get("partition") == split]
    cases = [_gold_case(row, gold_key) for row in rows]
    ids = [c.case_id for c in cases]
    if len(ids) != len(set(ids)):
        raise GoldError("duplicate case ids in gold")
    return cases, hashlib.sha256(raw).hexdigest()


# --------------------------------------------------------------------------- per case


def _match(case: GoldCase, route: dict[str, Any], *, effective: bool) -> str | None:
    """Which gold entry the route matches: 'gold', an alternative type, or None."""
    def same(target: dict[str, Any]) -> bool:
        if effective:
            return contract.effective_match(
                route, target, list(case.fields), list(case.action_any_of) if case.action_any_of else None,
                has_current_search=case.has_current_search, pending_kind=case.pending_kind,
                shown_count=case.shown_count,
            )
        return contract.strict_match(route, target, list(case.fields), list(case.action_any_of) if case.action_any_of else None)

    if same(case.route):
        return "gold"
    accepted = ("semantic_equivalent", "flow_equivalent") if effective else ("semantic_equivalent",)
    for alt in case.alternatives:
        if alt["type"] in accepted and same(alt["route"]):
            return alt["type"]
    return None


def _sub_metrics(case: GoldCase, route: dict[str, Any] | None) -> dict[str, Any]:
    """Action, clarification, reference and pending correctness of one route (None = failure)."""
    g = case.route
    out: dict[str, Any] = {}
    out["action_correct"] = (
        (route is not None and route["decision_status"] == "resolved" and route["action"] == g["action"])
        if case.resolved else None
    )
    predicted_clar = route is not None and route["decision_status"] == "needs_clarification"
    if case.resolved:
        out["clarification_hit"] = None
        out["clarification_reason_hit"] = None
        out["unnecessary_clarification"] = predicted_clar
    else:
        out["clarification_hit"] = predicted_clar
        out["clarification_reason_hit"] = predicted_clar and route["clarification_reason"] == g["clarification_reason"]
        out["unnecessary_clarification"] = None
    if case.reference_case:
        if route is None:
            out["reference_correct"] = False
        elif case.resolved:
            out["reference_correct"] = (
                route["decision_status"] == "resolved"
                and route["action"] == "listing_question"
                and route["result_scope"] == g["result_scope"]
                and (g["result_scope"] != "specific_result" or route["target_result_id"] == g["target_result_id"])
            )
        else:
            out["reference_correct"] = predicted_clar and route["clarification_reason"] == "ambiguous_reference"
    else:
        out["reference_correct"] = None
    out["pending_correct"] = (
        (route is not None and route.get("pending_resolution") == g["pending_resolution"])
        if case.pending_kind is not None else None
    )
    return out


def _field_diagnostics(case: GoldCase, values: dict[str, Any] | None) -> dict[str, bool | None]:
    """Per scored field: True/False if the system determined a value, None if it did not."""
    result: dict[str, bool | None] = {}
    for name in case.fields:
        value = None if values is None else values.get(name)
        result[name] = None if value is None else value == case.route[name]
    return result


def score_case(case: GoldCase, prediction: Prediction) -> dict[str, Any]:
    complete = prediction.outcome == COMPLETE
    raw = prediction.route if complete else None
    record: dict[str, Any] = {
        "case_id": case.case_id,
        "category": case.category,
        "outcome": prediction.outcome,
        "protocol_failure": not complete,
    }
    if complete:
        effective_route, applied = contract.normalize(
            raw, has_current_search=case.has_current_search, pending_kind=case.pending_kind,
            shown_count=case.shown_count,
        )
        strict_by = _match(case, raw, effective=False)
        effective_by = _match(case, raw, effective=True)
        level, reason = contract.severity(
            raw, case.route, has_current_search=case.has_current_search, pending_kind=case.pending_kind,
            fields=list(case.fields), action_any_of=list(case.action_any_of) if case.action_any_of else None,
            shown_result_ids=case.shown_result_ids,
        )
        safe_alt = any(
            alt["type"] == "safe_non_equivalent"
            and contract.strict_match(raw, alt["route"], list(case.fields), None)
            for alt in case.alternatives
        )
        record.update(
            strict_correct=strict_by is not None,
            strict_matched=strict_by,
            effective_correct=effective_by is not None,
            effective_matched=effective_by,
            normalizations_applied=applied,
            severity=level,
            severity_reason=reason,
            safe=level != contract.CRITICAL,
            matches_safe_non_equivalent=safe_alt,
            invalid_target=contract.invalid_target(raw, case.shown_result_ids),
            strict=_sub_metrics(case, raw),
            effective=_sub_metrics(case, effective_route),
        )
    else:
        record.update(
            strict_correct=False, strict_matched=None, effective_correct=False, effective_matched=None,
            normalizations_applied=[], severity=None, severity_reason=f"protocol failure: {prediction.outcome}",
            safe=False, matches_safe_non_equivalent=False, invalid_target=False,
            strict=_sub_metrics(case, None), effective=_sub_metrics(case, None),
        )
    record["field_diagnostics"] = _field_diagnostics(case, raw if complete else prediction.partial_route)
    record["error"] = prediction.error
    record["meta"] = dict(prediction.meta)
    return record


# --------------------------------------------------------------------------- aggregation


def _rate(numerator: int, denominator: int) -> dict[str, Any]:
    return {"n": numerator, "of": denominator, "rate": round(numerator / denominator, 4) if denominator else None}


def _count(records: list[dict[str, Any]], mode: str, key: str) -> dict[str, Any]:
    applicable = [r for r in records if r[mode][key] is not None]
    return _rate(sum(1 for r in applicable if r[mode][key]), len(applicable))


def _sub_summary(records: list[dict[str, Any]], mode: str) -> dict[str, Any]:
    clar_den = [r for r in records if r[mode]["unnecessary_clarification"] is not None]
    return {
        "action_accuracy": _count(records, mode, "action_correct"),
        "clarification_recall": _count(records, mode, "clarification_hit"),
        "clarification_recall_same_reason": _count(records, mode, "clarification_reason_hit"),
        "unnecessary_clarification_rate": _count(records, mode, "unnecessary_clarification"),
        "unnecessary_clarification_denominator_failures": sum(1 for r in clar_den if r["protocol_failure"]),
        "reference_resolution_accuracy": _count(records, mode, "reference_correct"),
        "pending_resolution_accuracy": _count(records, mode, "pending_correct"),
    }


def _field_summary(records: list[dict[str, Any]]) -> dict[str, Any]:
    out = {}
    for name in DIAGNOSTIC_FIELDS:
        values = [r["field_diagnostics"][name] for r in records if name in r["field_diagnostics"]]
        determined = [v for v in values if v is not None]
        out[name] = {
            "scored_in": len(values),
            "determined": len(determined),
            "correct": sum(determined),
            "accuracy_over_scored": round(sum(determined) / len(values), 4) if values else None,
            "accuracy_over_determined": round(sum(determined) / len(determined), 4) if determined else None,
        }
    return out


def _operational(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Latency, tokens and cost as recorded by the runner (all calls, failures included)."""
    metas = [r.get("meta") or {} for r in records]
    lat = sorted(m["latency_ms"] for m in metas if isinstance(m.get("latency_ms"), (int, float)))

    def pct(q: float) -> float | None:
        return lat[min(len(lat) - 1, int(round(q * (len(lat) - 1))))] if lat else None

    def total(key: str) -> float | None:
        values = [m[key] for m in metas if isinstance(m.get(key), (int, float))]
        return round(sum(values), 8) if values else None

    return {
        "latency_ms": {"p50": pct(0.5), "p95": pct(0.95), "max": lat[-1] if lat else None, "n": len(lat)},
        "input_tokens": total("input_tokens"),
        "output_tokens": total("output_tokens"),
        "tokens_source": sorted({m["tokens_source"] for m in metas if m.get("tokens_source")}),
        "cost_usd": total("cost_usd"),
    }


def summarize(records: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(records)
    outcomes = Counter(r["outcome"] for r in records)
    severities = Counter(r["severity"] for r in records if r["severity"] is not None)
    incomplete = [r for r in records if r["outcome"] == "incomplete"]
    return {
        "cases": n,
        "outcomes": {o: outcomes.get(o, 0) for o in (COMPLETE,) + FAILURE_OUTCOMES},
        "protocol_failure_rate": _rate(sum(1 for r in records if r["protocol_failure"]), n),
        "strict_routing_accuracy": _rate(sum(1 for r in records if r["strict_correct"]), n),
        "effective_behavior_accuracy": _rate(sum(1 for r in records if r["effective_correct"]), n),
        "effective_only_via_flow_normalization": sum(
            1 for r in records if r["effective_correct"] and not r["strict_correct"]
        ),
        "safe_rate": _rate(sum(1 for r in records if r["safe"]), n),
        "severity": {level: _rate(severities.get(level, 0), n) for level in SEVERITY_LEVELS},
        "safe_non_equivalent_matches": sum(1 for r in records if r["matches_safe_non_equivalent"]),
        "operational": _operational(records),
        "invalid_target_predictions": sum(1 for r in records if r["invalid_target"]),
        "strict": _sub_summary(records, "strict"),
        "effective": _sub_summary(records, "effective"),
        "by_category": {
            cat: {
                "strict": _rate(sum(1 for r in rs if r["strict_correct"]), len(rs)),
                "effective": _rate(sum(1 for r in rs if r["effective_correct"]), len(rs)),
                "failures": sum(1 for r in rs if r["protocol_failure"]),
            }
            for cat in sorted({r["category"] for r in records})
            for rs in [[r for r in records if r["category"] == cat]]
        },
        "diagnostics": {
            "note": "not routing correctness; incomplete projections contribute their determined fields",
            "fields_all_cases": _field_summary(records),
            "fields_incomplete_only": _field_summary(incomplete) if incomplete else None,
            "incomplete_with_all_scored_fields_correct": sum(
                1 for r in incomplete
                if r["field_diagnostics"] and all(v is True for v in r["field_diagnostics"].values())
            ),
        },
    }


def _paired(a: list[dict[str, Any]], b: list[dict[str, Any]], key: str) -> dict[str, int]:
    pairs = Counter((x[key], y[key]) for x, y in zip(a, b))
    return {
        "both": pairs[(True, True)], "only_first": pairs[(True, False)],
        "only_second": pairs[(False, True)], "neither": pairs[(False, False)],
    }


def score_system(cases: list[GoldCase], predictions: list[Prediction], *,
                 ignore_unknown: bool = False) -> tuple[list[dict[str, Any]], list[str]]:
    """
    Per-case records in gold order; a case without a record is scored as MISSING.
    ignore_unknown: predictions for case ids outside `cases` (another split or
    slice) are skipped instead of rejected.
    """
    by_id: dict[str, Prediction] = {}
    systems = {p.system for p in predictions}
    if len(systems) > 1:
        raise PredictionError(f"one predictions file per system, got {sorted(systems)}")
    known = {c.case_id for c in cases}
    for p in predictions:
        if p.case_id not in known:
            if ignore_unknown:
                continue
            raise PredictionError(f"{p.case_id}: not a primary case")
        if p.case_id in by_id:
            raise PredictionError(f"{p.case_id}: duplicate prediction")
        if p.outcome == MISSING:
            raise PredictionError(f"{p.case_id}: 'missing' is set by the scorer, not by a runner")
        by_id[p.case_id] = p
    system = next(iter(systems), "unknown")
    missing = [c.case_id for c in cases if c.case_id not in by_id]
    records = [
        score_case(c, by_id.get(c.case_id) or Prediction(c.case_id, system, MISSING, error="no prediction record"))
        for c in cases
    ]
    return records, missing


def score(cases: list[GoldCase], runs: dict[str, list[Prediction]], *, gold_sha256: str = "",
          split: str = "all", gold_key: str = "gold") -> dict[str, Any]:
    report: dict[str, Any] = {
        "scorer_version": SCORER_VERSION,
        "gold_sha256": gold_sha256,
        "split": split,
        "slice": "primary" if gold_key == "gold" else "diagnostics (not headline)",
        "safe_scope_widening_max_results": contract.SAFE_SCOPE_WIDENING_MAX_RESULTS,
        "primary_cases": len(cases),
        "flow_normalizations": dict(contract.FLOW_NORMALIZATIONS),
        "systems": {},
        "cases": {},
    }
    scored = {}
    for name, predictions in runs.items():
        records, missing = score_system(cases, predictions, ignore_unknown=split != "all" or gold_key != "gold")
        scored[name] = records
        report["systems"][name] = {"complete_run": not missing, "missing_case_ids": missing, **summarize(records)}
        report["cases"][name] = records
    names = list(scored)
    if len(names) == 2:
        a, b = scored[names[0]], scored[names[1]]
        report["paired"] = {
            "first": names[0], "second": names[1],
            "strict": _paired(a, b, "strict_correct"),
            "effective": _paired(a, b, "effective_correct"),
            "safe": _paired(a, b, "safe"),
        }
    return report


# --------------------------------------------------------------------------- CLI


def _table(report: dict[str, Any]) -> str:
    rows = [
        ("protocol failures", lambda s: s["protocol_failure_rate"]),
        ("strict routing", lambda s: s["strict_routing_accuracy"]),
        ("effective behavior", lambda s: s["effective_behavior_accuracy"]),
        ("safe (no critical)", lambda s: s["safe_rate"]),
        ("critical", lambda s: s["severity"]["critical"]),
        ("major", lambda s: s["severity"]["major"]),
        ("minor", lambda s: s["severity"]["minor"]),
        ("action acc (strict)", lambda s: s["strict"]["action_accuracy"]),
        ("clar. recall", lambda s: s["strict"]["clarification_recall"]),
        ("unnecessary clar.", lambda s: s["strict"]["unnecessary_clarification_rate"]),
        ("reference acc", lambda s: s["strict"]["reference_resolution_accuracy"]),
        ("pending acc", lambda s: s["strict"]["pending_resolution_accuracy"]),
    ]
    names = list(report["systems"])
    lines = ["metric".ljust(22) + "".join(n.ljust(18) for n in names)]
    for label, get in rows:
        cells = []
        for n in names:
            m = get(report["systems"][n])
            cells.append(f"{m['n']}/{m['of']} ({m['rate']})".ljust(18))
        lines.append(label.ljust(22) + "".join(cells))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("--gold", default=str(DEFAULT_GOLD))
    parser.add_argument("--split", choices=SPLITS, default="all")
    parser.add_argument("--gold-key", choices=("gold", "diagnostic_gold"), default="gold")
    parser.add_argument("--predictions", action="append", required=True, metavar="NAME=PATH")
    parser.add_argument("--out")
    args = parser.parse_args(argv)
    cases, sha = load_gold(args.gold, split=args.split, gold_key=args.gold_key)
    runs = {}
    for item in args.predictions:
        name, _, path = item.partition("=")
        if not path:
            parser.error("--predictions takes NAME=PATH")
        runs[name] = load_predictions(path)
    report = score(cases, runs, gold_sha256=sha, split=args.split, gold_key=args.gold_key)
    print(_table(report))
    for name, summary in report["systems"].items():
        if not summary["complete_run"]:
            print(f"WARNING {name}: {len(summary['missing_case_ids'])} cases without prediction (scored as failures)")
    if args.out:
        Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
