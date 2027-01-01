"""Behavior checks against the real integration with synthetic HTTP responses only."""

import asyncio
import json
import logging
from unittest.mock import patch

import pytest
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.diveracontrol.const import MINOR_VERSION, VERSION
from custom_components.diveracontrol.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.diveracontrol.divera_api import DiveraAPI

BASE = "https://offline.invalid/"
DOMAIN = "diveracontrol"
PULL = BASE + "api/v2/pull/all"
LOGIN = BASE + "api/v2/auth/login"


def data(active=False, closed=False):
    items = (
        {
            "5": {
                "number": 5,
                "title": "SyntheticTitle",
                "closed": closed,
                "address": "SyntheticAddress",
                "lat": 12.345,
                "lng": 23.456,
            }
        }
        if active
        else {}
    )
    return {
        "success": True,
        "data": {
            "user": {"firstname": "SyntheticUser", "lastname": "Example", "access": {}},
            "ucr": {"42": {"cluster_id": "90", "name": "SyntheticUnit"}},
            "cluster": {"shortname": "X", "vehicle": {}, "address": {}},
            "alarm": {"items": items},
            "events": {"items": {}},
        },
    }


async def test_real_flow_and_reload(hass, aioclient_mock):
    web = aioclient_mock
    web.post(
        LOGIN,
        json={"success": True, "data": {"user": {"access_token": "synthetic-key"}}},
    )
    web.get(PULL, json=data())
    flow = hass.config_entries.flow
    menu = await flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert menu["menu_options"] == ["login", "accesskey"]
    start = await flow.async_configure(menu["flow_id"], {"next_step_id": "login"})
    assert start["step_id"] == "login"
    result = await flow.async_configure(
        start["flow_id"],
        user_input={
            "username": "test@example.invalid",
            "password": "synthetic-pw",
            "base_api_url": BASE,
            "update_interval_alarm": 30,
            "update_interval_data": 60,
        },
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY, result.get("errors")
    entry = result["result"]
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert [(m.upper(), u.path) for m, u, _, _ in web.mock_calls] == [
        ("POST", "/api/v2/auth/login"),
        ("GET", "/api/v2/pull/all"),
        ("GET", "/api/v2/pull/all"),
    ]
    assert web.mock_calls[-1][1].query["ucr"] == "42"
    assert hass.states.get("sensor.42_open_alarms").state == "0"
    events = []
    unsub = hass.bus.async_listen(
        "diveracontrol_alarm_event",
        callback(lambda e: events.append(e.data["alarm_event_type"])),
    )

    def response(active=True, closed=False):
        web.clear_requests()
        web.get(PULL, json=data(active, closed))

    def coord():
        return hass.data[DOMAIN]["90"]["coordinator"]["42"]

    response()
    await coord().async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.42_open_alarms").state == "1"
    assert events == ["alarm_opened"]
    logging.getLogger("custom_components.diveracontrol.lab").warning(
        "SyntheticOtherUnitLog"
    )
    report = json.dumps(await async_get_config_entry_diagnostics(hass, entry))
    assert "synthetic-key" not in report and "synthetic-pw" not in report
    assert all(
        v not in report
        for v in (
            "SyntheticTitle",
            "SyntheticUser",
            "SyntheticAddress",
            "SyntheticOtherUnitLog",
            "12.345",
        )
    )
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert events == ["alarm_opened"]
    response(closed=True)
    await coord().async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.42_open_alarms").state == "0"
    assert events == ["alarm_opened", "alarm_closed", "alarm_all_closed"]
    assert coord().update_interval.total_seconds() == 60
    response(active=False)
    await coord().async_refresh()
    await hass.async_block_till_done()
    assert coord().update_interval.total_seconds() == 60
    assert (
        hass.states.get("sensor.42_last_alarm").attributes["address"]
        == "SyntheticAddress"
    )
    unsub()
    assert await hass.config_entries.async_unload(entry.entry_id)


def add_entry(hass, relations):
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="SyntheticUnit",
        unique_id="90",
        version=VERSION,
        minor_version=MINOR_VERSION,
        data={
            "cluster_id": "90",
            "cluster_name": "SyntheticUnit",
            "base_api_url": BASE,
            "update_interval_alarm": 30,
            "update_interval_data": 60,
            "user_cluster_relations": {
                uid: {"accesskey": value, "username": "Example"}
                for uid, value in relations.items()
            },
        },
    )
    entry.add_to_hass(hass)
    return entry


