"""Service data normalizers for handling inconsistent frontend formats.

This is needed as different action calls from frontend, developer tools or automations
may send data
with different format. This is to ensure a consistent format for further processing.

"""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any

import voluptuous as vol
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util.dt import parse_datetime

from .const import DOMAIN
from .utils import get_device_config_entry_ids


class FieldNormalizer(ABC):
    """Base class for field normalization."""

    def __init__(self, field_name: str) -> None:
        """Initialize normalizer.

        Args:
            field_name: Name of the field to normalize

        """
        self.field_name = field_name

    @abstractmethod
    def normalize(self, value: Any) -> Any:
        """Normalize the field value.

        Args:
            value: Raw value from service call

        Returns:
            Normalized value

        Raises:
            ServiceValidationError: If value cannot be normalized

        """


class DeviceIdNormalizer(FieldNormalizer):
    """Normalize device_id to single string."""

    def normalize(self, value: str | list[str] | None) -> str:
        """Normalize device_id to single string.

        Args:
            value: Device ID as string, list, or None

        Returns:
            Single device ID string

        Raises:
            ServiceValidationError: If invalid format

        """
        if not value:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="no_device_id",
            )

        # Normalize to string
        if isinstance(value, list):
            if len(value) != 1:
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="service_wrong_devices_count",
                    translation_placeholders={"num_devices": str(len(value))},
                )
            return value[0]

        # else: value = str
        if isinstance(value, str):
            return value

        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_field_type",
            translation_placeholders={
                "field": self.field_name,
                "expected_type": "string or list",
                "type": type(value).__name__,
            },
        )


class IntListNormalizer(FieldNormalizer):
    """Normalize comma-separated strings or lists to list of integers."""

    def normalize(self, value: str | list[int | str] | None) -> list[int]:
        """Normalize to list of integers.

        Args:
            value: String, list, or None

        Returns:
            List of integers

        Raises:
            ServiceValidationError: If invalid format

        """
        if not value:
            return []

        # Already a list
        if isinstance(value, list):
            try:
                return [int(item) for item in value]
            except (ValueError, TypeError) as err:
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="invalid_id_list_format",
                    translation_placeholders={"field": self.field_name},
                ) from err

        # Comma-separated string
        if isinstance(value, str):
            if "," in value:
                try:
                    return [int(s.strip()) for s in value.split(",") if s.strip()]
                except ValueError as err:
                    raise ServiceValidationError(
                        translation_domain=DOMAIN,
                        translation_key="invalid_id_format",
                        translation_placeholders={"field": self.field_name},
                    ) from err
            else:
                try:
                    return [int(value.strip())]
                except ValueError as err:
                    raise ServiceValidationError(
                        translation_domain=DOMAIN,
                        translation_key="invalid_id_format",
                        translation_placeholders={"field": self.field_name},
                    ) from err

        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_field_type",
            translation_placeholders={
                "field": self.field_name,
                "expected_type": "list or comma-separated string",
                "type": type(value).__name__,
            },
        )


class CrewIDNormalizer(FieldNormalizer):
    """Normalize crew IDs from a list of strings or integers."""

    def normalize(self, value: str | list[str | int] | None) -> list[dict[str, int]]:
        """Extract crew IDs from entity IDs or direct crew IDs.

        Args:
            value: Entity ID(s) or crew ID(s)

        Returns:
            List of crew IDs as integers

        Raises:
            ServiceValidationError: If invalid format

        """
        if not value:
            return []

        crew_ids: list[dict[str, int]] = []

        # Normalize to list
        value_list = [value] if isinstance(value, str) else value

        for item in value_list:
            if isinstance(item, int):
                crew_ids.append({"id": item})
                continue

            if isinstance(item, str):
                item_str = item.strip()
                if not item_str:
                    continue

                try:
                    # Handle comma-separated strings
                    if "," in item_str:
                        for sub_item in item_str.split(","):
                            sub_item = sub_item.strip()
                            if sub_item:
                                crew_ids.append({"id": int(sub_item)})
                    else:
                        crew_ids.append({"id": int(item_str)})
                except ValueError as err:
                    raise ServiceValidationError(
                        translation_domain=DOMAIN,
                        translation_key="invalid_crew_id_format",
                        translation_placeholders={"crew_id": item_str},
                    ) from err

        return crew_ids


