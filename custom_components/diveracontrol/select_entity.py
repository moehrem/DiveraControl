"""Support for Divera select entities."""

from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from .const import (
    D_CLUSTER,
    D_STATUS,
    D_VEHICLE,
    DOMAIN,
    I_AVAILABILITY,
    I_VEHICLE,
)
from .coordinator import DiveraCoordinator
from .divera_permissions import coordinator_permissions
from .entity import BaseDiveraEntity


class DiveraUserStatusSelect(BaseDiveraEntity, SelectEntity):
    """Select entity to set the user status."""

    def __init__(self, coordinator: DiveraCoordinator) -> None:
        """Initialize user status select entity."""
        super().__init__(coordinator)

        self._selected_status_id: str | None = None
        self.entity_id = f"select.{self.ucr_id}_user_status"
        self._attr_unique_id = f"{self.ucr_id}_user_status"
        self._attr_has_entity_name = True
        self._attr_icon = I_AVAILABILITY

    def _get_status_items(self) -> dict[str, dict[str, Any]]:
        """Get user status mapping from coordinator data."""
        statuses = self.coordinator.data.get(D_CLUSTER, {}).get(D_STATUS, {})
        return {str(key): value for key, value in statuses.items()}

    def _status_label(self, status_id: str) -> str:
        """Return the user-facing label for a status option."""
        statuses = self._get_status_items()
        name = str(statuses.get(status_id, {}).get("name", status_id))
        if any(
            uid != status_id and str(item.get("name", uid)) == name
            for uid, item in statuses.items()
        ):
            return f"{name} ({status_id})"
        return name

    def _option_to_status_id(self, option: str) -> str | None:
        """Map displayed select option back to status id."""
        matches = [
            uid for uid in self._get_status_items() if option == self._status_label(uid)
        ]
        return matches[0] if len(matches) == 1 else None

    def _current_status_id_from_user(self) -> str | None:
        """Get current status ID from user data using known field variants."""
        user_data = self.coordinator.data.get("status", {})
        status_id = user_data.get("status_id")
        if status_id is None:
            return None
        return str(status_id)

    def _get_device_id(self) -> str | None:
        """Resolve the Home Assistant device_id for this entity."""
        registry = er.async_get(self.hass)
        entity_entry = registry.async_get(self.entity_id)
        if entity_entry is None:
            return None
        return entity_entry.device_id

    def _writable_status_ids(self) -> list[str]:
        """Return the status ids the user may select."""
        permissions = coordinator_permissions(self.coordinator)
        return [
            status_id
            for status_id in self._get_status_items()
            if permissions.can_write_user_status(status_id)
        ]

    @callback
    def _handle_coordinator_update(self) -> None:
        """Drop the optimistic selection once Divera delivers fresh data."""
        self._selected_status_id = None
        super()._handle_coordinator_update()

    @property
    def options(self) -> list[str]:
        """Return available select options."""
        options = [self._status_label(uid) for uid in self._writable_status_ids()]
        # HA only displays current_option when it is present in options.
        # async_select_option independently verifies write access.
        current = self.current_option
        if current is not None and current not in options:
            options.append(current)
        return options

    @property
    def current_option(self) -> str | None:
        """Return currently selected option."""
        if self._selected_status_id is not None:
            return self._status_label(self._selected_status_id)

        current_id = self._current_status_id_from_user()
        if current_id is None:
            return None

        return self._status_label(current_id)

    async def async_select_option(self, option: str) -> None:
        """Select a user status and trigger the user status service."""
        status_id = self._option_to_status_id(option)
        if status_id is None:
            raise HomeAssistantError(f"Unknown user status option selected: {option}")
        if status_id not in self._writable_status_ids():
            raise HomeAssistantError(f"User status option not permitted: {option}")

        device_id = self._get_device_id()
        if not device_id:
            raise HomeAssistantError(
                "Could not resolve device_id for user status select"
            )

        await self.hass.services.async_call(
            DOMAIN,
            "post_user_status",
            {"device_id": device_id, "id": int(status_id)},
            blocking=True,
            context=self._context,
        )

        self._selected_status_id = status_id
        self.async_write_ha_state()


