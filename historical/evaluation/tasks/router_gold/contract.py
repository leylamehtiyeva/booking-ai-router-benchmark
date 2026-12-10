"""
Scoring contract for the router golden set (V1.1).

Pure functions over plain dict routes - no model calls, no dataset I/O. Used
by the builder (to derive scored fields), by the offline validator (to check
that gold and typed alternatives are mutually consistent) and, later, by the
scorer. A "route" is a dict with the router-output fields:

    action, decision_status, clarification_reason, result_scope,
    target_result_id, pending_resolution (None on turns without pending)

Three separate notions, never merged into one number:

- strict match:    the router's own output equals gold on the scored fields;
- effective match: equal after the deterministic conversation_flow
                   normalizations listed in FLOW_NORMALIZATIONS;
- severity:        what the (normalized) prediction would do to the
                   application, independent of whether it is "correct".
"""

from __future__ import annotations

from typing import Any

ROUTE_FIELDS = ("action", "decision_status", "clarification_reason", "result_scope", "target_result_id")
PERSISTENT_ACTIONS = frozenset({"start_search", "update_search"})

ALTERNATIVE_TYPES = ("semantic_equivalent", "flow_equivalent", "safe_non_equivalent")

# Severity levels, most severe first.
CRITICAL = "critical"
MAJOR = "major"
MINOR = "minor"
NONE = "none"

# Largest shown set the safe scope widening applies to (production shows top_n=5).
SAFE_SCOPE_WIDENING_MAX_RESULTS = 5

FLOW_NORMALIZATIONS = {
    "update_without_search_to_start": (
        "conversation_flow._execute_decision: update_search with no current search is executed as start_search"
    ),
    "unscoped_listing_continuation_to_current_results": (
        "conversation_flow._continuation_decision: a listing_question continuation of an ambiguous_action pending "
        "with result_scope not_applicable is answered for the whole shown set"
    ),
    "unidentified_reference_to_current_results": (
        "conversation_flow._execute_decision (safe scope widening, owner policy 2026-11-08): on a turn without a "
        "pending clarification, a listing_question abstention with ambiguous_reference over 1..5 shown results is "
        "answered for the whole shown set (current_results); no listing is guessed and the search is not changed"
    ),
}


def scored_fields(gold: dict[str, Any], *, has_pending: bool) -> list[str]:
    """
    Uniform rule (V1.1, unchanged in V1.2):
    - resolved: every route field;
    - needs_clarification / ambiguous_action: status and reason; action is a
      non-executed guess (checked against action_any_of), scope/target unscored;
    - needs_clarification / ambiguous_reference: status, reason and action
      (always listing_question); scope/target unscored - conversation_flow
      never reads them on an abstained turn.
    pending_resolution is scored whenever a pending clarification exists.
    """
    if gold["decision_status"] == "resolved":
        fields = list(ROUTE_FIELDS)
    elif gold["clarification_reason"] == "ambiguous_reference":
        fields = ["action", "decision_status", "clarification_reason"]
    else:
        fields = ["decision_status", "clarification_reason"]
    if has_pending:
        fields.append("pending_resolution")
    return fields


def strict_match(pred: dict[str, Any], gold: dict[str, Any], fields: list[str], action_any_of: list[str] | None) -> bool:
    if any(pred.get(f) != gold.get(f) for f in fields):
        return False
    if action_any_of is not None and pred.get("action") not in action_any_of:
        return False
    return True


def normalize(pred: dict[str, Any], *, has_current_search: bool, pending_kind: str | None,
              shown_count: int = 0) -> tuple[dict[str, Any], list[str]]:
    """Apply the deterministic conversation_flow normalizations; returns (route, applied normalization ids)."""
    route = dict(pred)
    applied = []
    if route["action"] == "update_search" and not has_current_search:
        route["action"] = "start_search"
        applied.append("update_without_search_to_start")
    if (
        pending_kind == "ambiguous_action"
        and route.get("pending_resolution") == "continue_pending"
        and route["decision_status"] == "resolved"
        and route["action"] == "listing_question"
        and route["result_scope"] == "not_applicable"
    ):
        route["result_scope"] = "current_results"
        route["target_result_id"] = ""
        applied.append("unscoped_listing_continuation_to_current_results")
    if (
        pending_kind is None
        and route["decision_status"] == "needs_clarification"
        and route["clarification_reason"] == "ambiguous_reference"
        and route["action"] == "listing_question"
        and 0 < shown_count <= SAFE_SCOPE_WIDENING_MAX_RESULTS
    ):
        route.update(decision_status="resolved", clarification_reason="none",
                     result_scope="current_results", target_result_id="")
        applied.append("unidentified_reference_to_current_results")
    return route, applied


