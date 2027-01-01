"""Tests for DiveraControl coordinator."""

import asyncio
from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import UpdateFailed
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.diveracontrol.const import DOMAIN, MINOR_VERSION, VERSION

from custom_components.diveracontrol.coordinator import DiveraCoordinator


@pytest.fixture
def mock_hass() -> MagicMock:
    """Create a mock HomeAssistant instance."""
    hass = MagicMock(spec=HomeAssistant)
    return hass


@pytest.fixture
def mock_config_entry() -> MagicMock:
    """Create a mock config entry."""
    entry = MagicMock(spec=ConfigEntry)
    entry.data = {
        "cluster_id": "test_cluster",
        "cluster_name": "Test Cluster",
        "base_api_url": "https://api.divera247.com",
        "update_interval_data": 60,
        "update_interval_alarm": 30,
        "user_cluster_relations": {
            "test_ucr_id": {
                "accesskey": "test_accesskey",
                "username": "Test User",
            }
        },
    }
    entry.runtime_data = {}
    return entry


@pytest.fixture
def coordinator(mock_hass, mock_config_entry) -> DiveraCoordinator:
    """Create a DiveraCoordinator instance for testing."""
    return DiveraCoordinator(
        hass=mock_hass,
        config_entry=mock_config_entry,
        ucr_id="test_ucr_id",
    )


class TestCoordinatorInit:
    """Test coordinator initialization."""

    def test_init(self, mock_hass, mock_config_entry) -> None:
        """Test coordinator initialization with all parameters."""
        coord = DiveraCoordinator(
            hass=mock_hass,
            config_entry=mock_config_entry,
            ucr_id="test_ucr_id",  # Use the ucr_id that exists in mock data
        )

        assert coord.ucr_id == "test_ucr_id"
        assert coord.cluster_id == "test_cluster"
        assert coord.cluster_name == "Test Cluster"
        assert coord.user_name == "Test User"

    def test_init_with_missing_data(self, mock_hass) -> None:
        """Test coordinator initialization with missing data."""
        entry = MagicMock(spec=ConfigEntry)
        entry.data = {}
        entry.runtime_data = {}

        coord = DiveraCoordinator(
            hass=mock_hass,
            config_entry=entry,
            ucr_id="test_ucr",
        )

        assert coord.ucr_id == "test_ucr"
        assert coord.cluster_id == ""
        assert coord.cluster_name == ""
        assert coord.user_name == ""


def _payload(items):
    return {"success": True, "data": {"alarm": {"items": items}}}


async def test_poll_interval_and_invalid_data(coordinator, caplog):
    """Only explicit open alarms trigger fast polling. Failures preserve the snapshot."""
    api = coordinator.api = AsyncMock()
    api.get_pull_all.side_effect = [
        _payload({"1": {"closed": True}}),
        _payload({"1": {"closed": False, "title": "private-alarm"}}),
        _payload({"1": {"title": "private-alarm"}}),
        {"success": True, "data": {"alarm": {}}},
        {"success": True, "data": {}},
        {"success": True, "data": {"user": {"id": 1}}},
        {"success": False, "data": {"alarm": {"items": {}}}},
        RuntimeError("private-api-error"),
        _payload([]),
    ]
    await coordinator.async_refresh()
    assert coordinator.update_interval == timedelta(seconds=60)
    await coordinator.async_refresh()
    assert coordinator.update_interval == timedelta(seconds=30)
    snapshot = coordinator.data
    for _ in range(6):
        await coordinator.async_refresh()
        assert isinstance(coordinator.last_exception, UpdateFailed)
        assert not coordinator.last_update_success
        assert coordinator.data is snapshot
        assert snapshot["alarm"]["open_alarms"] == 1
        assert coordinator.update_interval == timedelta(seconds=30)
    await coordinator.async_refresh()
    assert coordinator.last_update_success
    assert coordinator.update_interval == timedelta(seconds=60)
    assert coordinator.data["alarm"]["last_alarm"]["title"] == "private-alarm"
    assert "private-alarm" not in caplog.text
    assert "private-api-error" not in caplog.text


@pytest.mark.parametrize("status", ["401", "403"])
async def test_auth_failure(coordinator, mock_config_entry, status):
    """Reauthenticate only the affected relation and only for expired credentials."""
    coordinator.api = AsyncMock()
    coordinator.api.get_pull_all.side_effect = ConfigEntryAuthFailed(
        translation_domain=DOMAIN,
        translation_key="api_auth_failed",
        translation_placeholders={"status": status},
    )
    if status == "401":
        with pytest.raises(ConfigEntryAuthFailed):
            await coordinator._async_update_data()
        mock_config_entry.async_start_reauth.assert_called_once_with(
            coordinator.hass, data={"ucr_id": "test_ucr_id"}
        )
    else:
        with pytest.raises(UpdateFailed):
            await coordinator._async_update_data()
        mock_config_entry.async_start_reauth.assert_not_called()


