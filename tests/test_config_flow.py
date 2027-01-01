"""Tests for protected setup and configuration changes."""

from unittest.mock import MagicMock, patch

import pytest
import voluptuous as vol
from homeassistant.data_entry_flow import FlowResultType

from custom_components.diveracontrol.config_flow import DiveraControlConfigFlow
from custom_components.diveracontrol.options_flow import DiveraControlOptionsFlow


@pytest.mark.parametrize("step", ["accesskey", "login"])
async def test_reject_insecure_endpoint(hass, aioclient_mock, step):
    flow = DiveraControlConfigFlow()
    flow.hass = hass
    credentials = (
        {"accesskey": "test"}
        if step == "accesskey"
        else {"username": "test", "password": "test"}
    )
    result = await getattr(flow, f"async_step_{step}")(
        {**credentials, "base_api_url": "http://offline.invalid/"}
    )
    assert result["errors"] == {"base": "invalid_url"}
    assert result["step_id"] == step
    assert aioclient_mock.call_count == 0


@pytest.mark.parametrize(
    "change", [{"base_api_url": "https://other.invalid/"}, {"home_mode": True}]
)
async def test_merge_requires_same_endpoint_and_privacy_mode(hass, change):
    flow = DiveraControlConfigFlow()
    flow.hass = hass
    flow.final_entry = {
        "cluster_id": "90",
        "user_cluster_relations": {"42": {"accesskey": "new"}},
        **change,
    }
    entry = MagicMock(data={"cluster_id": "90", "user_cluster_relations": {}})
    with patch.object(flow, "_async_current_entries", return_value=[entry]):
        result = await flow._upsert_cluster()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "settings_mismatch"


async def test_options_do_not_disclose_or_redirect_saved_key(hass):
    entry = MagicMock(
        data={
            "cluster_id": "90",
            "user_cluster_relations": {"42": {"accesskey": "stored"}},
        }
    )
    flow = DiveraControlOptionsFlow(entry)
    flow.hass = hass
    result = await flow.async_step_user_select({"ucr_id": "42"})
    with pytest.raises(vol.Invalid):
        result["data_schema"]({})
    settings = await flow.async_step_cluster_settings()
    with pytest.raises(vol.Invalid):
        settings["data_schema"]({"base_api_url": "https://other.invalid/"})
