"""Definition of Home Assistant Sensors for the DiveraControl integration."""

from collections.abc import Callable

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import D_ALARM, D_HOME_MODE, D_OPEN_ALARMS, I_COUNTER_ACTIVE_ALARMS
from .coordinator import DiveraCoordinator
from .sensor_entity import (
    DiveraAvailabilitySensorManager,
    DiveraLastAlarmSensor,
    DiveraOpenAlarmsSensor,
    DiveraUnitSensor,
    DiveraUserSensor,
    DiveraUserStatusSensorManager,
    DiveraVehicleStatusSensorManager,
)
from .utils import get_cluster_coordinators_ucrs_from_config_hass


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: Callable,
) -> None:
    """Set up the Divera sensors."""

    _, coordinators, relations = get_cluster_coordinators_ucrs_from_config_hass(
        config_entry.data, hass
    )
    ucrs: list[DiveraCoordinator] = list(coordinators.values())

    if config_entry.data.get(D_HOME_MODE, False):
        async_add_entities(
            [
                DiveraHomeAlarmSensor(coordinators[uid], index)
                for index, uid in enumerate(relations, 1)
                if uid in coordinators
            ]
        )
        return

    for ucr in ucrs:
        # Create manager helpers that handle dynamic sensors
        availability_manager = DiveraAvailabilitySensorManager(ucr, async_add_entities)
        vehicle_status_sensor_manager = DiveraVehicleStatusSensorManager(
            ucr, async_add_entities
        )
        user_status_sensor_manager = DiveraUserStatusSensorManager(
            ucr, async_add_entities
        )

        # Start managers (they register listeners and create dynamic entities)
        availability_manager.start()
        vehicle_status_sensor_manager.start()
        user_status_sensor_manager.start()

        # Ensure managers are stopped when the config entry is unloaded
        config_entry.async_on_unload(availability_manager.stop)
        config_entry.async_on_unload(vehicle_status_sensor_manager.stop)
        config_entry.async_on_unload(user_status_sensor_manager.stop)

        static_sensors = [
            DiveraOpenAlarmsSensor(ucr),
            DiveraLastAlarmSensor(ucr),
            DiveraUnitSensor(ucr),
            DiveraUserSensor(ucr),
        ]
        async_add_entities(static_sensors)


class DiveraHomeAlarmSensor(CoordinatorEntity[DiveraCoordinator], SensorEntity):
    """Expose just an alarm count, without a personal device or attributes."""

    _attr_has_entity_name = True
    _attr_translation_key = "home_open_alarms"
    _attr_icon = I_COUNTER_ACTIVE_ALARMS

    def __init__(self, coordinator: DiveraCoordinator, index: int) -> None:
        super().__init__(coordinator)
        self._attr_translation_placeholders = {"index": str(index)}
        self._attr_unique_id = f"{coordinator.ucr_id}_home_open_alarms"

    @property
    def native_value(self) -> int | None:
        """Unavailable coordinators must never imply an all-clear."""
        if not self.coordinator.data:
            return None
        return self.coordinator.data[D_ALARM][D_OPEN_ALARMS]
