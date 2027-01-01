"""Communication with Divera 24/7 API.

This module provides a Python client for interacting with the Divera 24/7 API.

The module implements:
- Base API client with shared request handling and error management
- Config flow helpers for cluster discovery and validation
- Runtime API operations with permission checking
- Comprehensive type hints and validation
"""

import asyncio
import logging
from collections.abc import Mapping
from enum import Enum
from typing import Any, Literal, TypeAlias, TypedDict
from urllib.parse import urlencode

from aiohttp import (
    ClientConnectionResetError,
    ClientConnectorCertificateError,
    ClientConnectorDNSError,
    ClientConnectorError,
    ClientError,
    ClientHandlerType,
    ClientOSError,
    ClientRequest,
    ClientResponse,
    ClientResponseError,
    ClientSession,
    ClientSSLError,
    ClientTimeout,
    DummyCookieJar,
    ServerDisconnectedError,
    ServerTimeoutError,
)
from homeassistant.const import EVENT_HOMEASSISTANT_CLOSE
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    ConfigEntryNotReady,
    HomeAssistantError,
)
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.singleton import singleton
from yarl import URL

from .const import (
    API_ACCESS_KEY,
    API_ALARM,
    API_AUTH_LOGIN,
    API_MESSAGES,
    API_NEWS,
    API_PULL_ALL,
    API_USER_STATUS,
    API_USING_VEHICLE_CREW,
    API_USING_VEHICLE_PROP,
    API_USING_VEHICLE_SET_SINGLE,
    BASE_API_V2_URL,
    D_ACCESSKEY,
    D_BASE_API_URL,
    D_CLUSTER_ID,
    D_CLUSTER_NAME,
    D_DATA,
    D_NAME,
    D_RELATIONS_KEY,
    D_UCR,
    D_UCR_ACTIVE,
    D_UPDATE_INTERVAL_ALARM,
    D_UPDATE_INTERVAL_DATA,
    D_USER,
    D_USERNAME,
    DOMAIN,
    PERM_ALARM,
    PERM_MESSAGES,
    PERM_NEWS,
    UPDATE_INTERVAL_ALARM,
    UPDATE_INTERVAL_DATA,
)
from .divera_permissions import DiveraPermissions

_LOGGER = logging.getLogger(__name__)


# ========== Type Definitions ==========


DiveraAPIResponse: TypeAlias = dict[str, Any]  # pylint: disable=invalid-name
"""Type alias for Divera API responses."""


ClusterEntry: TypeAlias = dict[str, Any]
"""Type alias for a cluster entry in config flow."""


class AuthPayload(TypedDict):
    """TypedDict for authentication login payload."""

    Login: dict[str, str]


class ConfigFlowErrorCode(str, Enum):
    """Enum for config flow error codes."""

    INVALID_CREDENTIALS = "invalid_credentials"
    CANNOT_CONNECT = "cannot_connect"
    NO_DATA = "no_data"
    UNKNOWN = "unknown"
    NO_CLUSTERS_FOUND = "no_clusters_found"
    INVALID_CLUSTER_STRUCTURE = "invalid_cluster_structure"
    MISSING_CLUSTER_FIELDS = "missing_cluster_fields"
    INVALID_RELATION_STRUCTURE = "invalid_relation_structure"
    MISSING_RELATION_FIELDS = "missing_relation_fields"
    INVALID_ACCESSKEY_TYPE = "invalid_accesskey_type"
    INVALID_USERNAME_TYPE = "invalid_username_type"
    EMPTY_RELATIONS = "empty_relations"
    INVALID_ACCESSKEY = "invalid_accesskey"


# ========== Base API Client ==========


def is_valid_base_url(value: str) -> bool:
    """Accept an HTTPS server, optionally with an installation path and port."""
    if not isinstance(value, str) or any(
        c.isspace() or not c.isprintable() or c in "\\?#" for c in value
    ):
        return False
    try:
        url = URL(value)
        return bool(
            value.lower().startswith("https://")
            and url.host
            and url.port
            and url.raw_user is None
            and url.raw_password is None
        )
    except ValueError:
        return False


