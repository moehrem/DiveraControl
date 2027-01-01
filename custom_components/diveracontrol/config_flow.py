"""Config flow for DiveraControl integration."""

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult
from homeassistant.core import callback

from .calendar_filters import with_calendar_filter_defaults
from .const import (
    BASE_API_URL,
    D_ACCESSKEY,
    D_BASE_API_URL,
    D_CLUSTER_ID,
    D_CLUSTER_NAME,
    D_HOME_MODE,
    D_RELATIONS_KEY,
    D_UCR_ID,
    D_USERNAME,
    DOMAIN,
    MINOR_VERSION,
    VERSION,
)
from .credentials import validate_replacement
from .divera_api import DiveraAPIClient, is_valid_base_url
from .options_flow import DiveraControlOptionsFlow
from .schemas import (
    get_api_key_form_schema,
    get_login_form_schema,
    get_multi_cluster_form_schema,
    replacement_key_schema,
)
from .utils import has_account_conflict

# Abort reasons
ABORT_REASON_NO_HUBS = "no_new_hubs_found"
ABORT_REASON_ALREADY_CONFIGURED = "already_configured"
ABORT_REASON_MERGE_SUCCESS = "merge_successful"
ABORT_REASON_UNKNOWN_STEP = "unknown_step"

STEP_USER = "user"
STEP_LOGIN = "login"
STEP_API_KEY = "accesskey"
STEP_MULTI_CLUSTER = "multi_cluster"


class DiveraControlConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the config flow for DiveraControl integration."""

    VERSION = VERSION
    MINOR_VERSION = MINOR_VERSION

    def __init__(self) -> None:
        """Initialize the config flow."""
        self.final_entry: dict[str, Any] | None = None
        self.possible_entries: dict[str, dict[str, Any]] = {}
        self.errors: dict[str, str] = {}
        self._reauth_user: str = ""

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> DiveraControlOptionsFlow:
        """Create the options flow for this config entry."""
        return DiveraControlOptionsFlow(config_entry)

    async def async_step_user(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Offer both supported credentials without requiring a failed login."""
        return self.async_show_menu(
            step_id=STEP_USER, menu_options=[STEP_LOGIN, STEP_API_KEY]
        )

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> ConfigFlowResult:
        """Renew a single relation, keeping every other user intact."""
        relations = entry_data.get(D_RELATIONS_KEY, {})
        default_id = next(iter(relations)) if len(relations) == 1 else ""
        self._reauth_user = str(entry_data.get(D_UCR_ID, default_id))
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Validate a replacement before updating the entry."""
        entry = self._get_reauth_entry()
        relations = entry.data.get(D_RELATIONS_KEY, {})
        uid = next((k for k in relations if str(k) == self._reauth_user), None)
        if uid is None:
            return self.async_abort(reason="unknown_step")
        errors = {}
        if user_input is not None:
            key = user_input[D_ACCESSKEY].strip()
            error = await validate_replacement(self.hass, entry, str(uid), key)
            if error is None:
                updated = {**relations, uid: {**relations[uid], D_ACCESSKEY: key}}
                return self.async_update_reload_and_abort(
                    entry, data_updates={D_RELATIONS_KEY: updated}
                )
            errors["base"] = error
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=replacement_key_schema(),
            description_placeholders={
                "username": str(relations[uid].get(D_USERNAME, uid))
            },
            errors=errors,
        )

    async def async_step_login(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Handle login with user credentials."""
        if user_input is None:
            return self._show_login_form()
        return await self._validate_user_data(user_input)

    async def async_step_accesskey(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Handle the API key input step."""
        if user_input is None:
            return self._show_api_key_form()
        return await self._validate_user_data(user_input)

    async def async_step_multi_cluster(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Handle the multi-cluster input step."""
        if user_input is None:
            return self._show_multi_cluster_form()

        self.final_entry = self.possible_entries.get(user_input["clusters"])
        if self.final_entry is None:
            return self.async_abort(reason=ABORT_REASON_UNKNOWN_STEP)
        return await self._upsert_cluster()

    def _show_form(
        self,
        step_id: str,
        schema: vol.Schema,
    ) -> ConfigFlowResult:
        """Generic method to show a form with errors."""
        return self.async_show_form(
            step_id=step_id,
            data_schema=schema,
            errors=self.errors,
        )

    def _show_login_form(
        self, defaults: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the login form with saved defaults."""
        if defaults is None:
            defaults = {}
        return self._show_form(
            STEP_LOGIN,
            get_login_form_schema(defaults),
        )

    def _show_api_key_form(
        self, defaults: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the API key form with saved defaults."""
        if defaults is None:
            defaults = {}
        return self._show_form(
            STEP_API_KEY,
            get_api_key_form_schema(defaults),
        )

    def _show_multi_cluster_form(self) -> ConfigFlowResult:
        """Show cluster picker when multiple clusters are available."""
        units = {
            uid: entry[D_CLUSTER_NAME] for uid, entry in self.possible_entries.items()
        }
        return self._show_form(STEP_MULTI_CLUSTER, get_multi_cluster_form_schema(units))

    async def _request_possible_entries(self, user_input: dict[str, Any]) -> None:
        """Call API for access validation and candidate clusters."""
        base_api_url = user_input.get(D_BASE_API_URL, BASE_API_URL)
        if not is_valid_base_url(base_api_url):
            self.errors = {"base": "invalid_url"}
            return
        config_flow_api = DiveraAPIClient(self.hass, base_api_url)
        self.errors, self.possible_entries = await config_flow_api.request_access(
            user_input
        )

    def _resolve_cluster_selection(self) -> ConfigFlowResult | None:
        """Resolve cluster selection or show picker when needed."""
        if len(self.possible_entries) > 1:
            return self._show_multi_cluster_form()

        if self.possible_entries:
            selected_cluster = next(iter(self.possible_entries))
            self.final_entry = self.possible_entries.get(selected_cluster)

        return None

    async def _validate_user_data(
        self,
        user_input: dict[str, Any],
    ) -> ConfigFlowResult:
        """Validate user input and decide next steps."""
        self.errors.clear()
        await self._request_possible_entries(user_input)

        if self.errors:
            if (
                D_ACCESSKEY in user_input
                or self.errors.get("base") == "invalid_credentials"
            ):
                return self._show_api_key_form(user_input)
            return self._show_login_form(user_input)

        for candidate in self.possible_entries.values():
            candidate[D_HOME_MODE] = user_input.get(D_HOME_MODE, False)

        self._handle_duplicates()

        cluster_step = self._resolve_cluster_selection()
        if cluster_step is not None:
            return cluster_step

        return await self._upsert_cluster()

    def _get_existing_ucr_ids(self, entry: ConfigEntry) -> set[str]:
        """Extract all UCR IDs from an existing config entry.

        Args:
            entry: The config entry to extract UCR IDs from.

        Returns:
            Set[str]: A set of UCR IDs found in the entry's relations.
                   Returns an empty set if no valid relations are found.
        """
        if not entry.data:
            return set()

        existing_relations = entry.data.get(D_RELATIONS_KEY)
        if not isinstance(existing_relations, dict):
            return set()

        return {str(ucr_id) for ucr_id in existing_relations}

    def _find_duplicate_ucr_ids(
        self, new_relations: dict[str, Any], existing_ucr_ids: set[str]
    ) -> set[str]:
        """Find duplicate UCR IDs in new_relations that already exist."""
        return {
            str(ucr_id) for ucr_id in new_relations if str(ucr_id) in existing_ucr_ids
        }

    def _handle_duplicates(self) -> None:
        """Remove duplicate user relations from possible_entries.

        This method checks for existing user relations in configured clusters
        and removes duplicates from the current possible_entries. Empty clusters
        are removed entirely.
        """
        clusters_to_remove: list[str] = []

        for cluster_id, cluster_data in self.possible_entries.items():
            new_relations = cluster_data.get(D_RELATIONS_KEY, {})
            existing_entry = self._find_existing_cluster_entry(cluster_id)

            if not existing_entry:
                continue

            existing_ucr_ids = self._get_existing_ucr_ids(existing_entry)
            if not existing_ucr_ids:
                continue

            # Find duplicate UCR IDs
            duplicate_ucr_ids = self._find_duplicate_ucr_ids(
                new_relations, existing_ucr_ids
            )

            if duplicate_ucr_ids:
                # Remove duplicates using dict comprehension
                cluster_data[D_RELATIONS_KEY] = {
                    ucr_id: relation_data
                    for ucr_id, relation_data in new_relations.items()
                    if str(ucr_id) not in duplicate_ucr_ids
                }

            # Mark empty clusters for removal
            if not cluster_data.get(D_RELATIONS_KEY):
                clusters_to_remove.append(cluster_id)

        # Remove empty clusters
        for cluster_id in clusters_to_remove:
            self.possible_entries.pop(cluster_id, None)

    def _find_existing_cluster_entry(self, cluster_id: str) -> ConfigEntry | None:
        """Return existing config entry for a cluster id, if configured.

        Args:
            cluster_id: The cluster ID to search for.

        Returns:
            Optional[ConfigEntry]: The existing config entry if found, None otherwise.
        """
        if not cluster_id:
            return None

        cluster_id_str = str(cluster_id)
        return next(
            (
                entry
                for entry in self._async_current_entries()
                if str(entry.data.get(D_CLUSTER_ID, "")) == cluster_id_str
            ),
            None,
        )

    async def _upsert_cluster(self) -> ConfigFlowResult:
        """Create a new cluster entry or merge missing user relations.

        This method handles both creating new cluster entries and updating
        existing ones by merging new user relations. It ensures no duplicates
        are created and handles edge cases like empty relations.

        Returns:
            ConfigFlowResult: Aborts with a reason or creates/updates an entry.
        """
        if self.final_entry is None:
            return self.async_abort(reason=ABORT_REASON_NO_HUBS)

        selected_cluster_id = str(self.final_entry.get(D_CLUSTER_ID, ""))
        if not selected_cluster_id:
            return self.async_abort(reason=ABORT_REASON_NO_HUBS)

        existing_config_entry = self._find_existing_cluster_entry(selected_cluster_id)
        raw_relations = self.final_entry.get(D_RELATIONS_KEY, {})
        if not isinstance(raw_relations, dict):
            return self.async_abort(reason=ABORT_REASON_UNKNOWN_STEP)

        # Only incoming users receive defaults; existing users are never rewritten.
        new_relations = {
            str(ucr_id): with_calendar_filter_defaults(relation_data)
            for ucr_id, relation_data in raw_relations.items()
            if isinstance(relation_data, dict)
        }

        if has_account_conflict(
            self.hass,
            new_relations,
            existing_config_entry.entry_id if existing_config_entry else None,
        ):
            return self.async_abort(reason="account_conflict")

        # Case 1: Create new cluster entry
        if existing_config_entry is None:
            if not new_relations:
                return self.async_abort(reason=ABORT_REASON_NO_HUBS)
            self.final_entry = {
                **self.final_entry,
                D_RELATIONS_KEY: new_relations,
            }
            return await self._create_cluster()

        # A merge must never send a new credential to a different API or
        # silently broaden the data exposed for a home-mode user.
        current = existing_config_entry.data
        current_url = current.get(D_BASE_API_URL, BASE_API_URL)
        new_url = self.final_entry.get(D_BASE_API_URL, BASE_API_URL)
        if (
            not is_valid_base_url(current_url)
            or current_url.rstrip("/") != new_url.rstrip("/")
            or current.get(D_HOME_MODE, False)
            != self.final_entry.get(D_HOME_MODE, False)
        ):
            return self.async_abort(reason="settings_mismatch")

        # Case 2: No new relations to add
        if not new_relations:
            return self.async_abort(reason=ABORT_REASON_ALREADY_CONFIGURED)

        # Case 3: Merge new relations with existing ones
        existing_relations = existing_config_entry.data.get(D_RELATIONS_KEY, {})
        if not isinstance(existing_relations, dict):
            return self.async_abort(reason=ABORT_REASON_UNKNOWN_STEP)

        # Preserve existing relations, including their filter settings.
        merged_relations = {**existing_relations}
        existing_ucr_ids = self._get_existing_ucr_ids(existing_config_entry)
        added_relations = 0

        for ucr_id, relation_data in new_relations.items():
            if ucr_id not in existing_ucr_ids:
                merged_relations[ucr_id] = relation_data
                added_relations += 1

        # No new relations were added
        if added_relations == 0:
            return self.async_abort(reason=ABORT_REASON_ALREADY_CONFIGURED)

        # Update the config entry with merged relations
        self.hass.config_entries.async_update_entry(
            existing_config_entry,
            data={
                **existing_config_entry.data,
                D_RELATIONS_KEY: merged_relations,
            },
        )

        self.hass.config_entries.async_schedule_reload(existing_config_entry.entry_id)
        return self.async_abort(reason=ABORT_REASON_MERGE_SUCCESS)

    async def _create_cluster(self) -> ConfigFlowResult:
        """Process device creation."""
        if self.final_entry is None:
            return self.async_abort(reason="no_new_hubs_found")

        selected_cluster_id = self.final_entry.get(D_CLUSTER_ID)
        await self.async_set_unique_id(selected_cluster_id)

        return self.async_create_entry(
            title=self.final_entry[D_CLUSTER_NAME],
            data=self.final_entry,
        )
