"""Unit tests for optional calendar filter settings and matching."""

import pytest

from custom_components.diveracontrol.calendar_filters import (
    normalize_calendar_filter,
    should_include_event,
)


def test_defaults_are_independent() -> None:
    """Missing settings disable filtering and mutable defaults are not shared."""
    first = normalize_calendar_filter()
    assert first == {
        "addressed": "all",
        "participation_enabled": False,
        "participation": [0, 1, 2, 3],
        "include_not_answerable": True,
    }
    first["participation"].clear()
    assert normalize_calendar_filter()["participation"] == [0, 1, 2, 3]
    assert should_include_event({}, normalize_calendar_filter())


@pytest.mark.parametrize("settings", [None, [], "invalid", 1])
def test_invalid_settings_use_defaults(settings: object) -> None:
    """Malformed filter settings must not change the default calendar."""
    assert normalize_calendar_filter(settings) == normalize_calendar_filter()


def test_normalization() -> None:
    """Normalize UI values, remove duplicates, and preserve explicit choices."""
    settings = {
        "addressed": "false",
        "participation_enabled": True,
        "participation": ["3", 1, "1"],
        "include_not_answerable": False,
    }
    normalized = normalize_calendar_filter(settings)
    assert normalized == {
        "addressed": "false",
        "participation_enabled": True,
        "participation": [1, 3],
        "include_not_answerable": False,
    }
    assert normalize_calendar_filter(normalized) == normalized
    assert settings["participation"] == ["3", 1, "1"]


@pytest.mark.parametrize("statuses", [[True], [4], ["unknown"], [1.0], None, "1"])
def test_invalid_status_selection_uses_defaults(statuses: object) -> None:
    """Reject malformed or unsupported status selections."""
    assert normalize_calendar_filter({"participation": statuses})["participation"] == [
        0,
        1,
        2,
        3,
    ]


def test_invalid_modes_and_flags() -> None:
    """Invalid settings are replaced independently by safe defaults."""
    assert (
        normalize_calendar_filter(
            {
                "addressed": "unknown",
                "participation_enabled": "true",
                "include_not_answerable": 0,
            }
        )
        == normalize_calendar_filter()
    )


@pytest.mark.parametrize(
    ("addressed", "actual", "expected"),
    [
        ("all", True, True),
        ("all", False, True),
        ("all", None, True),
        ("true", True, True),
        ("true", False, False),
        ("true", None, False),
        ("true", 1, False),
        ("false", False, True),
        ("false", True, False),
        ("false", None, False),
        ("false", 0, False),
    ],
)
def test_addressed_modes(addressed: str, actual: object, expected: bool) -> None:
    """Filter only explicit boolean addressing values when requested."""
    filters = normalize_calendar_filter({"addressed": addressed})
    assert should_include_event({"ucr_self_addressed": actual}, filters) is expected


@pytest.mark.parametrize("status", [0, 1, 2, 3])
def test_individual_participation_status(status: int) -> None:
    """Each known numeric status can be selected independently."""
    filters = normalize_calendar_filter(
        {"participation_enabled": True, "participation": [status]}
    )
    for actual in range(4):
        assert should_include_event(
            {"answerable": True, "participation": actual}, filters
        ) is (actual == status)


@pytest.mark.parametrize(
    ("addressed", "answerable", "status", "expected"),
    [
        (True, True, 0, True),
        (True, True, 1, True),
        (True, True, 3, False),
        (False, False, 0, False),
        (False, True, 1, False),
        (True, True, 2, False),
        (True, False, 0, False),
    ],
)
def test_combined_filters(
    addressed: bool, answerable: bool, status: int, expected: bool
) -> None:
    """Match the four anonymized reference cases and additional combinations."""
    filters = normalize_calendar_filter(
        {
            "addressed": "true",
            "participation_enabled": True,
            "participation": [0, 1],
            "include_not_answerable": False,
        }
    )
    assert (
        should_include_event(
            {
                "ucr_self_addressed": addressed,
                "answerable": answerable,
                "participation": status,
            },
            filters,
        )
        is expected
    )


@pytest.mark.parametrize("include", [True, False])
def test_not_answerable_is_independent(include: bool) -> None:
    """An event without an answer option is not a pending response."""
    filters = normalize_calendar_filter(
        {
            "participation_enabled": True,
            "participation": [],
            "include_not_answerable": include,
        }
    )
    assert filters["participation"] == []
    assert (
        should_include_event({"answerable": False, "participation": 0}, filters)
        is include
    )
    assert not should_include_event({"answerable": True, "participation": 0}, filters)


@pytest.mark.parametrize(
    "event",
    [
        {},
        {"answerable": True},
        {"answerable": True, "participation": 99},
        {"answerable": True, "participation": True},
        {"answerable": True, "participation": "1"},
        {"answerable": True, "participation": 1.0},
        {"answerable": "true", "participation": 1},
    ],
)
def test_unknown_event_values(event: dict) -> None:
    """Unknown API values only exclude events when the relevant filter is active."""
    assert should_include_event(event, normalize_calendar_filter())
    assert not should_include_event(
        event, normalize_calendar_filter({"participation_enabled": True})
    )


def test_disabled_participation_ignores_saved_selection() -> None:
    """A disabled participation filter leaves all response cases visible."""
    filters = normalize_calendar_filter(
        {"participation": [], "include_not_answerable": False}
    )
    assert should_include_event({"answerable": False}, filters)
    assert should_include_event({"answerable": True, "participation": 3}, filters)
