"""Test the runtime client at its HTTP boundary."""

import pytest
from homeassistant.exceptions import HomeAssistantError
from custom_components.diveracontrol.divera_api import DiveraAPI, DiveraAPIClient

HOST = "https://example.invalid/"
BASE = HOST + "api/v2/"


@pytest.mark.parametrize(
    "operation,args",
    [
        ("post_alarms", ({},)),
        ("put_alarms", (1, {})),
        ("post_close_alarm", (1, {})),
        ("post_confirm_alarm", ({}, 1)),
        ("post_vehicle_status", (1, {})),
        ("post_using_vehicle_property", (1, {})),
        ("post_using_vehicle_crew", (1, "reset", {})),
        ("post_message", ({},)),
        ("post_news", ({},)),
        ("post_user_status", ({"Status": {"id": 1}},)),
    ],
)
async def test_read_only_blocks_every_runtime_write(
    hass, aioclient_mock, operation, args
):
    client = DiveraAPI(hass, "1", "synthetic", HOST, read_only=True)
    aioclient_mock.get(
        BASE + "pull/all",
        json={"success": True, "data": {"user": {"access": {"management": True}}}},
    )
    await client.get_pull_all()
    assert client.permissions.has_permission("management")
    with pytest.raises(HomeAssistantError) as error:
        await getattr(client, operation)(*args)
    assert error.value.translation_key == "api_read_only"
    assert aioclient_mock.call_count == 1


async def test_runtime_alarm_with_permission(hass, aioclient_mock):
    client = DiveraAPI(hass, "1", "synthetic", HOST)
    with pytest.raises(HomeAssistantError):
        await client.post_alarms({})
    assert aioclient_mock.call_count == 0
    aioclient_mock.get(
        BASE + "pull/all",
        json={"success": True, "data": {"user": {"access": {"alarm": True}}}},
    )
    aioclient_mock.post(
        BASE + "alarms?ucr=1&accesskey=synthetic", json={"success": True}
    )
    await client.get_pull_all()
    await client.post_alarms({"title": "test"})
    assert aioclient_mock.call_count == 2


@pytest.mark.parametrize(
    "body",
    [
        {"success": False, "message": "synthetic-private"},
        [],
        None,
        {"success": True, "data": []},
        {"success": True},
    ],
)
async def test_invalid_pull_data_is_not_accepted(hass, aioclient_mock, body):
    aioclient_mock.get(BASE + "pull/all", json=body)
    with pytest.raises(HomeAssistantError) as exc:
        await DiveraAPI(hass, "1", "synthetic", HOST).get_pull_all()
    assert exc.value.translation_key == "api_invalid_response"
    assert "synthetic-private" not in str(exc.value)


async def test_blank_key(hass, aioclient_mock):
    result = await DiveraAPIClient(hass, HOST).request_access({"accesskey": "  "})
    assert result == ({"base": "invalid_accesskey"}, {})
    assert aioclient_mock.call_count == 0


@pytest.mark.parametrize(
    "operation,args",
    [
        ("post_vehicle_status", (2, {})),
        ("post_using_vehicle_property", (2, {})),
        ("post_using_vehicle_crew", (2, "reset", {})),
    ],
)
async def test_vehicle_allowlist_covers_all_vehicle_writes(
    hass, aioclient_mock, operation, args
):
    client = DiveraAPI(hass, "1", "test", HOST)
    client.permissions.replace_permissions_from_ucr_data(
        {
            "data": {
                "user": {
                    "access": {
                        "status": True,
                        "status_vehicle": True,
                        "status_actions": {"vehicle_ids": [1]},
                    }
                }
            }
        }
    )
    with pytest.raises(HomeAssistantError):
        await getattr(client, operation)(*args)
    assert aioclient_mock.call_count == 0