async def _prevent_write_retry(
    request: ClientRequest, handler: ClientHandlerType
) -> ClientResponse:
    """Prevent aiohttp from replaying a PUT after a connection loss."""
    try:
        return await handler(request)
    except ClientConnectorError:
        # The connector failed before sending anything. aiohttp does not retry it.
        raise
    except (ClientOSError, ServerDisconnectedError):
        if request.method == "GET":
            raise
        # These two exception types trigger an internal retry for idempotent
        # methods. Divera may already have applied the operation.
        raise ClientError("Write interrupted") from None


@singleton(f"{DOMAIN}_http_session")
def _get_session(hass: HomeAssistant) -> ClientSession:
    """Share one isolated session across entries, independent of entry unload."""
    session = async_create_clientsession(
        hass,
        auto_cleanup=False,
        cookie_jar=DummyCookieJar(),
        middlewares=(_prevent_write_retry,),
    )

    @callback
    def detach_session(_event: Event) -> None:
        session.detach()

    hass.bus.async_listen_once(EVENT_HOMEASSISTANT_CLOSE, detach_session)
    return session


class DiveraAPIClient:
    """Base class for Divera API clients with shared functionality.

    This class provides core API request handling, error management, and
    URL construction utilities. It can be used directly for config flow
    operations or as a base class for runtime API operations.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        base_url: str,
        timeout: float = 10.0,
        max_retries: int = 5,
    ) -> None:
        """Initialize the base API client.

        Args:
            hass: Home Assistant instance.
            base_url: Base URL for the Divera API.
            timeout: Request timeout in seconds. Defaults to 10.
            max_retries: Maximum number of retries for failed requests. Defaults to 5.
        """
        if not is_valid_base_url(base_url):
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="api_invalid_url"
            )
        self.read_only = False
        self._session = _get_session(hass)
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._max_retries = max_retries

    def _build_url(self, endpoint: str, params: dict[str, str] | None = None) -> str:
        """Build a complete URL from base URL, endpoint, and parameters.

        Args:
            endpoint: API endpoint path.
            params: Query parameters for the URL.

        Returns:
            Complete URL with query parameters.
        """
        url = f"{self._base_url}/{endpoint.lstrip('/')}"
        if params:
            url = f"{url}?{urlencode(params)}"
        return url

    async def _request(
        self,
        endpoint: str,
        method: str = "GET",
        params: dict[str, str] | None = None,
        payload: Mapping[str, Any] | None = None,
        timeout: float | None = None,
    ) -> DiveraAPIResponse:
        """Retry transient reads only. A lost write response is not a rejection."""
        if self.read_only and method != "GET":
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="api_read_only"
            )
        url = self._build_url(endpoint, params)
        write = method != "GET" and endpoint != f"{BASE_API_V2_URL}{API_AUTH_LOGIN}"
        retries = self._max_retries if method == "GET" else 0
        for attempt in range(retries + 1):
            _LOGGER.debug("Divera API %s attempt %d", method, attempt + 1)
            try:
                async with self._session.request(
                    method,
                    url,
                    json=payload,
                    headers={
                        "Accept": "application/json",
                        "Content-Type": "application/json",
                        "User-Agent": "HomeAssistant-DiveraControl",
                    },
                    timeout=ClientTimeout(
                        total=timeout if timeout is not None else self._timeout
                    ),
                    allow_redirects=False,
                ) as response:
                    response.raise_for_status()
                    if 300 <= response.status < 400:
                        raise HomeAssistantError(
                            translation_domain=DOMAIN,
                            translation_key="api_http_error",
                            translation_placeholders={"status": str(response.status)},
                        )
                    body = await response.json()
                    if isinstance(body, dict) and body.get("success") is True:
                        return body
                    rejected = isinstance(body, dict) and body.get("success") is False
                    raise HomeAssistantError(
                        translation_domain=DOMAIN,
                        translation_key=(
                            "api_write_unknown"
                            if write and not rejected
                            else "api_invalid_response"
                        ),
                    )
            except (ClientError, TimeoutError, ValueError) as err:
                status = err.status if isinstance(err, ClientResponseError) else 0
                transient = isinstance(err, TimeoutError) or status >= 500
                if transient and attempt < retries:
                    await asyncio.sleep(attempt + 1)
                    continue
                # Never include aiohttp's original exception or URL in a traceback.
                raise self._request_error(
                    err, status, method, write, attempt + 1
                ) from None

        raise RuntimeError("Invalid retry count")

    def _request_error(
        self, err: Exception, status: int, method: str, write: bool, attempts: int
    ) -> HomeAssistantError:
        """Map request failures to safe, structured errors."""
        if status in (401, 403):
            return ConfigEntryAuthFailed(
                translation_domain=DOMAIN,
                translation_key="api_invalid_credentials",
                translation_placeholders={"status": str(status)},
            )
        if status == 429:
            return ConfigEntryNotReady(
                translation_domain=DOMAIN,
                translation_key="api_unavailable",
                translation_placeholders={"status": str(status)},
            )
        if 400 <= status < 500 and status != 408:
            return HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="api_http_error",
                translation_placeholders={"status": str(status)},
            )
        if write and not isinstance(err, ClientConnectorError):
            return HomeAssistantError(
                translation_domain=DOMAIN, translation_key="api_write_unknown"
            )
        if isinstance(err, TimeoutError):
            return ConfigEntryNotReady(
                translation_domain=DOMAIN,
                translation_key="api_timeout",
                translation_placeholders={"method": method, "attempts": str(attempts)},
            )
        if status >= 500:
            return ConfigEntryNotReady(
                translation_domain=DOMAIN,
                translation_key="api_unavailable",
                translation_placeholders={"status": str(status)},
            )
        if isinstance(err, (ValueError, ClientResponseError)):
            return HomeAssistantError(
                translation_domain=DOMAIN, translation_key="api_invalid_response"
            )
        assert isinstance(err, ClientError)
        return ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="api_connect_failed",
            translation_placeholders={
                "method": method,
                "details": self._describe_client_error(err),
            },
        )

    @staticmethod
    def _describe_client_error(err: ClientError) -> str:
        """Describe only the exception category. Its message may contain credentials."""
        hint: str | None = None
        if isinstance(err, ClientConnectorDNSError):
            hint = (
                "DNS resolution failed: Home Assistant could not resolve the "
                "Divera hostname. Check your DNS server/internet connection."
            )
        elif isinstance(err, ClientConnectorCertificateError):
            hint = (
                "TLS certificate rejected: check the system clock and the "
                "certificate chain of the Divera server (or of a filtering "
                "proxy in between)."
            )
        elif isinstance(err, ClientSSLError):
            hint = "TLS/SSL handshake failed. A filtering proxy may interfere."
        elif isinstance(err, ServerDisconnectedError):
            hint = "The Divera server closed the connection unexpectedly."
        elif isinstance(err, ServerTimeoutError):
            hint = "The connection to the Divera server timed out."
        elif isinstance(err, ClientConnectionResetError):
            hint = "The connection was reset during the request."
        elif isinstance(err, ClientConnectorError):
            hint = (
                "The TCP connection could not be established. Check network "
                "and firewall (outbound HTTPS to the Divera API host)."
            )
        return hint or type(err).__name__

    async def _request_pull_all(self, accesskey: str) -> dict[str, Any]:
        """Request pull_all data from Divera API for config flow.

        Args:
            accesskey: API access key for authentication.

        Returns:
            dict: JSON response from the API.
        """
        params = {API_ACCESS_KEY: accesskey}
        _LOGGER.debug("Requesting pull_all data from Divera API")
        return await self._request(
            f"{BASE_API_V2_URL}{API_PULL_ALL}",
            "GET",
            params=params,
        )

    async def _request_auth_login(self, username: str, password: str) -> dict[str, Any]:
        """Request authentication login from Divera API for config flow.

        Args:
            username: Username for authentication.
            password: Password for authentication.

        Returns:
            dict: JSON response from the API.
        """
        payload: AuthPayload = {
            "Login": {
                "username": username,
                "password": password,
                "jwt": "false",
            }
        }
        _LOGGER.debug("Requesting auth login from Divera API")
        return await self._request(
            f"{BASE_API_V2_URL}{API_AUTH_LOGIN}",
            "POST",
            payload=payload,
        )

    def _map_to_clusters(
        self,
        data_pull_all: dict[str, Any],
        accesskey: str,
        base_api_url: str,
        update_interval_data: int,
        update_interval_alarm: int,
    ) -> dict[str, ClusterEntry]:
        """Format cluster data from pull_all response for easier access.

        Args:
            data_pull_all: Response data from pull_all API call.
            accesskey: API access key used for authentication.
            base_api_url: Base API URL to use for clusters.
            update_interval_data: Data update interval for clusters.
            update_interval_alarm: Alarm update interval for clusters.

        Returns:
            dict: Formatted cluster data with all required fields.
        """
        clusters: dict[str, ClusterEntry] = {}

        content = data_pull_all.get(D_DATA)
        if not isinstance(content, dict):
            raise TypeError("Missing discovery data")
        data_ucr = content.get(D_UCR, {})
        data_user = content.get(D_USER, {})
        if not isinstance(data_ucr, dict) or not isinstance(data_user, dict):
            raise TypeError("Invalid discovery data")
        user_name = (
            f"{data_user.get('firstname', '')} {data_user.get('lastname', '')}".strip()
        )

        for ucr, data in data_ucr.items():
            if not ucr or not isinstance(data, dict):
                raise TypeError("Invalid user relation")
            raw_id = data.get(D_CLUSTER_ID)
            if not raw_id:
                continue
            if isinstance(raw_id, bool) or not isinstance(raw_id, (int, str)):
                raise TypeError("Invalid unit ID")
            cluster_id = str(raw_id)
            cluster = clusters.setdefault(
                cluster_id,
                {
                    D_CLUSTER_ID: cluster_id,
                    D_CLUSTER_NAME: data.get(D_NAME),
                    D_BASE_API_URL: base_api_url,
                    D_UPDATE_INTERVAL_DATA: update_interval_data,
                    D_UPDATE_INTERVAL_ALARM: update_interval_alarm,
                    D_RELATIONS_KEY: {},
                },
            )
            cluster[D_RELATIONS_KEY][ucr] = {
                D_USERNAME: user_name,
                D_ACCESSKEY: accesskey,
            }

        return clusters

    @staticmethod
    def _validate_relation_entry(
        relation: dict[str, Any],
    ) -> ConfigFlowErrorCode | None:
        """Validate a single relation entry.

        Args:
            relation: Relation data to validate.

        Returns:
            ConfigFlowErrorCode if validation fails, None otherwise.
        """
        required_keys = {D_ACCESSKEY, D_USERNAME}

        if not isinstance(relation, dict):
            return ConfigFlowErrorCode.INVALID_RELATION_STRUCTURE

        missing_relation_keys = required_keys - relation.keys()
        if missing_relation_keys:
            return ConfigFlowErrorCode.MISSING_RELATION_FIELDS

        if not isinstance(relation.get(D_ACCESSKEY), str):
            return ConfigFlowErrorCode.INVALID_ACCESSKEY_TYPE
        if not isinstance(relation.get(D_USERNAME), str):
            return ConfigFlowErrorCode.INVALID_USERNAME_TYPE

        return None

    def _validate_cluster_entry(
        self,
        cluster_id: str,
        entry: dict[str, Any],
    ) -> ConfigFlowErrorCode | None:
        """Validate a single cluster entry.

        Args:
            cluster_id: Cluster ID to validate.
            entry: Cluster data to validate.

        Returns:
            ConfigFlowErrorCode if validation fails, None otherwise.
        """
        required_keys = {
            D_CLUSTER_ID,
            D_CLUSTER_NAME,
            D_RELATIONS_KEY,
            D_BASE_API_URL,
            D_UPDATE_INTERVAL_ALARM,
            D_UPDATE_INTERVAL_DATA,
        }

        if not isinstance(entry, dict):
            return ConfigFlowErrorCode.INVALID_CLUSTER_STRUCTURE

        missing_cluster_keys = required_keys - entry.keys()
        if missing_cluster_keys:
            return ConfigFlowErrorCode.MISSING_CLUSTER_FIELDS

        # Validate cluster field types
        if not isinstance(cluster_id, str) or entry[D_CLUSTER_ID] != cluster_id:
            return ConfigFlowErrorCode.INVALID_CLUSTER_STRUCTURE
        if not isinstance(entry.get(D_CLUSTER_NAME), str):
            return ConfigFlowErrorCode.INVALID_CLUSTER_STRUCTURE
        if not isinstance(entry.get(D_BASE_API_URL), str):
            return ConfigFlowErrorCode.INVALID_CLUSTER_STRUCTURE
        if not isinstance(entry.get(D_UPDATE_INTERVAL_ALARM), int):
            return ConfigFlowErrorCode.INVALID_CLUSTER_STRUCTURE
        if not isinstance(entry.get(D_UPDATE_INTERVAL_DATA), int):
            return ConfigFlowErrorCode.INVALID_CLUSTER_STRUCTURE

        # Validate relations
        relations = entry.get(D_RELATIONS_KEY, {})
        if not isinstance(relations, dict):
            return ConfigFlowErrorCode.INVALID_CLUSTER_STRUCTURE
        if not relations:
            return ConfigFlowErrorCode.EMPTY_RELATIONS

        for relation in relations.values():
            relation_error = self._validate_relation_entry(relation)
            if relation_error:
                return relation_error

        return None

    def _validate_entries_structure(
        self,
        entries: dict[str, dict[str, Any]],
    ) -> tuple[bool, dict[str, str]]:
        """Validate that all cluster entries have the required structure.

        Args:
            entries: Dictionary of cluster entries to validate.

        Returns:
            Tuple of (is_valid, errors) where errors contains specific error messages.
        """
        if not entries:
            return False, {"base": ConfigFlowErrorCode.NO_CLUSTERS_FOUND.value}

        for cluster_id, entry in entries.items():
            error_code = self._validate_cluster_entry(cluster_id, entry)
            if error_code:
                return False, {"base": error_code.value}

        return True, {}

    async def _get_accesskey_from_login(
        self,
        username: str,
        password: str,
    ) -> str:
        """Get access key from username/password login.

        Args:
            username: Username for login.
            password: Password for login.

        Returns:
            str: Access key if login successful, empty string otherwise.
        """
        try:
            data_auth = await self._request_auth_login(username, password)
        except ConfigEntryAuthFailed:
            return ""
        user = data_auth.get("data") or {}
        if not isinstance(user, dict) or not isinstance(user.get("user"), dict):
            return ""
        token = user["user"].get("access_token")
        return token if isinstance(token, str) else ""

    async def _fetch_and_validate_clusters(
        self,
        accesskey: str,
        base_api_url: str,
        update_interval_data: int,
        update_interval_alarm: int,
    ) -> tuple[dict[str, str], dict[str, ClusterEntry]]:
        """Fetch cluster data from API and validate it.

        Args:
            accesskey: API access key for authentication.
            base_api_url: Base API URL to use.
            update_interval_data: Data update interval.
            update_interval_alarm: Alarm update interval.

        Returns:
            Tuple of (errors, clusters) where errors contains validation errors
            and clusters contains the validated cluster data.
        """
        clusters: dict[str, ClusterEntry] = {}
        validation_errors: dict[str, str] = {}

        try:
            data_pull_all = await self._request_pull_all(accesskey)

            clusters = self._map_to_clusters(
                data_pull_all,
                accesskey,
                base_api_url,
                update_interval_data,
                update_interval_alarm,
            )

            # Validate clusters
            is_valid, entry_errors = self._validate_entries_structure(clusters)
            if not is_valid:
                return entry_errors, {}

        except ConfigEntryAuthFailed:
            validation_errors["base"] = ConfigFlowErrorCode.INVALID_ACCESSKEY.value
        except (ConfigEntryNotReady, ClientError, TimeoutError):
            validation_errors["base"] = ConfigFlowErrorCode.CANNOT_CONNECT.value
        except TypeError:
            validation_errors["base"] = ConfigFlowErrorCode.NO_DATA.value
        except HomeAssistantError:
            validation_errors["base"] = ConfigFlowErrorCode.UNKNOWN.value

        return validation_errors, clusters

    async def request_access(
        self,
        user_input: dict[str, Any],
    ) -> tuple[dict[str, str], dict[str, ClusterEntry]]:
        """Validate access and return cluster data for config flow.

        This is the main method used by the config flow to validate user input
        and retrieve available clusters.

        Args:
            user_input: User input containing API key or login credentials.
                Expected keys:
                - accesskey: API access key (optional)
                - username: Username for login (optional)
                - password: Password for login (optional)
                - update_interval_data: Data update interval (optional)
                - update_interval_alarm: Alarm update interval (optional)

        Returns:
            Tuple of (errors, clusters) where errors contains validation errors
            and clusters contains the validated cluster data.
        """
        clusters: dict[str, ClusterEntry] = {}
        validation_errors: dict[str, str] = {}
        accesskey: str = ""

        # Extract configuration
        # Save only the target used to verify this credential.
        base_api_url = self._base_url
        update_interval_data = user_input.get(
            D_UPDATE_INTERVAL_DATA, UPDATE_INTERVAL_DATA
        )
        update_interval_alarm = user_input.get(
            D_UPDATE_INTERVAL_ALARM, UPDATE_INTERVAL_ALARM
        )

        # Step 1: Get accesskey (either from input or via login)
        if D_ACCESSKEY in user_input:
            if isinstance(user_input[D_ACCESSKEY], str):
                accesskey = user_input[D_ACCESSKEY].strip()
        elif "username" in user_input and "password" in user_input:
            username = str(user_input["username"]).strip()
            password = str(user_input["password"])
            try:
                accesskey = await self._get_accesskey_from_login(username, password)
            except ConfigEntryNotReady:
                return {"base": ConfigFlowErrorCode.CANNOT_CONNECT.value}, clusters
            except HomeAssistantError:
                return {"base": ConfigFlowErrorCode.NO_DATA.value}, clusters
            if not accesskey:
                return {"base": ConfigFlowErrorCode.INVALID_CREDENTIALS.value}, clusters

        if not accesskey:
            return {"base": ConfigFlowErrorCode.INVALID_ACCESSKEY.value}, clusters

        # Step 2: Fetch and validate clusters
        validation_errors, clusters = await self._fetch_and_validate_clusters(
            accesskey,
            base_api_url,
            update_interval_data,
            update_interval_alarm,
        )

        return validation_errors, clusters


# ========== Runtime API Client ==========


class DiveraAPI(DiveraAPIClient):
    """Class to interact with the Divera 24/7 API for runtime operations.

    This class extends DiveraAPIClient with fixed ucr_id and accesskey,
    automatically including them in all API requests. It provides methods
    for all supported Divera API operations with permission checking.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        ucr_id: str,
        accesskey: str,
        base_url: str,
        timeout: float = 10.0,
        max_retries: int = 5,
        *,
        read_only: bool = False,
        cluster_id: str | None = None,
    ) -> None:
        """Initialize the API client.

        Args:
            hass: Home Assistant instance.
            ucr_id: user_cluster_relation, the ID to identify the Divera-user.
            accesskey: API key to access Divera API.
            cluster_id: Unit expected in the account mapping, when supplied.
            read_only: Block all runtime writes even with broad upstream permissions.
            base_url: Base URL for the Divera API.
            timeout: Request timeout in seconds. Defaults to 10.
            max_retries: Maximum number of retries for failed requests. Defaults to 5.
        """
        super().__init__(hass, base_url, timeout, max_retries)
        self.read_only = read_only
        self.cluster_id = cluster_id
        self.ucr_id = ucr_id
        self.accesskey = accesskey
        self.permissions = DiveraPermissions()
        self.permissions.ucr_id = ucr_id

    def _get_default_params(self) -> dict[str, str]:
        """Get default parameters for all API requests.

        Returns:
            dict: Default parameters including accesskey and ucr_id.
        """
        return {
            API_ACCESS_KEY: self.accesskey,
            D_UCR: self.ucr_id,
        }

    async def _api_request(
        self,
        endpoint: str,
        method: str = "GET",
        payload: Mapping[str, Any] | None = None,
        additional_params: dict[str, str] | None = None,
    ) -> DiveraAPIResponse:
        """Request data from Divera API at the given endpoint.

        Automatically includes ucr_id and accesskey in the request parameters.

        Args:
            endpoint: API endpoint path (relative to base URL).
            method: HTTP method to use for the request.
            payload: Data to send with the request.
            additional_params: Additional query parameters.

        Returns:
            DiveraAPIResponse: JSON response from the API.
        """
        params = {**self._get_default_params()}
        if additional_params:
            params.update(additional_params)

        return await self._request(endpoint, method, params=params, payload=payload)

    def _matches_account(self, data: dict[str, Any]) -> bool:
        """Reject contradictory identity fields before applying data or access flags."""
        if D_UCR_ACTIVE in data and str(data[D_UCR_ACTIVE]) != self.ucr_id:
            return False
        if D_UCR not in data:
            return True
        relations = data[D_UCR]
        if not isinstance(relations, dict):
            return False
        relation = relations.get(self.ucr_id)
        return isinstance(relation, dict) and (
            self.cluster_id is None
            or str(relation.get(D_CLUSTER_ID)) == self.cluster_id
        )

    async def get_pull_all(self) -> DiveraAPIResponse:
        """GET all data for user cluster relation from the Divera API.

        No permission check is performed for this endpoint.
        Updates permissions from the response data.

        Returns:
            DiveraAPIResponse: JSON response from the API.
        """
        data = await self._api_request(f"{BASE_API_V2_URL}{API_PULL_ALL}", "GET")

        content = data.get(D_DATA)
        if not isinstance(content, dict) or not self._matches_account(content):
            self.permissions.replace_permissions_from_ucr_data({})
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="api_invalid_response"
            )
        self.permissions.replace_permissions_from_ucr_data(data)

        return DiveraAPIResponse(data)

    # ========== Alarm Methods ==========

    async def post_alarms(self, payload: dict[str, Any]) -> None:
        """POST new alarm to Divera API.

        Args:
            payload: Dictionary of data to send to Divera-API.

        Raises:
            HomeAssistantError: If user lacks PERM_ALARM permission.
        """
        self.permissions.check(PERM_ALARM)
        await self._api_request(
            f"{BASE_API_V2_URL}{API_ALARM}", "POST", payload=payload
        )

    async def put_alarms(self, alarm_id: int, payload: dict[str, Any]) -> None:
        """PUT changes for existing alarm to Divera API.

        Args:
            alarm_id: Divera-Alarm-ID which needs to be changed.
            payload: Dictionary of data to send to Divera-API.

        Raises:
            HomeAssistantError: If user lacks PERM_ALARM permission.
        """
        self.permissions.check(PERM_ALARM)
        await self._api_request(
            f"{BASE_API_V2_URL}{API_ALARM}/{alarm_id}",
            "PUT",
            payload=payload,
        )

    async def post_close_alarm(self, alarm_id: int, payload: dict[str, Any]) -> None:
        """POST to close an existing alarm to Divera API.

        Args:
            alarm_id: Divera-Alarm-ID which needs to be closed.
            payload: Dictionary of data to send to Divera-API.

        Raises:
            HomeAssistantError: If user lacks PERM_ALARM permission.
        """
        self.permissions.check(PERM_ALARM)
        await self._api_request(
            f"{BASE_API_V2_URL}{API_ALARM}/close/{alarm_id}",
            "POST",
            payload=payload,
        )

    async def post_confirm_alarm(
        self,
        payload: dict[str, Any],
        alarm_id: int,
    ) -> None:
        """POST to confirm an existing alarm to Divera API.

        Args:
            alarm_id (int): Divera-Alarm-ID which had to be confirmed.
            payload (dict): Dictionary of data to send to Divera-API.

        """

        self.permissions.check(PERM_ALARM)

        part_url = f"{BASE_API_V2_URL}{API_ALARM}/confirm/{alarm_id}"
        method = "POST"

        await self._api_request(part_url, method, payload=payload)

    # ========== Vehicle Methods ==========

    async def post_vehicle_status(
        self, vehicle_id: int, payload: dict[str, Any]
    ) -> None:
        """POST vehicle status and data to Divera API.

        Args:
            vehicle_id: Divera-ID of the vehicle to update.
            payload: Dictionary of data to send to Divera-API.

        Raises:
            HomeAssistantError: If the user may not write the status of the
                given vehicle.
        """
        if not self.permissions.can_write_vehicle_status(vehicle_id):
            raise HomeAssistantError("Permission to set vehicle status denied")
        await self._api_request(
            f"{BASE_API_V2_URL}{API_USING_VEHICLE_SET_SINGLE}/{vehicle_id}",
            "POST",
            payload=payload,
        )

    async def get_vehicle_property(self, vehicle_id: int | str) -> DiveraAPIResponse:
        """GET individual vehicle properties for vehicle from Divera API.

        Args:
            vehicle_id: ID of the vehicle to fetch property data from.

        Returns:
            DiveraAPIResponse: JSON response from the API.
        """
        return await self._api_request(
            f"{BASE_API_V2_URL}{API_USING_VEHICLE_PROP}/get/{vehicle_id}",
            "GET",
        )

    async def post_using_vehicle_property(
        self,
        vehicle_id: int,
        payload: dict[str, Any],
    ) -> None:
        """POST individual vehicle properties for vehicle to Divera API.

        Args:
            vehicle_id: ID of the vehicle to update property data for.
            payload: Dictionary of data to send to Divera-API.

        Raises:
            HomeAssistantError: If this vehicle is outside the permitted set.
        """
        if not self.permissions.can_write_vehicle_status(vehicle_id):
            raise HomeAssistantError("Permission to update vehicle denied")
        await self._api_request(
            f"{BASE_API_V2_URL}{API_USING_VEHICLE_PROP}/set/{vehicle_id}",
            "POST",
            payload=payload,
        )

    async def post_using_vehicle_crew(
        self,
        vehicle_id: int,
        mode: Literal["add", "remove", "reset"],
        payload: dict[str, Any],
    ) -> None:
        """POST to add, remove, or reset crew members for a vehicle.

        Args:
            vehicle_id: ID of the vehicle to modify crew for.
            mode: Mode to work with crew members:
                - "add": Adding new crew members
                - "remove": Removing specific crew members
                - "reset": Resetting all crew from vehicle
            payload: Dictionary of data to send to Divera-API.

        Raises:
            HomeAssistantError: If mode is invalid or vehicle access is denied.
        """
        if not self.permissions.can_write_vehicle_status(vehicle_id):
            raise HomeAssistantError("Permission to update vehicle denied")

        endpoint = f"{BASE_API_V2_URL}{API_USING_VEHICLE_CREW}/{mode}/{vehicle_id}"

        if mode in {"add", "remove"}:
            method = "POST"
        elif mode == "reset":
            method = "DELETE"
        else:
            raise HomeAssistantError("Invalid crew management mode")

        await self._api_request(endpoint, method, payload=payload)

    # ========== Message Methods ==========

    async def post_message(self, payload: dict[str, Any]) -> None:
        """POST message to Divera API.

        Args:
            payload: Dictionary of data to send to Divera-API.

        Raises:
            HomeAssistantError: If user lacks PERM_MESSAGES permission.
        """
        self.permissions.check(PERM_MESSAGES)
        await self._api_request(
            f"{BASE_API_V2_URL}{API_MESSAGES}", "POST", payload=payload
        )

    # ========== News Methods ==========

    async def post_news(self, payload: dict[str, Any]) -> None:
        """POST news to Divera API.

        Args:
            payload: Dictionary of data to send to Divera-API.

        Raises:
            HomeAssistantError: If user lacks PERM_NEWS permission.
        """
        self.permissions.check(PERM_NEWS)
        await self._api_request(f"{BASE_API_V2_URL}{API_NEWS}", "POST", payload=payload)

    # ========== User Status Methods ==========

    async def post_user_status(self, payload: dict[str, Any]) -> None:
        """POST user status update to Divera API.

        Args:
            payload: Dictionary of data to send to Divera-API.

        Raises:
            HomeAssistantError: If the user may not write the given status.
        """
        status_id = payload.get("Status", {}).get("id")
        if not self.permissions.can_write_user_status(status_id):
            raise HomeAssistantError("Permission to set user status denied")
        await self._api_request(
            f"{BASE_API_V2_URL}{API_USER_STATUS}", "POST", payload=payload
        )
