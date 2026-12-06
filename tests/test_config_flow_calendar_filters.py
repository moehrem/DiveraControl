"""Tests for initializing calendar filters in the config flow."""

from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.diveracontrol.calendar_filters import normalize_calendar_filter
from custom_components.diveracontrol.config_flow import (
    ABORT_REASON_ALREADY_CONFIGURED,
    ABORT_REASON_MERGE_SUCCESS,
    ABORT_REASON_NO_HUBS,
    ABORT_REASON_UNKNOWN_STEP,
    DiveraControlConfigFlow,
)
from custom_components.diveracontrol.const import (
    D_ACCESSKEY,
    D_CALENDAR_FILTER,
    D_CLUSTER_ID,
    D_CLUSTER_NAME,
    D_RELATIONS_KEY,
    D_USERNAME,
    DOMAIN,
    MINOR_VERSION,
    VERSION,
)


def _cluster(relations: dict) -> dict:
    """Return a synthetic cluster with the supplied user relations."""
    return {
        D_CLUSTER_ID: "cluster1",
        D_CLUSTER_NAME: "Test Cluster",
        D_RELATIONS_KEY: relations,
        "extra": "keep",
    }


def _flow(hass: HomeAssistant, relations: dict) -> DiveraControlConfigFlow:
    """Create a config flow with already validated API data."""
    flow = DiveraControlConfigFlow()
    flow.hass = hass
    flow.final_entry = _cluster(relations)
    return flow


@pytest.mark.asyncio
async def test_new_cluster_initializes_all_users(hass: HomeAssistant) -> None:
    """Persist independent, disabled filter defaults for every new user."""
    incoming = {
        101: {D_ACCESSKEY: "key1", D_USERNAME: "user1", "extra": "keep"},
        "102": {D_ACCESSKEY: "key2", D_USERNAME: "user2"},
    }
    flow = _flow(hass, incoming)

    with (
        patch.object(flow, "_find_existing_cluster_entry", return_value=None),
        patch.object(flow, "async_set_unique_id", new_callable=AsyncMock) as unique,
        patch.object(flow, "async_create_entry") as create,
        patch("custom_components.diveracontrol.config_flow.DiveraAPIClient") as api,
    ):
        await flow._upsert_cluster()
        api.assert_not_called()

    unique.assert_awaited_once_with("cluster1")
    create.assert_called_once()
    data = create.call_args.kwargs["data"]
    assert create.call_args.kwargs["title"] == "Test Cluster"
    assert data["extra"] == "keep"
    assert data[D_RELATIONS_KEY] == {
        "101": {**incoming[101], D_CALENDAR_FILTER: normalize_calendar_filter()},
        "102": {**incoming["102"], D_CALENDAR_FILTER: normalize_calendar_filter()},
    }
    filters = data[D_RELATIONS_KEY]["101"][D_CALENDAR_FILTER]
    other = data[D_RELATIONS_KEY]["102"][D_CALENDAR_FILTER]
    assert filters["participation"] is not other["participation"]
    assert D_CALENDAR_FILTER not in incoming[101]
    assert D_CALENDAR_FILTER not in incoming["102"]


@pytest.mark.asyncio
@pytest.mark.parametrize("existing_key", ["101", 101])
async def test_merge_preserves_existing_user(
    hass: HomeAssistant, existing_key: str | int
) -> None:
    """Add a new UCR without changing the existing user or its credentials."""
    saved = {
        D_ACCESSKEY: "old_key",
        D_USERNAME: "old_user",
        D_CALENDAR_FILTER: {
            **normalize_calendar_filter(),
            "addressed": "true",
            "participation_enabled": True,
            "participation": [0, 1],
            "include_not_answerable": False,
        },
        "extra": "keep",
    }
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=_cluster({existing_key: saved}),
        unique_id="cluster1",
        version=VERSION,
        minor_version=MINOR_VERSION,
    )
    entry.add_to_hass(hass)
    flow = _flow(
        hass,
        {
            "101": {D_ACCESSKEY: "different_key"},
            102: {D_ACCESSKEY: "new_key", D_USERNAME: "new_user"},
        },
    )

    with (
        patch.object(flow, "_find_existing_cluster_entry", return_value=entry),
        patch.object(flow, "async_abort") as abort,
        patch.object(hass.config_entries, "async_schedule_reload") as reload,
        patch("custom_components.diveracontrol.config_flow.DiveraAPIClient") as api,
    ):
        await flow._upsert_cluster()
        api.assert_not_called()

    abort.assert_called_once_with(reason=ABORT_REASON_MERGE_SUCCESS)
    reload.assert_called_once_with(entry.entry_id)
    assert entry.data[D_RELATIONS_KEY] == {
        existing_key: saved,
        "102": {
            D_ACCESSKEY: "new_key",
            D_USERNAME: "new_user",
            D_CALENDAR_FILTER: normalize_calendar_filter(),
        },
    }
    assert entry.data["extra"] == "keep"
    assert entry.unique_id == "cluster1"


