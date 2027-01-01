"""Initializing DiveraControl integration."""

import asyncio
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    ConfigEntryError,
    ConfigEntryNotReady,
)
from homeassistant.helpers import (
    device_registry as dr,
)
from homeassistant.helpers import (
    entity_registry as er,
)
from homeassistant.helpers import (
    issue_registry as ir,
)

from .alarm_event import DiveraAlarmEventBusManager
from .calendar_filters import with_calendar_filter_defaults
from .const import (
    BASE_API_URL,
    D_ACCESSKEY,
    D_BASE_API_URL,
    D_CLUSTER_ID,
    D_CLUSTER_NAME,
    D_COORDINATOR,
    D_HOME_MODE,
    D_INTEGRATION_VERSION,
    D_RELATIONS_KEY,
    D_UCR_ID,
    D_UPDATE_INTERVAL_ALARM,
    D_UPDATE_INTERVAL_DATA,
    D_USE_WEBHOOKS,
    D_USERNAME,
    DOMAIN,
    MINOR_VERSION,
    PATCH_VERSION,
    VERSION,
)
from .coordinator import DiveraCoordinator
from .credentials import PENDING_CLUSTER, needs_cluster_lookup
from .divera_api import DiveraAPIClient, is_valid_base_url
from .service import async_register_services
from .utils import (
    get_cluster_coordinators_ucrs_from_config_hass,
    get_device_config_entry_ids,
    has_account_conflict,
)

PLATFORMS: list[Platform] = [
    Platform.CALENDAR,
    Platform.DEVICE_TRACKER,
    Platform.EVENT,
    Platform.SELECT,
    Platform.SENSOR,
]
_LOGGER = logging.getLogger(__name__)


async def async_setup(hass: HomeAssistant, config: ConfigEntry) -> bool:
    """Set up DiveraControl at Home Assistant start to register services."""
    async_register_services(hass, DOMAIN)
    return True


_FIRST_REFRESH_TIMEOUT = 10.0


async def _first_refresh(coordinator: DiveraCoordinator) -> None:
    """Let HA initialize the client and perform one bounded initial refresh."""
    async with asyncio.timeout(_FIRST_REFRESH_TIMEOUT):
        await coordinator.async_config_entry_first_refresh()


def _valid_endpoint(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Give legacy entries a repair path without sending their stored keys."""
    if is_valid_base_url(entry.data.get(D_BASE_API_URL, BASE_API_URL)):
        return True
    ir.async_create_issue(
        hass,
        DOMAIN,
        f"invalid_endpoint_{entry.entry_id}",
        is_fixable=False,
        severity=ir.IssueSeverity.ERROR,
        translation_key="invalid_endpoint",
        translation_placeholders={"name": entry.title},
    )
    return False


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Clear the endpoint warning when the obsolete entry is removed."""
    ir.async_delete_issue(hass, DOMAIN, f"invalid_endpoint_{entry.entry_id}")


async def _resolve_migrated_cluster(
    hass: HomeAssistant, entry: ConfigEntry, relations: dict, cluster_id: str
) -> str:
    """Replace the v1 offline fallback only after verifying the stored relation."""
    if len(relations) != 1:
        return cluster_id
    uid, relation = next(iter(relations.items()))
    if not needs_cluster_lookup(hass, entry, uid):
        return cluster_id
    if not isinstance(relation, dict) or not relation.get(D_ACCESSKEY):
        raise ConfigEntryAuthFailed("Missing migrated Divera credentials")
    client = DiveraAPIClient(hass, entry.data.get(D_BASE_API_URL, BASE_API_URL))
    try:
        async with asyncio.timeout(_FIRST_REFRESH_TIMEOUT):
            errors, units = await client.request_access(
                {D_ACCESSKEY: relation.get(D_ACCESSKEY)}
            )
    except TimeoutError:
        raise ConfigEntryNotReady("Cannot refresh migrated Divera account") from None
    if errors.get("base") == "cannot_connect":
        raise ConfigEntryNotReady("Cannot refresh migrated Divera account")
    if errors.get("base") == "invalid_accesskey":
        raise ConfigEntryAuthFailed("Divera authentication failed")
    matches = [unit for unit in units.values() if uid in unit[D_RELATIONS_KEY]]
    if len(matches) != 1:
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN, translation_key="api_invalid_response"
        )
    unit = matches[0]
    resolved = str(unit[D_CLUSTER_ID])
    owner = hass.config_entries.async_entry_for_domain_unique_id(DOMAIN, resolved)
    if owner and owner.entry_id != entry.entry_id:
        raise ConfigEntryError(
            translation_domain=DOMAIN, translation_key="account_conflict"
        )
    updated = {
        **entry.data,
        D_CLUSTER_ID: resolved,
        D_CLUSTER_NAME: unit[D_CLUSTER_NAME],
    }
    if resolved == uid:
        updated[PENDING_CLUSTER] = False
    else:
        updated.pop(PENDING_CLUSTER, None)
    hass.config_entries.async_update_entry(entry, data=updated, unique_id=resolved)
    return resolved


