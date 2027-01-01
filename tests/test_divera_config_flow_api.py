"""Test actual config client behavior with offline HTTP fixtures."""

import pytest
from aiohttp import ClientError

from custom_components.diveracontrol.divera_api import DiveraAPIClient

BASE = "https://example.invalid/api/v2/"
HOST = "https://example.invalid/"
KEY = "synthetic-key"


@pytest.mark.parametrize("login", [True, False])
@pytest.mark.parametrize("failure", [ClientError("offline"), TimeoutError()])
async def test_offline_access_returns_cannot_connect(
    hass, aioclient_mock, login, failure
):
    client = DiveraAPIClient(hass, HOST, max_retries=0)
    if login:
        aioclient_mock.post(BASE + "auth/login", exc=failure)
        inputs = {"username": "user", "password": "synthetic"}
    else:
        aioclient_mock.get(BASE + "pull/all", exc=failure)
        inputs = {"accesskey": KEY}
    assert await client.request_access(inputs) == ({"base": "cannot_connect"}, {})
    assert aioclient_mock.call_count == 1


@pytest.mark.parametrize("status", [401, 403])
async def test_rejected_key_is_not_a_network_failure(hass, aioclient_mock, status):
    aioclient_mock.get(BASE + "pull/all", status=status, text="not JSON")
    result = await DiveraAPIClient(hass, HOST).request_access({"accesskey": KEY})
    assert result == ({"base": "invalid_accesskey"}, {})


async def test_login_discovers_units_without_storing_password(hass, aioclient_mock):
    aioclient_mock.post(
        BASE + "auth/login",
        json={"success": True, "data": {"user": {"access_token": KEY}}},
    )
    aioclient_mock.get(
        BASE + "pull/all?accesskey=" + KEY,
        json={
            "success": True,
            "data": {
                "ucr": {
                    "1": {"cluster_id": 2, "name": "Unit A"},
                    "3": {"cluster_id": 4, "name": "Unit B"},
                },
                "user": {"firstname": "Test", "lastname": "User"},
            },
        },
    )
    inputs = {"username": "test@example.invalid", "password": " synthetic pass "}
    errors, entries = await DiveraAPIClient(hass, HOST).request_access(inputs)
    assert errors == {}
    assert set(entries) == {"2", "4"}
    assert entries["2"]["user_cluster_relations"] == {
        "1": {"username": "Test User", "accesskey": KEY}
    }
    assert entries["4"]["cluster_name"] == "Unit B"
    assert entries["2"]["update_interval_alarm"] == 30
    assert entries["2"]["update_interval_data"] == 60
    assert entries["2"]["base_api_url"] == HOST.rstrip("/")
    assert aioclient_mock.mock_calls[0][2]["Login"]["password"] == inputs["password"]
    assert inputs["password"] not in str(entries)


@pytest.mark.parametrize(
    "data,expected",
    [
        ({}, "no_clusters_found"),
        ({"ucr": []}, "no_data"),
        ({"ucr": {"1": []}}, "no_data"),
        ({"ucr": {"1": {"cluster_id": 2}}}, "invalid_cluster_structure"),
        ({"ucr": {"1": {"cluster_id": {"id": 2}}}}, "no_data"),
        ({"ucr": {"1": {"cluster_id": None}}}, "no_clusters_found"),
    ],
)
async def test_invalid_cluster_data(hass, aioclient_mock, data, expected):
    aioclient_mock.get(BASE + "pull/all", json={"success": True, "data": data})
    assert await DiveraAPIClient(hass, HOST).request_access({"accesskey": KEY}) == (
        {"base": expected},
        {},
    )


async def test_preserve_relations_for_same_unit_and_validated_host(
    hass, aioclient_mock
):
    unit = {"cluster_id": 2, "name": "Test unit"}
    aioclient_mock.get(
        BASE + "pull/all",
        json={"success": True, "data": {"ucr": {"1": unit, "3": unit}}},
    )
    errors, entries = await DiveraAPIClient(hass, HOST).request_access(
        {"accesskey": KEY, "base_api_url": "https://other.invalid"}
    )
    assert not errors
    assert entries["2"]["base_api_url"] == HOST.rstrip("/")
    assert set(entries["2"]["user_cluster_relations"]) == {"1", "3"}
