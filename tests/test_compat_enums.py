"""The compatibility module must reproduce the five historical enums exactly.

The expected members below were taken from the original Booking AI module
(app/schemas/conversation_route.py, SHA-256 bc59bbe3d09be9900d243006413c1416b3de846e7710787d5eae78bd51fbac47)
and checked against it before publication.
"""
from enum import Enum

from offline_repro import core

compat = core.load_historical().enums  # app.schemas.conversation_route from compat/

EXPECTED = {
    "ConversationAction": [("START_SEARCH", "start_search"), ("UPDATE_SEARCH", "update_search"),
                           ("LISTING_QUESTION", "listing_question"), ("GENERAL_CHAT", "general_chat")],
    "ResultScope": [("NOT_APPLICABLE", "not_applicable"), ("CURRENT_RESULTS", "current_results"),
                    ("SPECIFIC_RESULT", "specific_result")],
    "ConversationDecisionStatus": [("RESOLVED", "resolved"), ("NEEDS_CLARIFICATION", "needs_clarification")],
    "ClarificationReason": [("NONE", "none"), ("AMBIGUOUS_ACTION", "ambiguous_action"),
                            ("AMBIGUOUS_REFERENCE", "ambiguous_reference")],
    "PendingResolution": [("CONTINUE_PENDING", "continue_pending"), ("CANCEL_PENDING", "cancel_pending"),
                          ("UNRESOLVED", "unresolved"), ("NEW_REQUEST", "new_request")],
}


def test_exactly_five_enums_and_nothing_else():
    public = {n for n in dir(compat) if not n.startswith("_") and isinstance(getattr(compat, n), type)
              and issubclass(getattr(compat, n), Enum) and getattr(compat, n) is not Enum}
    assert public == set(EXPECTED)


def test_members_values_order_and_base():
    for name, members in EXPECTED.items():
        cls = getattr(compat, name)
        assert issubclass(cls, str) and issubclass(cls, Enum)
        assert [(m.name, m.value) for m in cls] == members


def test_predictions_value_sets_unchanged():
    p = core.hist_predictions
    assert p._ENUMS["action"] == {v for _, v in EXPECTED["ConversationAction"]}
    assert p._ENUMS["decision_status"] == {v for _, v in EXPECTED["ConversationDecisionStatus"]}
    assert p._ENUMS["clarification_reason"] == {v for _, v in EXPECTED["ClarificationReason"]}
    assert p._ENUMS["result_scope"] == {v for _, v in EXPECTED["ResultScope"]}
    assert p._ENUMS["pending_resolution"] == {v for _, v in EXPECTED["PendingResolution"]}
