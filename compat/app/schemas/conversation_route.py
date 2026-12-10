"""Compatibility module for offline reproduction (NEW code, not a historical source file).

The historical, unmodified `historical/evaluation/tasks/router_gold/predictions.py` imports
five enums from `app.schemas.conversation_route`. The original module of that name is part
of the private Booking AI application and is not published. This module provides only those
five enums, with the same class names, member names, member values and base classes
(`str, Enum`), so that the historical import works unchanged.

Equivalence with the original (SHA-256 bc59bbe3d09be9900d243006413c1416b3de846e7710787d5eae78bd51fbac47)
was verified before publication; tests/test_compat_enums.py pins every member and value.
Nothing else from the original module is reproduced here.
"""
from __future__ import annotations

from enum import Enum


class ConversationAction(str, Enum):
    START_SEARCH = "start_search"
    UPDATE_SEARCH = "update_search"
    LISTING_QUESTION = "listing_question"
    GENERAL_CHAT = "general_chat"


class ResultScope(str, Enum):
    NOT_APPLICABLE = "not_applicable"
    CURRENT_RESULTS = "current_results"
    SPECIFIC_RESULT = "specific_result"


class ConversationDecisionStatus(str, Enum):
    RESOLVED = "resolved"
    NEEDS_CLARIFICATION = "needs_clarification"


class ClarificationReason(str, Enum):
    NONE = "none"
    AMBIGUOUS_ACTION = "ambiguous_action"
    AMBIGUOUS_REFERENCE = "ambiguous_reference"


class PendingResolution(str, Enum):
    CONTINUE_PENDING = "continue_pending"
    CANCEL_PENDING = "cancel_pending"
    UNRESOLVED = "unresolved"
    NEW_REQUEST = "new_request"