class StrListNormalizer(FieldNormalizer):
    """Normalize comma-separated strings or lists to list of strings."""

    def normalize(self, value: str | list[str] | None) -> list[str]:
        """Normalize to list of strings.

        Args:
            value: String, list, or None

        Returns:
            List of strings

        Raises:
            ServiceValidationError: If invalid format

        """
        if not value:
            return []

        # Already a list
        if isinstance(value, list):
            return [str(item) for item in value]

        # Comma-separated string
        if isinstance(value, str):
            return [s.strip() for s in value.split(",") if s.strip()]

        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_field_type",
            translation_placeholders={
                "field": self.field_name,
                "expected_type": "list or comma-separated string",
                "type": type(value).__name__,
            },
        )


class IntNormalizer(FieldNormalizer):
    """Normalize a value to an integer."""

    def normalize(self, value: str | float | None) -> int | None:
        """Normalize to an integer.

        Args:
            value: String, int, or None

        Returns:
            Integer value or None

        Raises:
            ServiceValidationError: If invalid format

        """
        if value is None or value == "":
            return None

        if isinstance(value, int) and not isinstance(value, bool):
            return value
        if isinstance(value, float) and value.is_integer():
            return int(value)

        if isinstance(value, str):
            try:
                return int(value.strip())
            except ValueError as err:
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="invalid_id_format",
                    translation_placeholders={"field": self.field_name},
                ) from err

        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_field_type",
            translation_placeholders={
                "field": self.field_name,
                "expected_type": "integer or string",
                "type": type(value).__name__,
            },
        )


class BooleanNormalizer(FieldNormalizer):
    """Use HA boolean conventions without accepting arbitrary nonzero numbers."""

    def normalize(self, value: Any) -> bool | None:
        """Leave omitted optional fields out of the resulting payload."""
        if value is None:
            return None
        try:
            if not isinstance(value, (str, bool)) and value not in (0, 1):
                raise vol.Invalid("Invalid flag")
            return cv.boolean(value)
        except vol.Invalid:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_boolean",
                translation_placeholders={"field": self.field_name},
            ) from None


class TargetIdNormalizer(FieldNormalizer):
    """Resolve numeric targets or registered entities of the selected account."""

    def normalize(
        self,
        value: Any,
        *,
        hass: HomeAssistant | None = None,
        device_id: str | None = None,
    ) -> list[int]:
        """Accept a scalar, CSV or list, preserving the order of distinct IDs."""
        if value is None or value == "":
            return []
        values = value if isinstance(value, list) else [value]
        ids: dict[int, None] = {}
        for item in values:
            for part in str(item).split(","):
                target = part.strip()
                if target.isascii() and target.isdecimal():
                    ids[int(target)] = None
                    continue
                if hass and device_id:
                    resolved = self._from_registry(hass, device_id, target)
                    if resolved is not None:
                        ids[resolved] = None
                        continue
                key = "alarm_id" if self.field_name == "alarm_id" else "vehicle_id"
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key=f"invalid_{key}_format",
                )
        return list(ids)

    def _from_registry(
        self, hass: HomeAssistant, device_id: str, target: str
    ) -> int | None:
        """Never derive a write target from a display name or entity_id suffix."""
        entity = er.async_get(hass).async_get(target)
        device = dr.async_get(hass).async_get(device_id)
        if (
            not entity
            or not device
            or entity.platform != DOMAIN
            or entity.device_id != device_id
            or entity.config_entry_id not in get_device_config_entry_ids(device)
        ):
            return None
        alarm = self.field_name == "alarm_id"
        if entity.domain not in ({"event"} if alarm else {"sensor", "select"}):
            return None
        marker = "_alarm_" if alarm else "_vehicle_status_"
        ucr, _, raw_id = entity.unique_id.rpartition(marker)
        if (
            (DOMAIN, ucr) in device.identifiers
            and raw_id.isascii()
            and raw_id.isdecimal()
        ):
            return int(raw_id)
        return None