async def async_setup_entry(hass: HomeAssistant, config_entry: ConfigEntry) -> bool:
    """Start independent accounts without losing their identity on partial failure."""
    if not _valid_endpoint(hass, config_entry):
        raise ConfigEntryError(
            translation_domain=DOMAIN, translation_key="api_invalid_url"
        )
    cluster_id, _, relations = get_cluster_coordinators_ucrs_from_config_hass(
        config_entry.data, hass
    )
    if not isinstance(relations, dict):
        raise ConfigEntryNotReady("Missing Divera accounts")
    if has_account_conflict(hass, relations, config_entry.entry_id):
        raise ConfigEntryError(
            translation_domain=DOMAIN, translation_key="account_conflict"
        )
    cluster_id = await _resolve_migrated_cluster(
        hass, config_entry, relations, cluster_id
    )
    candidates = {
        uid: DiveraCoordinator(hass, config_entry, uid)
        for uid, relation in relations.items()
        if isinstance(relation, dict) and relation.get(D_ACCESSKEY)
    }
    # gather propagates cancellation of the parent to all pending refreshes.
    results = await asyncio.gather(
        *(_first_refresh(coord) for coord in candidates.values()),
        return_exceptions=True,
    )
    coordinators: dict[str, DiveraCoordinator] = {}
    ready = 0
    for (uid, coord), result in zip(candidates.items(), results, strict=True):
        if result is None and coord.data is not None:
            coordinators[uid] = coord
            ready += 1
        elif isinstance(result, (ConfigEntryNotReady, TimeoutError)) and coord.api:
            # Initialized clients can recover on their normal HA polling schedule.
            # An empty snapshot with unavailable entities cannot signal an all-clear.
            coord.last_update_success = False
            coord.data = {}
            coordinators[uid] = coord

    failure = next(
        (
            error
            for error in results
            if isinstance(error, ConfigEntryNotReady)
            and error.translation_domain == DOMAIN
            and error.translation_key
        ),
        None,
    )
    if not ready:
        if failure:
            raise ConfigEntryNotReady(
                translation_domain=DOMAIN,
                translation_key=failure.translation_key,
                translation_placeholders=failure.translation_placeholders,
            ) from None
        if results and all(isinstance(r, ConfigEntryAuthFailed) for r in results):
            raise ConfigEntryAuthFailed("Divera authentication failed")
        raise ConfigEntryNotReady("No Divera account available for first refresh")
    if ready < len(relations):
        if failure:
            _LOGGER.warning(
                "Some Divera accounts are unavailable (%s)", failure.translation_key
            )
        else:
            _LOGGER.warning("Some Divera accounts are unavailable")

    home_mode = config_entry.data.get(D_HOME_MODE, False)
    platforms = [Platform.SENSOR] if home_mode else PLATFORMS
    hass.data.setdefault(DOMAIN, {})[cluster_id] = {
        D_COORDINATOR: coordinators,
        "platforms": platforms,
    }
    if not home_mode:
        for coordinator in coordinators.values():
            manager = DiveraAlarmEventBusManager(hass, coordinator)
            manager.start()
            config_entry.async_on_unload(manager.stop)
    await hass.config_entries.async_forward_entry_setups(config_entry, platforms)
    return True