async def test_partial_startup(hass, aioclient_mock, caplog):
    entry = add_entry(hass, {"41": "", "42": "only-test-A", "43": "only-test-B"})
    aioclient_mock.get(PULL + "?ucr=42", json=data())
    aioclient_mock.get(PULL + "?ucr=43", json={"success": False}, status=401)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    retained = list(hass.data.get(DOMAIN, {}).get("90", {}).get("coordinator", {}))
    assert aioclient_mock.call_count == 2
    assert retained == ["42"]
    assert entry.state is ConfigEntryState.LOADED
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert "NoneType" not in caplog.text


async def test_first_refresh_timeout(hass, aioclient_mock, caplog):
    entry = add_entry(hass, {"42": "only-test"})

    async def stalled(*args):
        await asyncio.Event().wait()

    aioclient_mock.get(PULL, side_effect=stalled)
    with patch("custom_components.diveracontrol._FIRST_REFRESH_TIMEOUT", 0.05):
        await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert aioclient_mock.call_count == 1
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert "NoneType" not in caplog.text


async def test_write_outcome(hass, aioclient_mock):
    api = DiveraAPI(hass, "42", "synthetic-key", BASE)
    aioclient_mock.post(BASE + "api/v2/alarms", exc=TimeoutError())
    payload = {"Alarm": {"title": "Synthetic alarm"}}
    with pytest.raises(HomeAssistantError):
        await api.post_alarms(payload)
    assert aioclient_mock.call_count == 0
    api.permissions.replace_permissions_from_ucr_data(
        {"data": {"user": {"access": {"alarm": True}}}}
    )
    with pytest.raises(HomeAssistantError) as err:
        await api.post_alarms(payload)
    assert err.value.translation_key == "api_write_unknown"
    assert aioclient_mock.call_count == 1
    assert all(body == payload for _, _, body, _ in aioclient_mock.mock_calls)


async def test_two_entries_diagnostics(hass, aioclient_mock, caplog):
    caplog.set_level(logging.DEBUG, logger="custom_components.diveracontrol")
    a = add_entry(hass, {"42": "only-test-A"})
    b = MockConfigEntry(
        domain=DOMAIN,
        title="SyntheticUnitB",
        unique_id="91",
        version=VERSION,
        minor_version=MINOR_VERSION,
        data={
            "cluster_id": "91",
            "cluster_name": "SyntheticUnitB",
            "base_api_url": BASE,
            "update_interval_alarm": 30,
            "update_interval_data": 60,
            "user_cluster_relations": {
                "52": {"accesskey": "only-test-B", "username": "ExampleB"}
            },
        },
    )
    b.add_to_hass(hass)
    other = data(True)
    other["data"]["ucr"] = {"52": {"cluster_id": "91", "name": "SyntheticUnitB"}}
    other["data"]["alarm"]["items"]["5"]["title"] = "UniqueSyntheticTitleFromUnitB"
    aioclient_mock.get(PULL + "?ucr=42", json=data())
    aioclient_mock.get(PULL + "?ucr=52", json=other)
    assert await hass.config_entries.async_setup(a.entry_id)
    await hass.async_block_till_done()
    for entry in (a, b):
        assert entry.state is ConfigEntryState.LOADED
    report = await async_get_config_entry_diagnostics(hass, a)
    assert report["configured_users"] == 1
    assert "UniqueSyntheticTitleFromUnitB" not in json.dumps(report)
    assert "UniqueSyntheticTitleFromUnitB" not in caplog.text
    assert "logs" not in report
    assert await hass.config_entries.async_unload(b.entry_id)
    assert await hass.config_entries.async_unload(a.entry_id)


