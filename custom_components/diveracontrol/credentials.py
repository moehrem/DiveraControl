"""Validate credential replacements against the original unit and user."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import (
    BASE_API_URL,
    D_ACCESSKEY,
    D_BASE_API_URL,
    D_CLUSTER_ID,
    D_RELATIONS_KEY,
)
from .divera_api import DiveraAPIClient, is_valid_base_url


async def validate_replacement(
    hass: HomeAssistant, entry: ConfigEntry, ucr_id: str, key: str
) -> str | None:
    """Return a translated error key or allow replacement of this relation only."""
    base_url = entry.data.get(D_BASE_API_URL, BASE_API_URL)
    if not is_valid_base_url(base_url):
        return "invalid_url"
    errors, units = await DiveraAPIClient(hass, base_url).request_access(
        {D_ACCESSKEY: key, D_BASE_API_URL: base_url}
    )
    if errors:
        reason = errors.get("base")
        if reason in ("invalid_accesskey", "cannot_connect"):
            return reason
        return "no_data"
    unit = units.get(str(entry.data[D_CLUSTER_ID]))
    if unit is None or ucr_id not in {str(uid) for uid in unit[D_RELATIONS_KEY]}:
        return "wrong_account"
    return None
