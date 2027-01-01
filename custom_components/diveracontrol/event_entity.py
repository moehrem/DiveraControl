"""Support for Divera event entities."""

from typing import Any

from homeassistant.components.event import EventEntity

from .const import (
    D_ALARM,
    I_CLOSED_ALARM,
    I_OPEN_ALARM,
    I_OPEN_ALARM_NOPRIO,
)
from .coordinator import DiveraCoordinator
from .entity import BaseDiveraEntity


class DiveraAlarmEvent(BaseDiveraEntity, EventEntity):
    """Event entity to represent a single alarm."""

    _attr_event_types = ["opened", "updated", "closed"]  # noqa: RUF012

    _attr_translation_key = "alarm"

    _fired_initial_event: bool = False
    _fired_closed_event: bool = False

    def __init__(self, coordinator: DiveraCoordinator, alarm_id: str) -> None:
        """Init class DiveraAlarmEvent."""
        super().__init__(coordinator)

        self.alarm_id = alarm_id

        # static entity attributes
        self._attr_has_entity_name = False
        self._attr_unique_id = f"{self.ucr_id}_alarm_{self.alarm_id}"
        self.entity_id = f"event.{self.ucr_id}_alarm_{self.alarm_id}"

    def _get_alarm_data(self) -> dict[str, Any] | None:
        """Get alarm data safely, return None if alarm doesn't exist."""
        alarm_items = self.coordinator.data.get(D_ALARM, {}).get("items", {})
        return alarm_items.get(self.alarm_id)

    @property
    def name(self) -> str:
        """Return name of the alarm (the alarm title)."""
        if alarm_data := self._get_alarm_data():
            return str(alarm_data.get("title", "Unknown"))
        return "Unknown Alarm"

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        return bool(super().available and self._get_alarm_data() is not None)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the extra state attributes of the alarm."""
        if alarm_data := self._get_alarm_data():
            return {"alarm_id": self.alarm_id, **alarm_data}
        return {}

    @property
    def icon(self) -> str:
        """Return the icon of the alarm."""
        if alarm_data := self._get_alarm_data():
            _closed = alarm_data.get("closed", False)
            _priority = alarm_data.get("priority", False)
            return (
                I_CLOSED_ALARM
                if _closed
                else I_OPEN_ALARM if _priority else I_OPEN_ALARM_NOPRIO
            )
        return I_OPEN_ALARM_NOPRIO

    async def async_added_to_hass(self) -> None:
        """Restore existing alarms without reporting a closed alarm as opened."""
        await super().async_added_to_hass()
        alarm_data = self._get_alarm_data()
        if alarm_data is None:
            return
        self._fired_initial_event = True
        self._fired_closed_event = bool(alarm_data.get("closed"))
        last_state = await self.async_get_last_state()
        # An unavailable state may have no attributes. HA restores the event
        # type separately even when the previous timestamp is unavailable.
        event_data = await self.async_get_last_event_data()
        prior = event_data.last_event_type if event_data else None
        if prior is None and last_state is not None:
            prior = last_state.attributes.get("event_type")
        if (last_state is None and prior is None) or (
            prior in ("opened", "updated", "closed")
            and (prior == "closed") != self._fired_closed_event
        ):
            self._trigger_event(
                "closed" if self._fired_closed_event else "opened", alarm_data
            )

    def _handle_coordinator_update(self) -> None:
        """Track closure and reopening exactly once per transition."""
        alarm_data = self._get_alarm_data()
        if alarm_data is not None and self.coordinator.last_update_success:
            closed = bool(alarm_data.get("closed"))
            if not self._fired_initial_event or self._fired_closed_event != closed:
                self._trigger_event("closed" if closed else "opened", alarm_data)
                self._fired_initial_event = True
                self._fired_closed_event = closed
        super()._handle_coordinator_update()