async def test_upstream_unavailable(hass, aioclient_mock):
    entry = add_entry(hass, {"42": "only-test"})
    aioclient_mock.get(PULL, status=503, json={"success": False})
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_login_fallback(hass, aioclient_mock):
    aioclient_mock.post(LOGIN, status=401, json={"success": False})
    flow = hass.config_entries.flow
    menu = await flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert menu["menu_options"] == ["login", "accesskey"]
    start = await flow.async_configure(menu["flow_id"], {"next_step_id": "login"})
    result = await flow.async_configure(
        start["flow_id"],
        user_input={
            "username": "test@example.invalid",
            "password": "synthetic-pw",
            "base_api_url": BASE,
            "update_interval_alarm": 30,
            "update_interval_data": 60,
        },
    )
    assert result["step_id"] == "accesskey"
    assert result["data_schema"]({"accesskey": "new-key"})["base_api_url"] == BASE
    flow.async_abort(result["flow_id"])


async def test_home_mode(hass, aioclient_mock):
    """Use the real key form, platform loading, coordinator and write guard."""
    response = data(True)
    response["data"]["user"]["access"] = {"management": True}
    response["data"]["cluster"]["vehicle"] = {"99": {"name": "Vehicle"}}
    aioclient_mock.get(PULL, json=response)
    events = []
    unsub = hass.bus.async_listen("diveracontrol_alarm_event", events.append)
    flow = hass.config_entries.flow
    menu = await flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    form = await flow.async_configure(menu["flow_id"], {"next_step_id": "accesskey"})
    result = await flow.async_configure(
        form["flow_id"],
        {"base_api_url": BASE, "accesskey": "test-key", "home_mode": True},
    )
    entry = result["result"]
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    coordinator = hass.data[DOMAIN]["90"]["coordinator"]["42"]
    assert coordinator.data == {"alarm": {"open_alarms": 1}}
    sensors = hass.states.async_all("sensor")
    assert len(sensors) == 1 and sensors[0].state == "1"
    assert not hass.states.async_all(["event", "calendar", "device_tracker", "select"])
    assert "Synthetic" not in str(sensors[0].attributes)
    with pytest.raises(HomeAssistantError) as err:
        await coordinator.api.post_alarms({"Alarm": {"title": "Test"}})
    assert err.value.translation_key == "api_read_only"
    aioclient_mock.clear_requests()
    aioclient_mock.get(PULL, json=data())
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(sensors[0].entity_id).state == "0"
    assert aioclient_mock.call_count == 1 and not events
    unsub()
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_reauth(hass, aioclient_mock):
    """Reject the wrong account and reload after replacing the right key."""
    entry = add_entry(hass, {"42": "expired"})
    aioclient_mock.get(PULL, status=401, json={"success": False})
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    flow = hass.config_entries.flow
    [progress] = flow.async_progress_by_handler(DOMAIN)
    assert progress["step_id"] == "reauth_confirm"
    other = data()
    other["data"]["ucr"] = {"43": {"cluster_id": "90", "name": "SyntheticUnit"}}
    aioclient_mock.clear_requests()
    aioclient_mock.get(PULL, json=other)
    retry = await flow.async_configure(progress["flow_id"], {"accesskey": "wrong"})
    assert retry["errors"] == {"base": "wrong_account"}
    assert entry.data["user_cluster_relations"]["42"]["accesskey"] == "expired"
    aioclient_mock.clear_requests()
    aioclient_mock.get(PULL, json=data())
    result = await flow.async_configure(
        progress["flow_id"], {"accesskey": "replacement"}
    )
    assert result["reason"] == "reauth_successful"
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert entry.data["user_cluster_relations"]["42"]["accesskey"] == "replacement"
    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize("version,minor", [(1, 4), (VERSION, MINOR_VERSION)])
async def test_invalid_legacy_endpoint_creates_repair_without_io(
    hass, aioclient_mock, version, minor
):
    from homeassistant.helpers import issue_registry as ir

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Synthetic",
        version=version,
        minor_version=minor,
        data={
            "base_api_url": "http://offline.invalid/",
            "cluster_id": "90",
            "api_key": "old",
            "user_cluster_relations": {"42": {"accesskey": "old", "username": "Test"}},
        },
    )
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is (
        ConfigEntryState.MIGRATION_ERROR
        if version == 1
        else ConfigEntryState.SETUP_ERROR
    )
    assert aioclient_mock.call_count == 0
    issues = ir.async_get(hass)
    assert issues.async_get_issue(DOMAIN, f"invalid_endpoint_{entry.entry_id}")
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert issues.async_get_issue(DOMAIN, f"invalid_endpoint_{entry.entry_id}") is None


