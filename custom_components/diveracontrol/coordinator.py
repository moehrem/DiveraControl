"""Coordinator for DiveraControl integration."""

import logging
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    D_ACCESSKEY,
    D_ALARM,
    D_BASE_API_URL,
    D_CLUSTER_ID,
    D_CLUSTER_NAME,
    D_DATA,
    D_HOME_MODE,
    D_OPEN_ALARMS,
    D_RELATIONS_KEY,
    D_UCR_ID,
    D_UPDATE_INTERVAL_ALARM,
    D_UPDATE_INTERVAL_DATA,
    D_USERNAME,
    DOMAIN,
    UPDATE_INTERVAL_ALARM,
    UPDATE_INTERVAL_DATA,
)
from .divera_api import DiveraAPI
from .divera_data import count_open_alarms, update_data

_LOGGER = logging.getLogger(__name__)


class DiveraCoordinator(DataUpdateCoordinator):
    """Manages all data handling."""

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: ConfigEntry,
        ucr_id: str,
    ) -> None:
        """Create a coordinator for one user relation within the cluster."""
        self.home_mode = config_entry.data.get(D_HOME_MODE, False)
        self.api: DiveraAPI | None = None

        self.cluster_id: str = config_entry.data.get(D_CLUSTER_ID, "")
        self.cluster_name: str = config_entry.data.get(D_CLUSTER_NAME, "")

        self.ucr_id: str = ucr_id
        self.ucr_data: dict[str, Any] = config_entry.data.get(D_RELATIONS_KEY, {}).get(
            str(ucr_id), {}
        )
        self.user_name: str = self.ucr_data.get(D_USERNAME, "")

        self.interval_data: dict[str, timedelta] = {
            D_UPDATE_INTERVAL_ALARM: timedelta(
                seconds=config_entry.data.get(
                    D_UPDATE_INTERVAL_ALARM, UPDATE_INTERVAL_ALARM
                )
            ),
            D_UPDATE_INTERVAL_DATA: timedelta(
                seconds=config_entry.data.get(
                    D_UPDATE_INTERVAL_DATA, UPDATE_INTERVAL_DATA
                )
            ),
        }

        super().__init__(
            hass,
            _LOGGER,
            name="DiveraCoordinator",
            update_interval=self.interval_data.get(D_UPDATE_INTERVAL_DATA),
            config_entry=config_entry,
        )

    async def _async_setup(self) -> None:
        """Initialize the client once during HA's first refresh."""
        assert self.config_entry is not None
        accesskey = self.ucr_data.get(D_ACCESSKEY)
        base_url = self.config_entry.data.get(D_BASE_API_URL)
        if not accesskey or not base_url:
            raise UpdateFailed("Missing Divera account configuration")
        try:
            self.api = DiveraAPI(
                self.hass,
                self.ucr_id,
                accesskey,
                base_url,
                read_only=self.home_mode,
                cluster_id=self.cluster_id,
            )
        except Exception:  # noqa: BLE001 - keep request details out of HA logs
            raise UpdateFailed("Cannot initialize Divera client") from None

    async def _async_update_data(self) -> dict[str, Any]:
        """Publish only complete snapshots, without including API details in logs."""
        if self.api is None:
            raise UpdateFailed("Divera client is unavailable")
        try:
            raw = await self.api.get_pull_all()
            data = raw.get(D_DATA)
            if raw.get("success") is not True or not isinstance(data, dict) or not data:
                raise UpdateFailed("Invalid Divera response")
            if self.home_mode:
                count = count_open_alarms(data.get(D_ALARM))
                snapshot = {D_ALARM: {D_OPEN_ALARMS: count}}
            else:
                snapshot = await update_data(self.api, raw, self.data)
                count = snapshot[D_ALARM].get(D_OPEN_ALARMS, 0)
        except ConfigEntryAuthFailed as err:
            if (err.translation_placeholders or {}).get("status") == "403":
                raise UpdateFailed("Divera access denied") from None
            assert self.config_entry is not None
            self.config_entry.async_start_reauth(
                self.hass, data={D_UCR_ID: self.ucr_id}
            )
            raise ConfigEntryAuthFailed("Divera authentication failed") from None
        except HomeAssistantError as err:
            if err.translation_domain == DOMAIN and err.translation_key:
                raise UpdateFailed(
                    translation_domain=DOMAIN,
                    translation_key=err.translation_key,
                    translation_placeholders=err.translation_placeholders,
                ) from None
            raise UpdateFailed("Unable to refresh Divera data") from None
        except Exception as err:  # noqa: BLE001 - never include private response data
            raise UpdateFailed(
                f"Invalid Divera update ({type(err).__name__})"
            ) from None

        self.update_interval = self.interval_data[
            D_UPDATE_INTERVAL_ALARM if count else D_UPDATE_INTERVAL_DATA
        ]
        return snapshot
