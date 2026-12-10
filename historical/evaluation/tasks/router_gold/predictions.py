"""
One prediction format for every router under evaluation, and adapters into it.

A prediction record (one JSON object per line in a predictions file):

    case_id        primary case id
    system         free label ("gemini", "jev", ...)
    outcome        complete | incomplete | invalid_response | api_error
    route          the six route fields; only for `complete`, else null
    partial_route  route fields the system did determine (null = undetermined);
                   optional, only for non-complete outcomes. Diagnostic only:
                   never used for routing correctness.
    error          short error text for failures (optional)
    meta           anything else (latency, tokens, model); ignored by scoring

Route fields: action, decision_status, clarification_reason, result_scope,
target_result_id, pending_resolution (null on turns without a pending
clarification).

The adapters are pure: they never call a model. A Gemini call yields either a
ConversationActionDecision or a ConversationRoutingError; a Jev call yields a
JevRoutingResult (or its to_dict()). Gemini has no `incomplete` outcome.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from app.schemas.conversation_route import (
    ClarificationReason,
    ConversationAction,
    ConversationDecisionStatus,
    PendingResolution,
    ResultScope,
)

COMPLETE = "complete"
INCOMPLETE = "incomplete"
INVALID_RESPONSE = "invalid_response"
API_ERROR = "api_error"
OUTCOMES = (COMPLETE, INCOMPLETE, INVALID_RESPONSE, API_ERROR)
# Set by the scorer for a primary case with no record; never written by a runner.
MISSING = "missing"

PREDICTION_FIELDS = (
    "action", "decision_status", "clarification_reason", "result_scope", "target_result_id", "pending_resolution",
)
_ENUMS = {
    "action": {e.value for e in ConversationAction},
    "decision_status": {e.value for e in ConversationDecisionStatus},
    "clarification_reason": {e.value for e in ClarificationReason},
    "result_scope": {e.value for e in ResultScope},
    "pending_resolution": {e.value for e in PendingResolution},
}
# ConversationRoutingError codes that mean "the model answered, but not with a valid decision".
GEMINI_INVALID_RESPONSE_CODES = frozenset({"invalid_response", "empty_response"})


class PredictionError(ValueError):
    """A malformed prediction record - a runner bug, never scored as a model error."""


@dataclass(frozen=True)
class Prediction:
    case_id: str
    system: str
    outcome: str
    route: dict[str, Any] | None = None
    partial_route: dict[str, Any] | None = None
    error: str | None = None
    meta: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.outcome not in OUTCOMES + (MISSING,):
            raise PredictionError(f"{self.case_id}: unknown outcome {self.outcome!r}")
        if self.outcome == COMPLETE:
            if self.route is None:
                raise PredictionError(f"{self.case_id}: complete prediction without route")
            _check_route(self.case_id, self.route, partial=False)
        elif self.route is not None:
            raise PredictionError(f"{self.case_id}: route given for outcome {self.outcome}")
        if self.partial_route is not None:
            if self.outcome == COMPLETE:
                raise PredictionError(f"{self.case_id}: partial_route is only for non-complete outcomes")
            _check_route(self.case_id, self.partial_route, partial=True)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Prediction:
        unknown = set(data) - {"case_id", "system", "outcome", "route", "partial_route", "error", "meta"}
        if unknown:
            raise PredictionError(f"{data.get('case_id')}: unknown keys {sorted(unknown)}")
        return cls(
            case_id=data["case_id"],
            system=data["system"],
            outcome=data["outcome"],
            route=data.get("route"),
            partial_route=data.get("partial_route"),
            error=data.get("error"),
            meta=data.get("meta") or {},
        )


def _check_route(case_id: str, route: dict[str, Any], *, partial: bool) -> None:
    unknown = set(route) - set(PREDICTION_FIELDS)
    if unknown:
        raise PredictionError(f"{case_id}: unknown route fields {sorted(unknown)}")
    for name in PREDICTION_FIELDS:
        value = route.get(name)
        if value is None:
            if not partial and name != "pending_resolution":
                raise PredictionError(f"{case_id}: complete route without {name}")
            continue
        if name == "target_result_id":
            if not isinstance(value, str):
                raise PredictionError(f"{case_id}: target_result_id must be a string")
        elif value not in _ENUMS[name]:
            raise PredictionError(f"{case_id}: invalid {name} {value!r}")


def _enum_value(value: Any) -> Any:
    return getattr(value, "value", value)


def route_from_decision(decision: Any) -> dict[str, Any]:
    """ConversationActionDecision / PendingAwareConversationActionDecision (or its dict) -> route."""
    data = decision.model_dump(mode="json") if hasattr(decision, "model_dump") else dict(decision)
    return {name: _enum_value(data.get(name)) for name in PREDICTION_FIELDS}


def prediction_from_gemini(case_id: str, *, decision: Any = None, error: BaseException | None = None,
                           system: str = "gemini", meta: dict[str, Any] | None = None) -> Prediction:
    """
    decision: what route_conversation_async returned; error: what it raised instead.
    A ConversationRoutingError with code invalid_response/empty_response is an invalid
    response; any other routing error (timeout, rate limit, provider) is an api_error.
    """
    if (decision is None) == (error is None):
        raise PredictionError(f"{case_id}: give exactly one of decision or error")
    if decision is not None:
        return Prediction(case_id, system, COMPLETE, route=route_from_decision(decision), meta=meta or {})
    code = getattr(error, "code", None)
    outcome = INVALID_RESPONSE if code in GEMINI_INVALID_RESPONSE_CODES else API_ERROR
    return Prediction(case_id, system, outcome, error=code or type(error).__name__, meta=meta or {})


def prediction_from_jev(result: Any, *, case_id: str | None = None, system: str = "jev") -> Prediction:
    """
    result: a JevRoutingResult or its to_dict(). The outcome is taken as reported.
    For incomplete/invalid answers the projection's determined field values become
    partial_route (diagnostic only).
    """
    data = result.to_dict() if hasattr(result, "to_dict") else dict(result)
    cid = case_id or data.get("case_id")
    if not cid:
        raise PredictionError("Jev result without case_id")
    outcome = data["outcome"]
    meta = {
        key: data.get(key)
        for key in ("model_answered", "latency_ms", "input_tokens", "output_tokens", "http_status")
        if data.get(key) is not None
    }
    if outcome == COMPLETE:
        return Prediction(cid, system, COMPLETE, route=route_from_decision(data["route"]), meta=meta)
    partial = None
    projection = data.get("projection")
    if projection:
        fields = projection["fields"]
        partial = {name: fields[name]["value"] for name in PREDICTION_FIELDS if name in fields}
        if not projection.get("pending_turn"):
            partial["pending_resolution"] = None
        partial = {k: v for k, v in partial.items() if v is None or k == "target_result_id" or v in _ENUMS[k]}
    error = data.get("error_type") or (
        "; ".join(projection.get("contradictions", []) + projection.get("gaps", [])) if projection else None
    )
    return Prediction(cid, system, outcome, partial_route=partial, error=error or None, meta=meta)


def load_predictions(path: str | Path) -> list[Prediction]:
    records = []
    with open(path, encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                records.append(Prediction.from_dict(json.loads(line)))
            except (KeyError, json.JSONDecodeError) as exc:
                raise PredictionError(f"{path}:{number}: {exc}") from exc
    return records


def write_predictions(path: str | Path, predictions: list[Prediction]) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        for prediction in predictions:
            handle.write(json.dumps(prediction.to_dict(), ensure_ascii=False) + "\n")
