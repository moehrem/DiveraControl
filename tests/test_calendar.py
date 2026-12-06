"""Tests for DiveraControl calendar entities."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from homeassistant.core import HomeAssistant

from custom_components.diveracontrol.const import (
    D_CALENDAR_FILTER,
    D_EVENTS,
    D_RELATIONS_KEY,
)
from custom_components.diveracontrol.calendar_entity import DiveraCalendar


def _create_coordinator(hass: HomeAssistant, data: dict | None = None) -> MagicMock:
    """Create a coordinator mock for entity tests."""
    coordinator = MagicMock()
    coordinator.hass = hass
    coordinator.data = data or {}
    coordinator.ucr_id = "123456"
    coordinator.cluster_name = "Test Cluster"
    coordinator.cluster_id = "test_cluster_id"
    coordinator.user_name = "Test User"
    coordinator.last_update_success = True
    coordinator.async_add_listener = MagicMock(return_value=lambda: None)
    return coordinator


class TestDiveraCalendar:
    """Test DiveraCalendar entity."""

    def test_init(self, hass: HomeAssistant) -> None:
        """Test calendar entity initialization."""
        coordinator = _create_coordinator(hass)
        entity = DiveraCalendar(coordinator)

        assert entity.ucr_id == "123456"
        assert entity.unique_id == "123456_calendar"
        assert entity.entity_id == "calendar.123456_calendar"
        assert entity._event_list == []

    def test_event_property_no_events(self, hass: HomeAssistant) -> None:
        """Test event property when no events exist."""
        coordinator = _create_coordinator(hass)
        entity = DiveraCalendar(coordinator)
        assert entity.event is None

    def test_update_events_valid_data(self, hass: HomeAssistant) -> None:
        """Test update_events with valid data."""
        coordinator = _create_coordinator(hass)
        entity = DiveraCalendar(coordinator)

        event_items = {
            "event1": {
                "start": 1700000000,
                "end": 1700003600,
                "title": "Test Event",
                "text": "Description",
                "address": "Location",
                "fullday": False,
            }
        }

        entity.update_events(event_items)
        assert len(entity._event_list) == 1
        assert entity._event_list[0]["summary"] == "Test Event"

    def test_update_events_invalid_timestamps(self, hass: HomeAssistant) -> None:
        """Test update_events with invalid timestamps."""
        coordinator = _create_coordinator(hass)
        entity = DiveraCalendar(coordinator)

        event_items = {
            "event1": {
                "start": 0,
                "end": 0,
                "title": "Invalid Event",
                "text": "",
                "address": "",
                "fullday": False,
            }
        }

        entity.update_events(event_items)
        assert len(entity._event_list) == 0

    def test_update_events_missing_fields(self, hass: HomeAssistant) -> None:
        """Test update_events with missing required fields."""
        coordinator = _create_coordinator(hass)
        entity = DiveraCalendar(coordinator)

        event_items = {
            "event1": {
                "title": "Incomplete Event",
            }
        }

        entity.update_events(event_items)
        assert len(entity._event_list) == 0

    def test_update_events_empty_data(self, hass: HomeAssistant) -> None:
        """Test update_events with empty data."""
        coordinator = _create_coordinator(hass)
        entity = DiveraCalendar(coordinator)

        entity.update_events({})
        assert len(entity._event_list) == 0



@pytest.mark.asyncio
async def test_calendar_filters_apply_to_initial_data_and_updates(
    hass: HomeAssistant,
) -> None:
    """Filter initial data, upcoming event and range results consistently."""
    now = datetime.now(timezone.utc)
    start = now + timedelta(hours=1)
    end = start + timedelta(hours=1)
    base = {"start": int(start.timestamp()), "end": int(end.timestamp())}
    items = {
        "pending": {
            **base,
            "title": "Pending",
            "ucr_self_addressed": True,
            "answerable": True,
            "participation": 0,
        },
        "accepted": {
            **base,
            "title": "Accepted",
            "ucr_self_addressed": True,
            "answerable": True,
            "participation": 1,
        },
        "declined": {
            **base,
            "title": "Declined",
            "ucr_self_addressed": True,
            "answerable": True,
            "participation": 3,
        },
        "other": {
            **base,
            "title": "Other",
            "ucr_self_addressed": False,
            "answerable": False,
            "participation": 0,
        },
        "unknown": {**base, "title": "Unknown"},
    }
    coordinator = _create_coordinator(hass, {D_EVENTS: {"items": items}})
    selected = {
        "addressed": "true",
        "participation_enabled": True,
        "participation": [0, 1],
        "include_not_answerable": False,
    }
    relations = {
        coordinator.ucr_id: {D_CALENDAR_FILTER: selected},
        "other_user": {D_CALENDAR_FILTER: {"addressed": "false"}},
    }
    coordinator.config_entry = SimpleNamespace(data={D_RELATIONS_KEY: relations})
    entity = DiveraCalendar(coordinator)

    assert entity.event is not None
    assert entity.event.summary == "Pending"
    result = await entity.async_get_events(hass, now, end)
    assert [event.summary for event in result] == ["Pending", "Accepted"]
    # A range beginning exactly at the event's end must not include it.
    assert await entity.async_get_events(hass, end, end + timedelta(hours=1)) == []

    # Change the API data, e.g. after the user declines a previously open event.
    items["pending"]["participation"] = 3
    with patch.object(entity, "async_write_ha_state") as write:
        entity._handle_coordinator_update()
        write.assert_called_once()
    assert entity.event is not None
    assert entity.event.summary == "Accepted"
    result = await entity.async_get_events(hass, now, end)
    assert [event.summary for event in result] == ["Accepted"]

    # Reload uses the newly persisted settings without changing entity identity.
    relations[coordinator.ucr_id][D_CALENDAR_FILTER] = {"addressed": "false"}
    reloaded = DiveraCalendar(coordinator)
    assert reloaded.unique_id == entity.unique_id
    assert reloaded.event is not None
    assert reloaded.event.summary == "Other"
    result = await reloaded.async_get_events(hass, now, end)
    assert [event.summary for event in result] == ["Other"]


@pytest.mark.asyncio
async def test_calendar_without_filter_preserves_events(hass: HomeAssistant) -> None:
    """Old API records lacking filter metadata remain visible by default."""
    now = datetime.now(timezone.utc)
    start = now + timedelta(hours=1)
    end = start + timedelta(hours=1)
    items = {
        "legacy": {
            "start": int(start.timestamp()),
            "end": int(end.timestamp()),
            "title": "Legacy event",
            "text": "Synthetic description",
            "address": "Synthetic location",
        }
    }
    coordinator = _create_coordinator(hass, {D_EVENTS: {"items": items}})
    coordinator.config_entry = SimpleNamespace(data={D_RELATIONS_KEY: {}})
    entity = DiveraCalendar(coordinator)
    result = await entity.async_get_events(hass, now, end)
    assert len(result) == 1
    assert result[0].summary == "Legacy event"
    assert result[0].description == "Synthetic description"
    assert result[0].location == "Synthetic location"
