"""Test the complete integration-owned diagnostic payload."""

import json
import logging
from types import SimpleNamespace

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.diveracontrol.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.diveracontrol.const import (
    DOMAIN,
    VERSION,
    MINOR_VERSION,
    PATCH_VERSION,
)


async def test_diagnostics_are_technical_only(hass):
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            "base_api_url": "https://synthetic.invalid/",
            "cluster_id": "unit-A",
            "user_cluster_relations": {
                "u1": {"accesskey": "synthetic", "username": "someone"}
            },
            "update_interval_alarm": 30,
            "update_interval_data": "bad-setting",
        },
    )
    hass.data[DOMAIN] = {
        "unit-A": {
            "coordinator": {
                "u1": SimpleNamespace(
                    last_update_success=True,
                    data={"alarm": {"unknown_field": ["address", 12.34]}},
                )
            }
        }
    }
    logging.getLogger("custom_components.diveracontrol").warning("Other unit log")
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert json.loads(json.dumps(result)) == {
        "version": f"{VERSION}.{MINOR_VERSION}.{PATCH_VERSION}",
        "home_mode": False,
        "configured_users": 1,
        "active_coordinators": 1,
        "successful_updates": 1,
        "intervals": {"update_interval_alarm": 30},
    }
    hass.data.pop(DOMAIN)
    unloaded = await async_get_config_entry_diagnostics(hass, entry)
    assert unloaded["active_coordinators"] == unloaded["successful_updates"] == 0
