"""Constants for DiveraControl Integration."""

import json
from pathlib import Path

# Load version from manifest.json
_MANIFEST_PATH = Path(__file__).parent / "manifest.json"
with _MANIFEST_PATH.open(encoding="utf-8") as manifest_file:
    _MANIFEST = json.load(manifest_file)

_VERSION_PARTS = _MANIFEST["version"].split(".")
VERSION = int(_VERSION_PARTS[0])
MINOR_VERSION = int(_VERSION_PARTS[1])
PATCH_VERSION = int(_VERSION_PARTS[2])

# general
DOMAIN = "diveracontrol"
MANUFACTURER = "Divera 24/7"
UPDATE_INTERVAL_DATA = 60
UPDATE_INTERVAL_ALARM = 30
DEFAULT_COORDINATOR = "coordinator"
DEFAULT_API = "api"
DEFAULT_SENSORS = "sensors"
DEFAULT_DEVICE_TRACKER = "device_tracker"
LOG_FILE = "home-assistant.log"

# api
BASE_API_URL = "https://app.divera247.com/"
BASE_API_V2_URL = "api/v2/"
BASE_API_V3_URL = "api/v3/"
API_ACCESS_KEY = "accesskey"
API_AUTH_LOGIN = "auth/login"
API_PULL_ALL = "pull/all"
API_ALARM = "alarms"
API_EVENT = "event"
API_MESSAGES = "messages"
API_NEWS = "news"
API_USING_VEHICLE_SET_SINGLE = "using-vehicles/set-status"
API_USING_VEHICLE_PROP = "using-vehicle-property"
API_USING_VEHICLE_CREW = "using-vehicle-crew"
API_CLUSTERS = "clusters"
API_USER_STATUS = "statusgeber/set-status"
CONF_URL = "login.html?"

# data
D_UPDATE_INTERVAL_DATA = "update_interval_data"
D_UPDATE_INTERVAL_ALARM = "update_interval_alarm"
D_BASE_API_URL = "base_api_url"
D_DATA = "data"
D_NAME = "name"
D_ACCESSKEY = "accesskey"
D_ENTRY_ID = "config_entry_id"
D_UCR = "ucr"
D_UCR_ID = "ucr_id"

# internal event bus event for alarm lifecycle transitions
ALARM_EVENT_TYPE = f"{DOMAIN}_alarm_event"
ATTR_ALARM_EVENT_TYPE = "alarm_event_type"
ATTR_ALARM_ID = "alarm_id"
ATTR_ALARM_DATA = "alarm_data"

# alarm lifecycle trigger types
TRIGGER_ALARM_ALL_CLOSED = "alarm_all_closed"
TRIGGER_ALARM_OPENED = "alarm_opened"
TRIGGER_ALARM_UPDATED = "alarm_updated"
TRIGGER_ALARM_CLOSED = "alarm_closed"

# data keys
D_CLUSTER_ID = "cluster_id"
D_INTEGRATION_VERSION = "integration_version"
D_CLUSTER_NAME = "cluster_name"
D_COORDINATOR = "coordinator"
D_OPEN_ALARMS = "open_alarms"
D_LAST_ALARM = "last_alarm"
D_UCR_DEFAULT = "ucr_default"
D_UCR_ACTIVE = "ucr_active"
D_TS = "ts"
D_USER = "user"
D_STATUS = "status"
D_CLUSTER = "cluster"
D_MONITOR = "monitor"
D_ALARM = "alarm"
D_NEWS = "news"
D_EVENTS = "events"
D_DM = "dm"
D_MESSAGE_CHANNEL = "message_channel"
D_MESSAGE = "message"
D_LOCALMONITOR = "localmonitor"
D_STATUSPLAN = "statusplan"
D_ACCESS = "access"
D_STATUS_ACTIONS = "status_actions"
D_VEHICLE = "vehicle"
D_FMS_STATUS = "fms_status"
D_USE_WEBHOOKS = "use_webhooks"
D_WEBHOOK_ID = "webhook_id"
D_RELATIONS_KEY = "user_cluster_relations"
D_CALENDAR_FILTER = "calendar_filter"
D_SHORTNAME = "shortname"
D_USERNAME = "username"

# permissions
PERM_MESSAGES = "messages"
PERM_ALARM = "alarm"
PERM_STATUS = "status"
PERM_STATUS_VEHICLE = "status_vehicle"
PERM_STATUS_MANUAL = "status_manual"
PERM_MANAGEMENT = "management"
PERM_NEWS = "news"
PERM_STATUS_ACTION_VEHICLE_ALL = "vehicle_all"
PERM_STATUS_ACTION_SET_ALL = "set_all"

# icons
I_OPEN_ALARM = "mdi:alarm-light-outline"
I_OPEN_ALARM_NOPRIO = "mdi:alarm-light-off-outline"
I_CLOSED_ALARM = "mdi:check-circle-outline"
I_VEHICLE = "mdi:fire-truck"
I_COUNTER_ACTIVE_ALARMS = "mdi:counter"
I_AVAILABILITY = "mdi:run-fast"
I_PERSON = "mdi:shield-account-outline"
I_FIRESTATION = "mdi:fire-station"