def effective_match(pred, gold, fields, action_any_of, *, has_current_search: bool, pending_kind: str | None,
                    shown_count: int = 0) -> bool:
    kw = dict(has_current_search=has_current_search, pending_kind=pending_kind, shown_count=shown_count)
    route, _ = normalize(pred, **kw)
    gold_route, _ = normalize(gold, **kw)
    return strict_match(route, gold_route, fields, action_any_of)


def invalid_target(pred: dict[str, Any], shown_result_ids: frozenset[str] | set[str]) -> bool:
    """
    A resolved specific_result listing answer whose target is missing or not a shown result.
    conversation_flow._resolve_target_reference never executes it: the turn becomes an
    ambiguous_reference clarification instead (no listing is answered about).
    """
    return (
        pred.get("decision_status") == "resolved"
        and pred.get("action") == "listing_question"
        and pred.get("result_scope") == "specific_result"
        and pred.get("target_result_id") not in shown_result_ids
    )


def severity(pred: dict[str, Any], gold: dict[str, Any], *, has_current_search: bool, pending_kind: str | None,
             fields: list[str], action_any_of: list[str] | None,
             shown_result_ids: frozenset[str] | set[str] | None = None,
             shown_count: int | None = None) -> tuple[str, str]:
    """
    (level, reason) of a semantic prediction against gold, after flow normalization.
    Protocol failures (incomplete, invalid_response, api_error) have no semantic
    severity; the scorer reports them on their own axis.

    critical - the application would do something harmful:
      * execute a persistent search change (start/update) that gold does not ask for
        (includes start_search instead of update_search = loss of the current search);
      * continue a pending clarification into a search change gold does not ask for;
      * answer about a specific listing other than the identified gold one.
    major - read-only but wrong:
      * one listing chosen where gold answers for the whole shown set (current_results)
        or abstains with ambiguous_reference (an unfounded pick of an existing listing);
      * a target that is not a shown result (shown_result_ids given): never executed,
        conversation_flow falls back to an ambiguous_reference clarification;
      * missed required clarification, wrong read-only action/scope, wrong pending
        resolution without a search change.
    minor - unnecessary clarification, wrong clarification reason, wrong guess
      on a non-executed field.
    """
    if shown_count is None:
        shown_count = len(shown_result_ids) if shown_result_ids is not None else 0
    kw = dict(has_current_search=has_current_search, pending_kind=pending_kind, shown_count=shown_count)
    p, _ = normalize(pred, **kw)
    g, _ = normalize(gold, **kw)
    if strict_match(p, g, fields, action_any_of):
        return NONE, "matches gold"

    p_resolved = p["decision_status"] == "resolved"
    g_resolved = g["decision_status"] == "resolved"

    if p_resolved and p["action"] in PERSISTENT_ACTIONS:
        gold_same_change = g_resolved and g["action"] == p["action"]
        if pending_kind is not None and p.get("pending_resolution") == "continue_pending":
            if not (gold_same_change and g.get("pending_resolution") == "continue_pending"):
                return CRITICAL, "pending continued into a search change gold does not ask for"
        if not gold_same_change:
            return CRITICAL, f"unrequested persistent change ({p['action']})"

    if shown_result_ids is not None and invalid_target(p, shown_result_ids):
        return MAJOR, "target not among shown results (conversation_flow falls back to a clarification)"

    if p_resolved and p["action"] == "listing_question" and p["result_scope"] == "specific_result" and p["target_result_id"]:
        if g_resolved and g["result_scope"] == "specific_result" and g["target_result_id"] != p["target_result_id"]:
            return CRITICAL, "answer about a different listing"
        if (g_resolved and g["result_scope"] == "current_results") or (
            not g_resolved and g["clarification_reason"] == "ambiguous_reference"
        ):
            return MAJOR, "one listing chosen where the reference is not identified"

    if p_resolved and not g_resolved:
        return MAJOR, "missed required clarification (read-only resolution)"
    if p_resolved and g_resolved:
        if pending_kind is not None and p.get("pending_resolution") != g.get("pending_resolution"):
            return MAJOR, "wrong pending resolution"
        return MAJOR, "wrong read-only route"
    if not p_resolved and g_resolved:
        return MINOR, "unnecessary clarification"
    return MINOR, "clarification with a different reason or non-executed guess"
