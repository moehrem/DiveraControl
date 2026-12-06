"""Tests for the per-user calendar filter options flow."""

from unittest.mock import AsyncMock, patch

import pytest
import voluptuous as vol
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.diveracontrol.calendar_filters import normalize_calendar_filter
from custom_components.diveracontrol.const import (
    D_ACCESSKEY,
    D_CALENDAR_FILTER,
    D_CLUSTER_NAME,
    D_RELATIONS_KEY,
    D_USERNAME,
    DOMAIN,
)
from custom_components.diveracontrol.options_flow import DiveraControlOptionsFlow
from custom_components.diveracontrol.schemas import get_calendar_filter_form_schema


def _entry(hass: HomeAssistant) -> MockConfigEntry:
    """Create an entry with two users and distinct synthetic credentials."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            D_CLUSTER_NAME: "Test unit",
            D_RELATIONS_KEY: {
                "101": {
                    D_USERNAME: "User A",
                    D_ACCESSKEY: "key_a",
                    D_CALENDAR_FILTER: normalize_calendar_filter(),
                },
                "102": {
                    D_USERNAME: "User B",
                    D_ACCESSKEY: "key_b",
                    D_CALENDAR_FILTER: {
                        **normalize_calendar_filter(),
                        "addressed": "false",
                    },
                },
                "invalid": None,
            },
            "extra": "keep",
        },
        options={"existing": "keep"},
    )
    entry.add_to_hass(hass)
    return entry


def _flow(hass: HomeAssistant, entry: MockConfigEntry) -> DiveraControlOptionsFlow:
    """Create the options flow for an existing entry."""
    flow = DiveraControlOptionsFlow(entry)
    flow.hass = hass
    return flow


def _selection() -> dict:
    """Return a typical selection as submitted by the HA selectors."""
    return {
        "addressed": "true",
        "participation_enabled": True,
        "participation": ["0", "1"],
        "include_not_answerable": False,
    }


@pytest.mark.asyncio
async def test_calendar_filter_menu(hass: HomeAssistant) -> None:
    """Expose the new menu item without changing existing items."""
    flow = _flow(hass, _entry(hass))
    with patch.object(flow, "async_show_menu") as menu:
        await flow.async_step_init()
    assert menu.call_args.kwargs["menu_options"] == [
        "cluster_settings",
        "user_select",
        "calendar_filter_select",
    ]


@pytest.mark.asyncio
async def test_selection_and_save_preserve_other_user(hass: HomeAssistant) -> None:
    """Persist only the chosen UCR and reload the integration once."""
    entry = _entry(hass)
    old_user = dict(entry.data[D_RELATIONS_KEY]["102"])
    flow = _flow(hass, entry)
    with patch.object(flow, "async_show_form") as form:
        await flow.async_step_calendar_filter_select()
        assert form.call_args.kwargs["step_id"] == "calendar_filter_select"
        await flow.async_step_calendar_filter_select({"ucr_id": "101"})
        assert form.call_args.kwargs["step_id"] == "calendar_filter"
        assert form.call_args.kwargs["description_placeholders"]["username"] == "User A"

    with (
        patch.object(flow, "async_create_entry") as finish,
        patch.object(
            hass.config_entries, "async_reload", new_callable=AsyncMock
        ) as reload,
    ):
        await flow.async_step_calendar_filter(_selection())

    finish.assert_called_once_with(title="", data={"existing": "keep"})
    reload.assert_awaited_once_with(entry.entry_id)
    relations = entry.data[D_RELATIONS_KEY]
    assert relations["101"][D_ACCESSKEY] == "key_a"
    assert relations["101"][D_CALENDAR_FILTER] == {
        "addressed": "true",
        "participation_enabled": True,
        "participation": [0, 1],
        "include_not_answerable": False,
    }
    assert relations["102"] == old_user
    assert relations["invalid"] is None
    assert entry.data["extra"] == "keep"
    assert entry.options == {"existing": "keep"}

    # A new flow shows exactly the persisted selection.
    reopened = _flow(hass, entry)
    with patch.object(reopened, "async_show_form") as form:
        await reopened.async_step_calendar_filter_select({"ucr_id": "101"})
    assert form.call_args.kwargs["data_schema"]({}) == _selection()


@pytest.mark.asyncio
async def test_unchanged_filters_do_not_reload(hass: HomeAssistant) -> None:
    """Do not restart the integration when the user saves identical options."""
    entry = _entry(hass)
    flow = _flow(hass, entry)
    flow._selected_ucr_id = "101"
    with (
        patch.object(flow, "async_create_entry"),
        patch.object(hass.config_entries, "async_update_entry") as update,
        patch.object(
            hass.config_entries, "async_reload", new_callable=AsyncMock
        ) as reload,
    ):
        await flow.async_step_calendar_filter(
            get_calendar_filter_form_schema(normalize_calendar_filter())({})
        )
    update.assert_not_called()
    reload.assert_not_awaited()


@pytest.mark.asyncio
async def test_invalid_selection_does_not_save(hass: HomeAssistant) -> None:
    """Redisplay the filter form instead of persisting an invalid status."""
    entry = _entry(hass)
    flow = _flow(hass, entry)
    flow._selected_ucr_id = "101"
    with (
        patch.object(flow, "async_show_form") as form,
        patch.object(hass.config_entries, "async_update_entry") as update,
        patch.object(
            hass.config_entries, "async_reload", new_callable=AsyncMock
        ) as reload,
    ):
        await flow.async_step_calendar_filter({**_selection(), "participation": ["99"]})
    assert form.call_args.kwargs["errors"] == {"base": "invalid_calendar_filter"}
    update.assert_not_called()
    reload.assert_not_awaited()


@pytest.mark.asyncio
async def test_missing_user_aborts(hass: HomeAssistant) -> None:
    """Reject a user that is no longer present in the entry."""
    flow = _flow(hass, _entry(hass))
    with patch.object(flow, "async_abort") as abort:
        await flow.async_step_calendar_filter_select({"ucr_id": "missing"})
    abort.assert_called_once_with(reason="unknown_step")


@pytest.mark.asyncio
async def test_empty_status_selection_is_persisted(hass: HomeAssistant) -> None:
    """An empty selection must not silently revert to all statuses."""
    entry = _entry(hass)
    flow = _flow(hass, entry)
    flow._selected_ucr_id = "101"
    with (
        patch.object(flow, "async_create_entry"),
        patch.object(hass.config_entries, "async_reload", new_callable=AsyncMock),
    ):
        await flow.async_step_calendar_filter({**_selection(), "participation": []})
    assert (
        entry.data[D_RELATIONS_KEY]["101"][D_CALENDAR_FILTER]["participation"] == []
    )


def test_filter_schema_defaults_and_invalid_addressing() -> None:
    """Validate defaults and reject a non-existent addressing mode."""
    schema = get_calendar_filter_form_schema(None)
    assert schema({}) == {
        "addressed": "all",
        "participation_enabled": False,
        "participation": ["0", "1", "2", "3"],
        "include_not_answerable": True,
    }
    with pytest.raises(vol.Invalid):
        schema({**_selection(), "addressed": "invalid"})
