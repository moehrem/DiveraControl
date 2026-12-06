"""Configuration and matching helpers for optional per-user calendar filters."""

import logging
from collections.abc import Mapping
from typing import Any, TypedDict

from .const import D_CALENDAR_FILTER

_LOGGER = logging.getLogger(__name__)

ADDRESSED_MODES = ("all", "true", "false")
PARTICIPATION_VALUES = (0, 1, 2, 3)


class CalendarFilter(TypedDict):
    """JSON-compatible settings for one user cluster relation."""

    addressed: str
    participation_enabled: bool
    participation: list[int]
    include_not_answerable: bool


def normalize_calendar_filter(settings: object = None) -> CalendarFilter:
    """Return fresh, validated settings with backward-compatible defaults.

    Selectors may supply status codes as strings; persist canonical integers.
    An explicitly empty selection stays empty. Invalid values use the defaults.
    """
    values = settings if isinstance(settings, Mapping) else {}
    addressed = values.get("addressed")
    enabled = values.get("participation_enabled")
    include_not_answerable = values.get("include_not_answerable")
    participation = values.get("participation")

    valid_status_strings = tuple(str(code) for code in PARTICIPATION_VALUES)
    if isinstance(participation, list) and all(
        isinstance(code, (int, str)) and str(code) in valid_status_strings
        for code in participation
    ):
        statuses = sorted({int(code) for code in participation})
    else:
        statuses = list(PARTICIPATION_VALUES)

    return {
        "addressed": addressed if addressed in ADDRESSED_MODES else "all",
        "participation_enabled": enabled if isinstance(enabled, bool) else False,
        "participation": statuses,
        "include_not_answerable": (
            include_not_answerable
            if isinstance(include_not_answerable, bool)
            else True
        ),
    }


def with_calendar_filter_defaults(relation: dict[str, Any]) -> dict[str, Any]:
    """Fill missing filter settings without overwriting existing relation data."""
    existing = relation.get(D_CALENDAR_FILTER)
    defaults = normalize_calendar_filter()
    return {
        **relation,
        D_CALENDAR_FILTER: {
            **defaults,
            **(existing if isinstance(existing, Mapping) else {}),
        },
    }


def _matches_addressing(event: Mapping[str, Any], addressed: str) -> bool:
    """Match the optional addressing filter without guessing missing values."""
    if addressed == "all":
        return True

    actual = event.get("ucr_self_addressed")
    if not isinstance(actual, bool):
        _LOGGER.debug("Calendar event excluded: unknown personal addressing")
        return False

    return actual is (addressed == "true")


def _matches_participation(
    event: Mapping[str, Any], filters: CalendarFilter
) -> bool:
    """Match answerability and status as separate cases."""
    if not filters["participation_enabled"]:
        return True

    answerable = event.get("answerable")
    if answerable is False:
        return filters["include_not_answerable"]
    if answerable is not True:
        _LOGGER.debug("Calendar event excluded: unknown answerability")
        return False

    status = event.get("participation")
    if (
        not isinstance(status, int)
        or isinstance(status, bool)
        or status not in PARTICIPATION_VALUES
    ):
        _LOGGER.debug("Calendar event excluded: unknown participation status")
        return False

    return status in filters["participation"]


def should_include_event(event: Mapping[str, Any], filters: CalendarFilter) -> bool:
    """Return whether an event matches both normalized filter dimensions."""
    return _matches_addressing(event, filters["addressed"]) and (
        _matches_participation(event, filters)
    )