async def async_unload_entry(hass: HomeAssistant, config_entry: ConfigEntry) -> bool:
    """Unload the platforms originally loaded, even if options just changed."""
    cluster_id = config_entry.data.get(D_CLUSTER_ID)
    clusters = hass.data.get(DOMAIN, {})
    platforms = clusters.get(cluster_id, {}).get("platforms", PLATFORMS)
    if not await hass.config_entries.async_unload_platforms(config_entry, platforms):
        return False

    clusters.pop(cluster_id, None)
    if not clusters:
        hass.data.pop(DOMAIN, None)
    return True


async def async_remove_config_entry_device(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    device_entry: dr.DeviceEntry,
) -> bool:
    """Remove a user device from a cluster config entry.

    Home Assistant calls this when the user clicks "Delete device" in the UI.
    We remove the matching UCR relation from D_RELATIONS_KEY and reload the
    entry so related entities are cleaned up and not recreated.
    """

    ucr_id: str | None = next(
        (
            identifier
            for domain, identifier in device_entry.identifiers
            if domain == DOMAIN
        ),
        None,
    )
    if ucr_id is None:
        return False

    if ucr_id == str(config_entry.data.get(D_CLUSTER_ID, "")):
        return False

    user_cluster_relations = config_entry.data.get(D_RELATIONS_KEY, {})
    if not isinstance(user_cluster_relations, dict):
        return False

    if ucr_id not in user_cluster_relations:
        return False

    # Home mode has no personal devices. Removing a leftover registry entry
    # must not revoke the account that supplies the anonymous counter.
    if config_entry.data.get(D_HOME_MODE, False):
        return True

    # Keep at least one relation in the entry; removing the last one would
    # leave an invalid cluster config entry.
    if len(user_cluster_relations) <= 1:
        _LOGGER.warning("Cannot remove last user relation")
        return False

    updated_relations = dict(user_cluster_relations)
    updated_relations.pop(ucr_id, None)
    hass.config_entries.async_update_entry(
        config_entry,
        data={
            **config_entry.data,
            D_RELATIONS_KEY: updated_relations,
        },
    )
    await hass.config_entries.async_reload(config_entry.entry_id)
    await asyncio.sleep(
        0.1
    )  # allow HA to process the reload before returning, thus avoiding race conditions

    _LOGGER.info("Removed user relation via device deletion")
    return True


def _remove_old_entity_entries(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
) -> None:
    """Remove only entries owned by this migration, never unrelated devices."""
    try:
        ent_reg = er.async_get(hass)
        dev_reg = dr.async_get(hass)
        for entity in list(ent_reg.entities.values()):
            if entity.config_entry_id == config_entry.entry_id:
                ent_reg.async_remove(entity.entity_id)
        for device in dr.async_entries_for_config_entry(dev_reg, config_entry.entry_id):
            if get_device_config_entry_ids(device) == (config_entry.entry_id,):
                dev_reg.async_remove_device(device.id)
    except Exception:  # noqa: BLE001 - registry errors may include private data
        _LOGGER.error("Failed to remove old registry entries")


def _migrate_to_v1_2_0(
    updated_data: dict,
    config_entry: ConfigEntry,
    hass: HomeAssistant,
) -> tuple[dict, int, int, bool]:
    """Migrate to v1.2.0: Add integration_version and create breaking changes issue."""
    _LOGGER.info("Migrating config entry to integration version 1.2.0")
    current_version = 1
    current_minor_version = 2
    migrated = False

    if D_INTEGRATION_VERSION not in updated_data:
        _LOGGER.info("Adding integration version to existing config entry")
        updated_data[D_INTEGRATION_VERSION] = (
            f"{VERSION}.{MINOR_VERSION}.{PATCH_VERSION}"
        )
        migrated = True

    ir.async_create_issue(
        hass,
        DOMAIN,
        f"breaking_changes_v1_2_0_{config_entry.entry_id}",
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="breaking_changes_v1_2_0",
        translation_placeholders={
            "cluster_name": config_entry.data.get(D_CLUSTER_NAME, "Unknown"),
        },
    )
    _remove_old_entity_entries(hass, config_entry)

    return updated_data, current_version, current_minor_version, migrated


