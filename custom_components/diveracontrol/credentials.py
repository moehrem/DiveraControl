"""Validate credential replacements against the original unit and user."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from .const import (
    BASE_API_URL,
    D_ACCESSKEY,
    D_BASE_API_URL,
    D_CLUSTER_ID,
    D_RELATIONS_KEY,
    DOMAIN,
)
from .divera_api import DiveraAPIClient, is_valid_base_url

PENDING_CLUSTER = "pending_cluster_id"


def needs_cluster_lookup(hass: HomeAssistant, entry: ConfigEntry, uid: str) -> bool:
    """Only legacy offline migrations may have a UCR in place of the unit ID."""
    if PENDING_CLUSTER in entry.data:
        return entry.data[PENDING_CLUSTER] is True
    # Older releases recorded the fallback in the repair registry.
    return (
        len(entry.data.get(D_RELATIONS_KEY, {})) == 1
        and entry.data.get(D_CLUSTER_ID) in ("", uid)
        and ir.async_get(hass).async_get_issue(
            DOMAIN, f"migration_offline_v2_0_0_{entry.entry_id}"
        )
        is not None
    )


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
    if needs_cluster_lookup(hass, entry, ucr_id):
        matches = [unit for unit in units.values() if ucr_id in unit[D_RELATIONS_KEY]]
        return None if len(matches) == 1 else "wrong_account"
    unit = units.get(str(entry.data[D_CLUSTER_ID]))
    if unit is None or ucr_id not in {str(uid) for uid in unit[D_RELATIONS_KEY]}:
        return "wrong_account"
    return None