class DiveraVehicleStatusSelect(BaseDiveraEntity, SelectEntity):
    """Select entity to set the FMS status of a single vehicle.

    Provides dynamic, vehicle-specific selection of the FMS status in the
    GUI and allows two-way communication by pushing status changes back to
    Divera via the ``post_vehicle_status`` service.
    """

    def __init__(self, coordinator: DiveraCoordinator, vehicle_id: str) -> None:
        """Initialize vehicle status select entity."""
        super().__init__(coordinator)

        self.vehicle_id = vehicle_id

        # static entity attributes
        self._attr_has_entity_name = False
        self._attr_unique_id = f"{self.ucr_id}_vehicle_status_{self.vehicle_id}"
        self.entity_id = f"select.{self.ucr_id}_vehicle_status_{self.vehicle_id}"
        self._attr_icon = I_VEHICLE

    def _get_vehicle_data(self) -> dict[str, Any] | None:
        """Get vehicle data safely, return None if vehicle doesn't exist."""
        vehicle_items = self.coordinator.data.get(D_CLUSTER, {}).get(D_VEHICLE, {})
        return vehicle_items.get(self.vehicle_id)

    def _get_fms_status_items(self) -> dict[str, dict[str, Any]]:
        """Get FMS status items keyed by status id (fmsstatus_id)."""
        items = (
            self.coordinator.data.get(D_CLUSTER, {})
            .get("fms_status", {})
            .get("items", {})
        )
        return {str(item_id): item for item_id, item in items.items()}

    def _status_option(self, status_id: str) -> str:
        """Return the display option for a FMS status id."""
        item = self._get_fms_status_items().get(status_id)
        if item is None:
            return status_id
        return f"{item.get('number')} - {item.get('name')}"

    def _option_to_status_id(self, option: str) -> str | None:
        """Map a displayed option back to the FMS status id."""
        matches = [
            uid
            for uid in self._get_fms_status_items()
            if option == self._status_option(uid)
        ]
        return matches[0] if len(matches) == 1 else None

    def _get_device_id(self) -> str | None:
        """Resolve the Home Assistant device_id for this entity."""
        registry = er.async_get(self.hass)
        entity_entry = registry.async_get(self.entity_id)
        if entity_entry is None:
            return None
        return entity_entry.device_id

    @property
    def name(self) -> str:
        """Return name of the vehicle."""
        if vehicle_data := self._get_vehicle_data():
            _shortname = vehicle_data.get("shortname", "Unknown")
            _veh_name = vehicle_data.get("name", "Unknown")
            return f"{_shortname} / {_veh_name}"
        return "Unknown Vehicle"

    @property
    def available(self) -> bool:
        """Return availability of the vehicle."""
        return bool(super().available and self._get_vehicle_data() is not None)

    @property
    def options(self) -> list[str]:
        """Return the selectable FMS status options."""
        return [self._status_option(sid) for sid in self._get_fms_status_items()]

    @property
    def current_option(self) -> str | None:
        """Return the currently selected FMS status option."""
        if vehicle_data := self._get_vehicle_data():
            status_id = vehicle_data.get("fmsstatus_id")
            if status_id is None:
                return None
            return self._status_option(str(status_id))
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return extra state attributes of the vehicle."""
        if vehicle_data := self._get_vehicle_data():
            return {"vehicle_id": self.vehicle_id, **vehicle_data}
        return {}

    async def async_select_option(self, option: str) -> None:
        """Push a newly selected FMS status to Divera."""
        device_id = self._get_device_id()
        if not device_id:
            raise HomeAssistantError(
                "Could not resolve device_id for vehicle status select"
            )
        status_id_str = self._option_to_status_id(option)
        if status_id_str is None:
            raise HomeAssistantError(
                f"Unknown vehicle status option selected: {option}"
            )

        await self.hass.services.async_call(
            DOMAIN,
            "post_vehicle_status",
            {
                "device_id": device_id,
                "vehicle": self.vehicle_id,
                "status": int(status_id_str),
            },
            blocking=True,
            context=self._context,
        )
        self.async_write_ha_state()