def _migrate_to_v1_3_0(
    updated_data: dict,
) -> tuple[dict, int, int, bool]:
    """Migrate to v1.3.0: Add base_api_url parameter."""
    _LOGGER.info("Migrating config entry to integration version 1.3.0")
    current_version = 1
    current_minor_version = 3
    migrated = False

    if D_BASE_API_URL not in updated_data:
        _LOGGER.info("Adding base_url to existing config entry")
        updated_data[D_BASE_API_URL] = BASE_API_URL
        updated_data[D_INTEGRATION_VERSION] = (
            f"{VERSION}.{MINOR_VERSION}.{PATCH_VERSION}"
        )
        migrated = True

    return updated_data, current_version, current_minor_version, migrated


def _migrate_to_v1_4_0(
    updated_data: dict,
) -> tuple[dict, int, int, bool]:
    """Migrate to v1.4.0: Add use_webhooks parameter."""
    _LOGGER.info("Migrating config entry to integration version 1.4.0")
    current_version = 1
    current_minor_version = 4
    migrated = False

    if D_USE_WEBHOOKS not in updated_data:
        _LOGGER.info("Adding use_webhooks to existing config entry")
        updated_data[D_USE_WEBHOOKS] = False
        updated_data[D_INTEGRATION_VERSION] = (
            f"{VERSION}.{MINOR_VERSION}.{PATCH_VERSION}"
        )
        migrated = True

    return updated_data, current_version, current_minor_version, migrated


def _build_v2_user_cluster_relations(
    config_entry: ConfigEntry,
    accesskey: str,
    username: str,
) -> dict[str, dict]:
    """Build the v2.0.0 user_cluster_relations structure from a v1.x entry."""
    old_ucr_id: str = str(config_entry.data.get(D_UCR_ID, ""))
    return {
        old_ucr_id: {
            D_USERNAME: username,
            D_ACCESSKEY: accesskey,
        },
    }


def _finalize_v2_0_0_migration(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    cluster_data: dict,
    user_cluster_relations: dict[str, dict],
) -> tuple[dict, int, int, bool]:
    """Finalize the v2.0.0 migration and create the breaking changes issue."""
    updated_data = {
        **cluster_data,
        D_UPDATE_INTERVAL_ALARM: config_entry.data.get(D_UPDATE_INTERVAL_ALARM, 30),
        D_UPDATE_INTERVAL_DATA: config_entry.data.get(D_UPDATE_INTERVAL_DATA, 60),
        D_BASE_API_URL: config_entry.data.get(D_BASE_API_URL, BASE_API_URL),
        D_RELATIONS_KEY: user_cluster_relations,
    }
    current_version = 2
    current_minor_version = 0
    migrated = True
    ir.async_create_issue(
        hass,
        DOMAIN,
        f"breaking_changes_v2_0_0_{config_entry.entry_id}",
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="breaking_changes_v2_0_0",
        translation_placeholders={
            "cluster_name": config_entry.data.get(D_CLUSTER_NAME, "Unknown"),
        },
    )
    return updated_data, current_version, current_minor_version, migrated


def _migrate_to_v2_0_0_offline(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
) -> tuple[dict, int, int, bool]:
    """Migrate to v2.0.0 offline using the data already stored in the entry.

    This fallback is used when the Divera API cannot be reached during
    migration (e.g. temporary outage or maintenance at startup). The config
    structure is migrated with the stored accesskey so the integration keeps
    working; cluster metadata that requires API access is filled from the
    previous entry data.
    """
    _LOGGER.warning("Divera API unreachable, migrating offline")
    cluster_data: dict = {
        D_CLUSTER_ID: str(
            config_entry.data.get(D_CLUSTER_ID, config_entry.unique_id or "")
        ),
        D_CLUSTER_NAME: config_entry.data.get(D_CLUSTER_NAME, ""),
    }
    if not config_entry.data.get(D_CLUSTER_ID):
        cluster_data[PENDING_CLUSTER] = True
    user_cluster_relations = _build_v2_user_cluster_relations(
        config_entry,
        accesskey=config_entry.data.get("api_key", ""),
        username=config_entry.data.get(D_USERNAME, "unknown user"),
    )
    result = _finalize_v2_0_0_migration(
        hass, config_entry, cluster_data, user_cluster_relations
    )
    ir.async_create_issue(
        hass,
        DOMAIN,
        f"migration_offline_v2_0_0_{config_entry.entry_id}",
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="migration_offline_v2_0_0",
        translation_placeholders={
            "cluster_name": config_entry.data.get(D_CLUSTER_NAME, "Unknown"),
        },
    )
    return result