class DateTimeNormalizer(FieldNormalizer):
    """Normalize datetime strings to Unix timestamps."""

    def normalize(self, value: str | int | datetime | None) -> int | None:
        """Convert datetime to Unix timestamp.

        Args:
            value: Datetime as string, int timestamp, datetime object, or None

        Returns:
            Unix timestamp as integer or None

        Raises:
            ServiceValidationError: If invalid format

        """
        if not value:
            return None

        # Already a timestamp
        if isinstance(value, int):
            return value

        # Datetime object
        if isinstance(value, datetime):
            return int(value.timestamp())

        # Parse string
        if isinstance(value, str):
            try:
                # Check if it's already a Unix timestamp string
                if value.isdigit():
                    return int(value)

                # Parse ISO format or other datetime formats
                dt_obj = parse_datetime(value)
                if dt_obj is None:
                    raise ServiceValidationError(
                        translation_domain=DOMAIN,
                        translation_key="invalid_datetime_format",
                        translation_placeholders={"field": self.field_name},
                    )
                return int(dt_obj.timestamp())

            except (ValueError, TypeError, AttributeError) as err:
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="invalid_datetime_format",
                    translation_placeholders={"field": self.field_name},
                ) from err

        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_datetime_type",
            translation_placeholders={
                "field": self.field_name,
                "type": type(value).__name__,
            },
        )


_BOOLEAN_FIELDS = (
    "alarm_skip",
    "archive",
    "closed",
    "destination",
    "message_channel",
    "newssurvey_custom_answers",
    "newssurvey_multiple_answers",
    "newssurvey_response_until",
    "notification_filter_access",
    "notification_filter_status",
    "notification_filter_vehicle",
    "priority",
    "private_mode",
    "send_call",
    "send_mail",
    "send_pager",
    "send_push",
    "send_sms",
    "status_skip_geofence",
    "status_skip_statusplan",
    "survey",
    "use_last_alarm",
)


class ServiceDataNormalizer:
    """Centralized service call data normalization."""

    def __init__(self) -> None:
        """Initialize normalizer with field-specific normalizers."""
        self._normalizers: dict[str, FieldNormalizer] = {
            "device_id": DeviceIdNormalizer("device_id"),
            **{name: BooleanNormalizer(name) for name in _BOOLEAN_FIELDS},
            # Integer list fields
            "group": IntListNormalizer("group"),
            "user_cluster_relation": IntListNormalizer("user_cluster_relation"),
            "vehicle": TargetIdNormalizer("vehicle"),
            "crew": IntListNormalizer("crew"),
            "answers": IntListNormalizer("answers"),
            "sorting": IntListNormalizer("sorting"),
            # integer fields
            "status": IntNormalizer("status"),
            "id": IntNormalizer("id"),
            # Special fields
            "vehicle_id": TargetIdNormalizer("vehicle_id"),
            "alarm_id": TargetIdNormalizer("alarm_id"),
            # Datetime fields
            "ts_archive": DateTimeNormalizer("ts_archive"),
            "ts_publish": DateTimeNormalizer("ts_publish"),
            "newssurvey_ts_response": DateTimeNormalizer("newssurvey_ts_response"),
        }

    def normalize(
        self,
        data: dict[str, Any],
        *,
        alarm_filter: bool = False,
        hass: HomeAssistant | None = None,
    ) -> dict[str, Any]:
        """Normalize all fields in service call data.

        Args:
            data: Raw service call data

        Returns:
            Normalized data dictionary

        Raises:
            ServiceValidationError: If required fields missing or invalid format

        """
        normalized = data.copy()

        # Validate device_id is present (required for all services)
        if "device_id" not in normalized or not normalized["device_id"]:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="no_device_id",
            )

        # Apply field-specific normalizers
        for field_name, normalizer in self._normalizers.items():
            if field_name in normalized:
                if isinstance(normalizer, TargetIdNormalizer):
                    normalized[field_name] = normalizer.normalize(
                        normalized[field_name],
                        hass=hass,
                        device_id=normalized["device_id"],
                    )
                elif field_name == "status" and alarm_filter:
                    value = normalized[field_name]
                    normalized[field_name] = IntListNormalizer(field_name).normalize(
                        [value] if isinstance(value, int) else value
                    )
                else:
                    normalized[field_name] = normalizer.normalize(
                        normalized[field_name]
                    )

        return normalized


# Module-level instance for convenience
_normalizer = ServiceDataNormalizer()


def normalize_service_call_data(
    data: dict[str, Any],
    *,
    alarm_filter: bool = False,
    hass: HomeAssistant | None = None,
) -> dict[str, Any]:
    """Normalize service call data from various sources.

    This is needed as device_actions, frontend actions and developer tools have
    different formats.

    Handles inconsistencies between:
    - Developer Tools (lists for targets)
    - Device Actions (strings for targets)
    - Different formats for ID lists

    Args:
        data: Raw service call data

    Returns:
        Normalized data dictionary with consistent types

    Raises:
        ServiceValidationError: If data format is invalid

    """
    return _normalizer.normalize(data, alarm_filter=alarm_filter, hass=hass)