async def test_home_mode_first_refresh_and_recovery(hass, mock_config_entry):
    """Run HA's actual entry setup with the slower account first."""
    data = {
        **mock_config_entry.data,
        "home_mode": True,
        "user_cluster_relations": {
            uid: {"accesskey": uid, "username": uid} for uid in ("41", "42")
        },
    }
    entry = MockConfigEntry(
        domain=DOMAIN, data=data, version=VERSION, minor_version=MINOR_VERSION
    )
    entry.add_to_hass(hass)
    cancelled = asyncio.Event()

    async def stalled():
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.set()

    slow, healthy = AsyncMock(), AsyncMock()
    slow.get_pull_all.side_effect = stalled
    payload = _payload({"1": {"closed": False, "title": "private-alarm"}})
    payload["data"]["cluster"] = {"vehicle": {"21": {"name": "private-vehicle"}}}
    healthy.get_pull_all.return_value = payload
    with (
        patch("custom_components.diveracontrol._FIRST_REFRESH_TIMEOUT", 0.1),
        patch("custom_components.diveracontrol.DiveraAlarmEventBusManager") as manager,
        patch(
            "custom_components.diveracontrol.coordinator.DiveraAPI",
            side_effect=[slow, healthy],
        ) as client,
        patch.object(hass.config_entries, "async_forward_entry_setups") as forward,
        patch.object(
            hass.config_entries, "async_unload_platforms", return_value=True
        ) as unload,
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        assert cancelled.is_set()
        assert client.call_count == 2
        assert all(call.kwargs["read_only"] for call in client.call_args_list)
        healthy.get_pull_all.assert_awaited_once()
        slow.get_pull_all.assert_awaited_once()
        healthy.get_vehicle_property.assert_not_called()
        manager.assert_not_called()
        forward.assert_awaited_once_with(entry, ["sensor"])
        coords = hass.data[DOMAIN]["test_cluster"]["coordinator"]
        assert coords["42"].data == {"alarm": {"open_alarms": 1}}
        assert not coords["41"].last_update_success
        assert coords["41"].data == {}
        slow.get_pull_all.side_effect = None
        slow.get_pull_all.return_value = _payload([])
        await coords["41"].async_refresh()
        assert coords["41"].last_update_success
        assert coords["41"].data == {"alarm": {"open_alarms": 0}}
        hass.config_entries.async_update_entry(entry, data={**data, "home_mode": False})
        assert await hass.config_entries.async_unload(entry.entry_id)
        unload.assert_awaited_once_with(entry, ["sensor"])


async def test_partial_auth_failure_leaves_other_account_running(
    hass, mock_config_entry
):
    """The reauth dialog must target the expired account without taking down siblings."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=VERSION,
        minor_version=MINOR_VERSION,
        data={
            **mock_config_entry.data,
            "home_mode": True,
            "user_cluster_relations": {
                uid: {"accesskey": uid, "username": uid} for uid in ("41", "42")
            },
        },
    )
    entry.add_to_hass(hass)
    expired, healthy = AsyncMock(), AsyncMock()
    expired.get_pull_all.side_effect = ConfigEntryAuthFailed("expired")
    healthy.get_pull_all.return_value = _payload([])
    with (
        patch(
            "custom_components.diveracontrol.coordinator.DiveraAPI",
            side_effect=[expired, healthy],
        ),
        patch.object(hass.config_entries, "async_forward_entry_setups"),
        patch.object(hass.config_entries, "async_unload_platforms", return_value=True),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        coordinators = hass.data[DOMAIN]["test_cluster"]["coordinator"]
        assert list(coordinators) == ["42"]
        assert coordinators["42"].last_update_success
        flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
        assert len(flows) == 1
        assert flows[0]["step_id"] == "reauth_confirm"
        result = await hass.config_entries.flow.async_configure(flows[0]["flow_id"])
        assert result["description_placeholders"]["username"] == "41"
        hass.config_entries.flow.async_abort(flows[0]["flow_id"])
        assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize(
    "category,details",
    [
        ("api_unavailable", {"status": "503"}),
        ("api_connect_failed", {"method": "GET", "details": "DNS"}),
    ],
)
async def test_refresh_preserves_safe_error_category(coordinator, category, details):
    from homeassistant.exceptions import ConfigEntryNotReady

    coordinator.api = AsyncMock()
    coordinator.api.get_pull_all.side_effect = ConfigEntryNotReady(
        translation_domain=DOMAIN,
        translation_key=category,
        translation_placeholders=details,
    )
    with pytest.raises(UpdateFailed) as err:
        await coordinator._async_update_data()
    assert err.value.translation_key == category
    assert err.value.translation_placeholders == details