async def _migrate_to_v2_0_0(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    updated_data: dict,
) -> tuple[dict, int, int, bool] | None:
    """Migrate to v2.0.0: Restructure config to support multiple users per cluster.

    The migration first tries to validate the stored accesskey against the
    Divera API to enrich the migrated entry with current cluster data and all
    user relations of the cluster. If the API cannot be reached, the migration
    falls back to an offline migration using the stored data instead of
    leaving the integration unusable.

    Returns None if migration fails, otherwise returns (updated_data, current_version,
    current_minor_version, migrated).
    """
    _LOGGER.info("Migrating config entry to integration version 2.0.0")
    user_input = {
        D_ACCESSKEY: config_entry.data.get("api_key", ""),
    }
    base_api_url = config_entry.data.get(D_BASE_API_URL, BASE_API_URL)
    if not _valid_endpoint(hass, config_entry):
        return None
    config_api = DiveraAPIClient(hass, base_api_url)
    validation_errors, clusters = await config_api.request_access(user_input)
    if validation_errors:
        if validation_errors.get("base") == "cannot_connect":
            return _migrate_to_v2_0_0_offline(hass, config_entry)
        _LOGGER.error("API key validation failed during migration")
        ir.async_create_issue(
            hass,
            DOMAIN,
            f"migration_failed_v2_0_0_{config_entry.entry_id}",
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="migration_failed_v2_0_0",
            translation_placeholders={
                "cluster_name": config_entry.data.get(D_CLUSTER_NAME, "Unknown"),
            },
        )
        return None
    ucr_id: str = config_entry.data.get(D_UCR_ID, "")
    migrated_cluster: dict | None = next(
        (c for c in clusters.values() if c.get(D_RELATIONS_KEY, {}).get(ucr_id)),
        None,
    )
    if migrated_cluster is None:
        _LOGGER.error("No matching cluster found during migration")
        ir.async_create_issue(
            hass,
            DOMAIN,
            f"migration_failed_v2_0_0_{config_entry.entry_id}",
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="migration_failed_v2_0_0",
            translation_placeholders={
                "cluster_name": config_entry.data.get(D_CLUSTER_NAME, "Unknown"),
            },
        )
        return None
    raw_relations: dict = migrated_cluster.pop(D_RELATIONS_KEY, {})
    user_cluster_relations: dict[str, dict] = {}
    for raw_ucr_id, raw_relation_data in raw_relations.items():
        if not isinstance(raw_relation_data, dict):
            continue
        ucr_id = str(raw_ucr_id)
        relation_data = dict(raw_relation_data)
        relation_data.pop(D_BASE_API_URL, None)
        relation_data.pop(D_UPDATE_INTERVAL_DATA, None)
        relation_data.pop(D_UPDATE_INTERVAL_ALARM, None)
        relation_data.pop(D_UCR_ID, None)  # Remove redundant UCR_ID from relation data
        user_cluster_relations[ucr_id] = relation_data
    return _finalize_v2_0_0_migration(
        hass, config_entry, migrated_cluster, user_cluster_relations
    )


def _migrate_to_v2_3_0(updated_data: dict) -> tuple[dict, int, int, bool]:
    """Add optional calendar filter defaults for every existing user relation."""
    _LOGGER.info("Migrating config entry to integration version 2.3.0")
    relations = updated_data.get(D_RELATIONS_KEY, {})
    if isinstance(relations, dict):
        updated_data = {
            **updated_data,
            D_RELATIONS_KEY: {
                ucr_id: (
                    with_calendar_filter_defaults(relation)
                    if isinstance(relation, dict)
                    else relation
                )
                for ucr_id, relation in relations.items()
            },
        }
    else:
        _LOGGER.warning("Skipping calendar filter migration for invalid relations data")

    updated_data[D_INTEGRATION_VERSION] = f"{VERSION}.{MINOR_VERSION}.{PATCH_VERSION}"
    return updated_data, 2, 3, True