async def test_same_name_units_use_id(hass, aioclient_mock):
    response = data()
    response["data"]["ucr"]["51"] = {"cluster_id": "91", "name": "SyntheticUnit"}
    aioclient_mock.get(PULL, json=response)
    flow = hass.config_entries.flow
    menu = await flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    form = await flow.async_configure(menu["flow_id"], {"next_step_id": "accesskey"})
    select = await flow.async_configure(
        form["flow_id"],
        {"base_api_url": BASE, "accesskey": "test-key", "home_mode": True},
    )
    assert select["step_id"] == "multi_cluster"
    entry = (await flow.async_configure(select["flow_id"], {"clusters": "91"}))[
        "result"
    ]
    await hass.async_block_till_done()
    assert entry.unique_id == "91" and set(entry.data["user_cluster_relations"]) == {
        "51"
    }
    assert aioclient_mock.mock_calls[-1][1].query["ucr"] == "51"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_switch_home_mode_and_back(hass, aioclient_mock):
    """Existing full-mode entities stop publishing incident data after reload."""
    entry = add_entry(hass, {"42": "test-key"})
    aioclient_mock.get(PULL, json=data(True))
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert (
        hass.states.get("sensor.42_last_alarm").attributes["address"]
        == "SyntheticAddress"
    )
    for enabled in (True, False):
        flow = hass.config_entries.options
        menu = await flow.async_init(entry.entry_id)
        settings = await flow.async_configure(
            menu["flow_id"], {"next_step_id": "cluster_settings"}
        )
        result = await flow.async_configure(settings["flow_id"], {"home_mode": enabled})
        assert result["type"] is FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        coord = hass.data[DOMAIN]["90"]["coordinator"]["42"]
        assert coord.api.read_only is enabled
        if enabled:
            assert coord.data == {"alarm": {"open_alarms": 1}}
            assert all(
                "SyntheticAddress" not in str(state.attributes)
                for state in hass.states.async_all()
            )
        else:
            assert (
                hass.states.get("sensor.42_last_alarm").attributes["address"]
                == "SyntheticAddress"
            )
    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize("status", [404, 429])
async def test_login_service_errors_are_not_password_errors(
    hass, aioclient_mock, status
):
    aioclient_mock.post(LOGIN, status=status, json={"success": False})
    flow = hass.config_entries.flow
    menu = await flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    form = await flow.async_configure(menu["flow_id"], {"next_step_id": "login"})
    result = await flow.async_configure(
        form["flow_id"],
        {
            "base_api_url": BASE,
            "username": "test@example.invalid",
            "password": "testing",
        },
    )
    assert result["step_id"] == "login"
    assert result["errors"]["base"] in ("cannot_connect", "no_data")
    flow.async_abort(result["flow_id"])


async def test_delayed_first_refresh_updates_device_attributes(hass, aioclient_mock):
    entry = add_entry(hass, {"41": "test-slow", "42": "test-healthy"})
    aioclient_mock.get(PULL + "?ucr=41", status=429, json={"success": False})
    aioclient_mock.get(PULL + "?ucr=42", json=data())
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.41_cluster").state == "unavailable"
    better = data()
    better["data"]["ucr"] = {"41": {"cluster_id": "90", "name": "SyntheticUnit"}}
    better["data"]["cluster"]["address"] = {"city": "Example"}
    aioclient_mock.clear_requests()
    aioclient_mock.get(PULL, json=better)
    await hass.data[DOMAIN]["90"]["coordinator"]["41"].async_refresh()
    await hass.async_block_till_done()
    state = hass.states.get("sensor.41_cluster")
    assert state.state == "90" and state.attributes["shortname"] == "X"
    assert state.attributes["city"] == "Example"
    assert await hass.config_entries.async_unload(entry.entry_id)
