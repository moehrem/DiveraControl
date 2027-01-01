"""Only export technical counters, never user data or log records."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import (
    D_HOME_MODE,
    D_UPDATE_INTERVAL_ALARM,
    D_UPDATE_INTERVAL_DATA,
    MINOR_VERSION,
    PATCH_VERSION,
    VERSION,
)
from .utils import get_cluster_coordinators_ucrs_from_config_hass


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, config_entry: ConfigEntry
) -> dict[str, object]:
    """Build a bounded summary, even while the entry is unavailable."""
    data = config_entry.data
    _, coordinators, relations = get_cluster_coordinators_ucrs_from_config_hass(
        data, hass
    )
    return {
        "version": f"{VERSION}.{MINOR_VERSION}.{PATCH_VERSION}",
        D_HOME_MODE: data.get(D_HOME_MODE) is True,
        "configured_users": len(relations),
        "active_coordinators": len(coordinators),
        "successful_updates": sum(
            coord.last_update_success is True for coord in coordinators.values()
        ),
        "intervals": {
            key: data[key]
            for key in (D_UPDATE_INTERVAL_DATA, D_UPDATE_INTERVAL_ALARM)
            if isinstance(data.get(key), int)
        },
    }
