"""Client transport policy and safe diagnostic output."""

import logging
import traceback
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import pytest
from aiohttp import ClientConnectorDNSError, ClientError, ClientResponseError
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    ConfigEntryNotReady,
    HomeAssistantError,
)

from custom_components.diveracontrol.divera_api import (
    DiveraAPIClient,
    is_valid_base_url,
)

BASE = "https://example.invalid/installation/"
MARKER = "synthetic-private-marker"


@pytest.fixture
def session():
    with patch(
        "custom_components.diveracontrol.divera_api._get_session"
    ) as get_session:
        yield get_session.return_value


@pytest.mark.parametrize(
    "value",
    [
        "http://example.invalid",
        "https:",
        "https:///empty",
        "//missing",
        "https://user:pass@example.invalid",
        "https://example.invalid?param",
        "https://example.invalid#part",
        "https://example.invalid:99999",
        "https://example.invalid:0",
        "https://bad host/",
        "https://bad\\host/",
    ],
)
async def test_invalid_target_rejected_before_session(hass, session, value):
    assert not is_valid_base_url(value)
    with pytest.raises(HomeAssistantError) as error:
        DiveraAPIClient(hass, value)
    assert error.value.translation_key == "api_invalid_url"
    session.request.assert_not_called()


@pytest.mark.parametrize(
    "value", [BASE, "https://[::1]:8443/", "https://example.invalid:9443/sub/path"]
)
def test_https_installation_targets(value):
    assert is_valid_base_url(value)


@pytest.mark.parametrize(
    "status,expected",
    [
        (401, ConfigEntryAuthFailed),
        (403, ConfigEntryAuthFailed),
        (404, HomeAssistantError),
        (503, ConfigEntryNotReady),
    ],
)
async def test_error_chain_does_not_render_private_data(
    hass, session, caplog, status, expected
):
    caplog.set_level(logging.DEBUG)
    client = DiveraAPIClient(hass, BASE, max_retries=0)
    error = ClientResponseError(
        MagicMock(real_url=BASE + "?accesskey=" + MARKER),
        (),
        status=status,
        message=MARKER,
    )
    session.request.side_effect = error
    with pytest.raises(expected) as result:
        await client._request("pull/all", params={"accesskey": MARKER})
    assert result.value.translation_placeholders == {"status": str(status)}
    assert MARKER not in "".join(traceback.format_exception(result.value))
    assert MARKER not in caplog.text
    session.request.assert_called_once()


async def test_dns_error_keeps_safe_hint(hass, session):
    session.request.side_effect = ClientConnectorDNSError(
        MagicMock(host="example.invalid", port=443, ssl=True), OSError(-2, MARKER)
    )
    client = DiveraAPIClient(hass, BASE)
    with pytest.raises(ConfigEntryNotReady) as exc:
        await client._request("pull/all")
    assert "DNS" in exc.value.translation_placeholders["details"]
    assert MARKER not in "".join(traceback.format_exception(exc.value))


@pytest.mark.parametrize(
    "failure", [TimeoutError(), ClientResponseError(MagicMock(), (), status=503)]
)
async def test_transient_get_retries(hass, session, failure):
    client = DiveraAPIClient(hass, BASE, max_retries=1)
    ok = MagicMock()
    ok.__aenter__.return_value = MagicMock(status=200)
    ok.__aenter__.return_value.json = AsyncMock(return_value={"success": True})
    session.request.side_effect = [failure, ok]
    with patch(
        "custom_components.diveracontrol.divera_api.asyncio.sleep",
        new_callable=AsyncMock,
    ) as sleep:
        assert await client._request("pull/all") == {"success": True}
        sleep.assert_awaited_once_with(1)
    assert session.request.call_count == 2


async def test_get_timeout_exhausted(hass, session):
    client = DiveraAPIClient(hass, BASE, max_retries=1)
    session.request.side_effect = TimeoutError()
    with patch(
        "custom_components.diveracontrol.divera_api.asyncio.sleep",
        new_callable=AsyncMock,
    ), pytest.raises(ConfigEntryNotReady) as exc:
        await client._request("pull/all")
    assert exc.value.translation_key == "api_timeout"
    assert exc.value.translation_placeholders == {"method": "GET", "attempts": "2"}


@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE"])
@pytest.mark.parametrize(
    "failure",
    [
        TimeoutError(),
        ClientError(MARKER),
        ClientResponseError(MagicMock(), (), status=503),
    ],
)
async def test_ambiguous_write_never_retried(hass, session, method, failure):
    client = DiveraAPIClient(hass, BASE)
    session.request.side_effect = failure
    with pytest.raises(HomeAssistantError) as exc:
        await client._request("alarms", method, payload={"title": MARKER})
    assert exc.value.translation_key == "api_write_unknown"
    assert MARKER not in "".join(traceback.format_exception(exc.value))
    session.request.assert_called_once()


@pytest.mark.parametrize("status", [301, 302, 307, 308])
async def test_redirect_not_followed(hass, session, status):
    client = DiveraAPIClient(hass, BASE)
    session.request.return_value.__aenter__.return_value = MagicMock(status=status)
    with pytest.raises(HomeAssistantError) as exc:
        await client._request_auth_login("user", MARKER)
    assert exc.value.translation_key == "api_http_error"
    session.request.assert_called_once()
    assert session.request.call_args.kwargs["allow_redirects"] is False


@pytest.mark.parametrize(
    "failure", [aiohttp.ServerDisconnectedError(), aiohttp.ClientOSError()]
)
async def test_real_transport_cannot_replay_put(hass, failure):
    """Run aiohttp's retry loop with an entirely fake connection."""
    client = DiveraAPIClient(hass, BASE)
    assert client._session is DiveraAPIClient(hass, BASE)._session
    with patch.object(
        client._session.connector, "connect", return_value=MagicMock()
    ), patch.object(
        aiohttp.ClientRequest, "send", side_effect=failure
    ) as send, pytest.raises(
        HomeAssistantError
    ) as error:
        await client._request("alarms", "PUT", payload={"title": MARKER})
    assert error.value.translation_key == "api_write_unknown"
    send.assert_awaited_once()


@pytest.mark.parametrize("body", [{}, [], {"success": "true"}, {"message": MARKER}])
async def test_unconfirmed_write_is_unknown(hass, aioclient_mock, body, caplog):
    aioclient_mock.post(BASE + "alarms", json=body)
    with pytest.raises(HomeAssistantError) as error:
        await DiveraAPIClient(hass, BASE)._request("alarms", "POST")
    assert error.value.translation_key == "api_write_unknown"
    assert MARKER not in caplog.text
    assert aioclient_mock.call_count == 1


@pytest.mark.parametrize("method", ["POST", "PUT"])
async def test_connector_failure_precedes_write(hass, method):
    """A failed connection cannot have delivered an alarm."""
    client = DiveraAPIClient(hass, BASE)
    failure = ClientConnectorDNSError(
        MagicMock(host="example.invalid", port=443, ssl=True), OSError(-2, MARKER)
    )
    with patch.object(
        client._session.connector, "connect", side_effect=failure
    ) as connect, patch.object(aiohttp.ClientRequest, "send") as send, pytest.raises(
        ConfigEntryNotReady
    ) as err:
        await client._request("alarms", method, payload={"title": MARKER})
    assert err.value.translation_key == "api_connect_failed"
    assert MARKER not in "".join(traceback.format_exception(err.value))
    connect.assert_awaited_once()
    send.assert_not_called()