async def async_migrate_entry(hass: HomeAssistant, config_entry: ConfigEntry) -> bool:
    """Migrate old config_entry to the respective version.

    Note: config_entry.version and config_entry.minor_version are the CONFIG ENTRY
    SCHEMA version numbers. They must be explicitly set during migration to match
    the versions defined in ConfigFlow (VERSION and MINOR_VERSION).

    """

    updated_data: dict = {**config_entry.data}
    clear_registry_entries: bool = False
    migrated: bool = False

    current_version: int = config_entry.version
    current_minor_version: int = config_entry.minor_version
    current_patch_version: str = (
        config_entry.data.get(D_INTEGRATION_VERSION, "0.0.0").split(".")[2]
        or str(PATCH_VERSION)
        or "0"
    )

    _LOGGER.info(
        "Installed version: %s.%s.%s, new version: %s.%s.%s, starting migration",
        current_version,
        current_minor_version,
        current_patch_version,
        VERSION,
        MINOR_VERSION,
        PATCH_VERSION or 0,
    )

    # Apply migrations in order using helper functions
    # v1.2.0: Add integration_version parameter and create breaking changes issue
    if current_version == 1 and current_minor_version < 2:
        updated_data, current_version, current_minor_version, migrated = (
            _migrate_to_v1_2_0(updated_data, config_entry, hass)
        )

    # v1.3.0: Add base_url parameter
    if current_version == 1 and current_minor_version < 3:
        updated_data, current_version, current_minor_version, migrated = (
            _migrate_to_v1_3_0(updated_data)
        )

    # v1.4.0: Add use_webhooks parameter
    if current_version == 1 and current_minor_version < 4:
        updated_data, current_version, current_minor_version, migrated = (
            _migrate_to_v1_4_0(updated_data)
        )

    # v2.0.0: Breaking change - restructure config to support multiple users per cluster
    if current_version == 1 and current_minor_version < 5:
        migration_result = await _migrate_to_v2_0_0(hass, config_entry, updated_data)
        if migration_result is None:
            return False
        updated_data, current_version, current_minor_version, migrated = (
            migration_result
        )
        # to ensure all old entities are removed, as the config structure
        # changed significantly and old entities would not be cleaned up
        # properly due to missing UCR_ID in their unique_ids
        clear_registry_entries = True

    # v2.3.0: Add optional per-user calendar filter settings
    if current_version == 2 and current_minor_version < 3:
        updated_data, current_version, current_minor_version, migrated = (
            _migrate_to_v2_3_0(updated_data)
        )

    # Finalize migration by updating config entry version
    # if any migration step was performed
    if migrated or current_version != VERSION or current_minor_version != MINOR_VERSION:
        if clear_registry_entries:
            _LOGGER.info("Migration: clearing obsolete registry entries")
            _remove_old_entity_entries(hass, config_entry)
        # Align the entry's unique_id with the v2.0.0 config flow convention
        # (cluster_id instead of the v1.x ucr_id) to keep duplicate detection
        # consistent for migrated and freshly created entries.
        new_unique_id = str(updated_data.get(D_CLUSTER_ID, ""))
        if (
            clear_registry_entries
            and new_unique_id
            and config_entry.unique_id != new_unique_id
        ):
            _LOGGER.info("Migration: updating entry identity")
            hass.config_entries.async_update_entry(
                config_entry,
                data=updated_data,
                version=VERSION,
                minor_version=MINOR_VERSION,
                unique_id=new_unique_id,
            )
        else:
            hass.config_entries.async_update_entry(
                config_entry,
                data=updated_data,
                version=VERSION,
                minor_version=MINOR_VERSION,
            )

    _LOGGER.debug(
        "Migration complete, config_entry is now at version %s.%s.%s",
        current_version,
        current_minor_version,
        PATCH_VERSION,
    )

    return True