@pytest.mark.asyncio
async def test_duplicate_only_does_not_update_entry(hass: HomeAssistant) -> None:
    """A numeric duplicate must not cause another relation or a reload."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=_cluster({"101": {D_ACCESSKEY: "old_key"}}),
        unique_id="cluster1",
    )
    entry.add_to_hass(hass)
    flow = _flow(hass, {101: {D_ACCESSKEY: "new_key"}})

    with (
        patch.object(flow, "_find_existing_cluster_entry", return_value=entry),
        patch.object(flow, "async_abort") as abort,
        patch.object(hass.config_entries, "async_update_entry") as update,
        patch.object(hass.config_entries, "async_schedule_reload") as reload,
    ):
        await flow._upsert_cluster()

    abort.assert_called_once_with(reason=ABORT_REASON_ALREADY_CONFIGURED)
    update.assert_not_called()
    reload.assert_not_called()


def test_duplicate_candidates_removed_by_normalized_id(
    hass: HomeAssistant,
) -> None:
    """Deduplicate before showing the cluster picker, including numeric IDs."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=_cluster({"101": {D_ACCESSKEY: "old_key"}}),
        unique_id="cluster1",
    )
    flow = _flow(hass, {})
    flow.possible_entries = {
        "cluster1": _cluster(
            {101: {D_ACCESSKEY: "duplicate"}, 102: {D_ACCESSKEY: "new_key"}}
        )
    }
    with patch.object(flow, "_find_existing_cluster_entry", return_value=entry):
        flow._handle_duplicates()

    assert flow.possible_entries["cluster1"][D_RELATIONS_KEY] == {
        102: {D_ACCESSKEY: "new_key"}
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("relations", [{}, {"101": None}])
async def test_no_valid_new_users_does_not_create_cluster(
    hass: HomeAssistant, relations: dict
) -> None:
    """Do not persist a newly configured cluster without valid relations."""
    flow = _flow(hass, relations)
    with (
        patch.object(flow, "_find_existing_cluster_entry", return_value=None),
        patch.object(flow, "async_abort") as abort,
        patch.object(flow, "async_create_entry") as create,
    ):
        await flow._upsert_cluster()

    abort.assert_called_once_with(reason=ABORT_REASON_NO_HUBS)
    create.assert_not_called()


@pytest.mark.asyncio
async def test_invalid_existing_relations_are_not_replaced(
    hass: HomeAssistant,
) -> None:
    """Avoid discarding malformed existing relation data during a merge."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={**_cluster({}), D_RELATIONS_KEY: "invalid"},
        unique_id="cluster1",
    )
    entry.add_to_hass(hass)
    flow = _flow(hass, {"102": {D_ACCESSKEY: "new_key"}})
    with (
        patch.object(flow, "_find_existing_cluster_entry", return_value=entry),
        patch.object(flow, "async_abort") as abort,
        patch.object(hass.config_entries, "async_update_entry") as update,
        patch.object(hass.config_entries, "async_schedule_reload") as reload,
    ):
        await flow._upsert_cluster()

    abort.assert_called_once_with(reason=ABORT_REASON_UNKNOWN_STEP)
    update.assert_not_called()
    reload.assert_not_called()
    assert entry.data[D_RELATIONS_KEY] == "invalid"


@pytest.mark.asyncio
async def test_invalid_incoming_relations_do_not_create_cluster(
    hass: HomeAssistant,
) -> None:
    """Reject malformed incoming relation structures before persistence."""
    flow = _flow(hass, {})
    assert flow.final_entry is not None
    flow.final_entry[D_RELATIONS_KEY] = "invalid"
    with (
        patch.object(flow, "_find_existing_cluster_entry", return_value=None),
        patch.object(flow, "async_abort") as abort,
        patch.object(flow, "async_create_entry") as create,
    ):
        await flow._upsert_cluster()

    abort.assert_called_once_with(reason=ABORT_REASON_UNKNOWN_STEP)
    create.assert_not_called()


def test_duplicate_only_cluster_removed_from_candidates(
    hass: HomeAssistant,
) -> None:
    """Remove candidate clusters containing only already configured UCRs."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=_cluster({"101": {D_ACCESSKEY: "old_key"}}),
        unique_id="cluster1",
    )
    flow = _flow(hass, {})
    flow.possible_entries = {
        "cluster1": _cluster({101: {D_ACCESSKEY: "duplicate"}})
    }
    with patch.object(flow, "_find_existing_cluster_entry", return_value=entry):
        flow._handle_duplicates()

    assert flow.possible_entries == {}
