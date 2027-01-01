"""Form schemas for DiveraControl config flow."""

from typing import Any

import voluptuous as vol
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.helpers.selector import (
    BooleanSelector,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .calendar_filters import (
    ADDRESSED_MODES,
    PARTICIPATION_VALUES,
    normalize_calendar_filter,
)
from .const import (
    BASE_API_URL,
    D_ACCESSKEY,
    D_BASE_API_URL,
    D_HOME_MODE,
    D_UPDATE_INTERVAL_ALARM,
    D_UPDATE_INTERVAL_DATA,
    D_USERNAME,
    UPDATE_INTERVAL_ALARM,
    UPDATE_INTERVAL_DATA,
)


def get_options_form_schema(defaults: dict[str, Any]) -> vol.Schema:
    """Settings shared by setup and the unit options dialog."""
    return vol.Schema(
        {
            vol.Required(
                D_UPDATE_INTERVAL_DATA,
                default=defaults.get(D_UPDATE_INTERVAL_DATA, UPDATE_INTERVAL_DATA),
            ): vol.All(vol.Coerce(int), vol.Range(min=5)),
            vol.Required(
                D_UPDATE_INTERVAL_ALARM,
                default=defaults.get(D_UPDATE_INTERVAL_ALARM, UPDATE_INTERVAL_ALARM),
            ): vol.All(vol.Coerce(int), vol.Range(min=5)),
            vol.Required(
                D_HOME_MODE, default=defaults.get(D_HOME_MODE, False)
            ): BooleanSelector(),
        }
    )


def _connection_schema(defaults: dict[str, Any]) -> vol.Schema:
    return get_options_form_schema(defaults).extend(
        {
            vol.Required(
                D_BASE_API_URL, default=defaults.get(D_BASE_API_URL, BASE_API_URL)
            ): str
        }
    )


def get_login_form_schema(defaults: dict[str, Any]) -> vol.Schema:
    """Use a fresh password field on every attempt."""
    return _connection_schema(defaults).extend(
        {
            vol.Required(
                CONF_USERNAME, default=defaults.get(CONF_USERNAME, "")
            ): TextSelector(
                TextSelectorConfig(type=TextSelectorType.EMAIL, autocomplete="username")
            ),
            vol.Required(CONF_PASSWORD): TextSelector(
                TextSelectorConfig(
                    type=TextSelectorType.PASSWORD, autocomplete="current-password"
                )
            ),
        }
    )


def replacement_key_schema() -> vol.Schema:
    """Never prefill a stored key in the form."""
    return vol.Schema(
        {
            vol.Required(D_ACCESSKEY): TextSelector(
                TextSelectorConfig(type=TextSelectorType.PASSWORD)
            )
        }
    )


def get_api_key_form_schema(defaults: dict[str, Any]) -> vol.Schema:
    """Set up a new unit using an API key."""
    return _connection_schema(defaults).extend(replacement_key_schema().schema)


def get_reconfigure_cluster_form_schema(
    current_ucrs: dict[str, dict[str, Any]],
) -> vol.Schema:
    """Get the reconfigure form schema.

    Args:
        current_ucrs: Dictionary of current user cluster relations.

    Returns:
        vol.Schema: The form schema for reconfiguration.

    """

    options: list[SelectOptionDict] = []
    for ucr_id, ucr in current_ucrs.items():
        username = str(ucr.get(D_USERNAME, "")).strip() or str(ucr_id)
        options.append({"value": str(ucr_id), "label": username})

    if not options:
        options = [{"value": "", "label": ""}]

    return vol.Schema(
        {
            vol.Required("ucr_id", default=options[0]["value"]): SelectSelector(
                SelectSelectorConfig(
                    options=options,
                    multiple=False,
                    mode=SelectSelectorMode.DROPDOWN,
                )
            ),
        }
    )


def get_multi_cluster_form_schema(units: dict[str, str]) -> vol.Schema:
    """Use stable unit IDs even when names are identical."""
    options: list[SelectOptionDict] = [
        {"value": uid, "label": f"{name} ({uid})"} for uid, name in units.items()
    ]
    return vol.Schema(
        {
            vol.Required("clusters"): SelectSelector(
                SelectSelectorConfig(options=options, multiple=False)
            )
        }
    )


def get_calendar_filter_form_schema(settings: object) -> vol.Schema:
    """Return a translated form for the selected user's calendar filters."""
    defaults = normalize_calendar_filter(settings)
    return vol.Schema(
        {
            vol.Required("addressed", default=defaults["addressed"]): SelectSelector(
                SelectSelectorConfig(
                    options=list(ADDRESSED_MODES),
                    translation_key="calendar_addressed_options",
                    mode=SelectSelectorMode.LIST,
                )
            ),
            vol.Required(
                "participation_enabled", default=defaults["participation_enabled"]
            ): BooleanSelector(),
            vol.Required(
                "participation",
                default=[str(code) for code in defaults["participation"]],
            ): SelectSelector(
                SelectSelectorConfig(
                    options=[str(code) for code in PARTICIPATION_VALUES],
                    translation_key="calendar_participation_options",
                    multiple=True,
                    mode=SelectSelectorMode.LIST,
                )
            ),
            vol.Required(
                "include_not_answerable", default=defaults["include_not_answerable"]
            ): BooleanSelector(),
        }
    )
