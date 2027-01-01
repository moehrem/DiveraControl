<p align="center">
  <a href="https://www.divera247.com">
    <img src="https://help.divera247.com/download/attachments/137068970/DIVERA247-Logo-Horizontal-Red-Black-RGB_1.png?version=1&modificationDate=1781185774529&api=v2" alt="Divera 24/7">
  </a>
</p>

---

[![Deutsch](https://img.shields.io/badge/🇩🇪%20-Deutsch-blue)](README.md)

---

![GitHub Release](https://img.shields.io/github/v/release/moehrem/DiveraControl?sort=semver)
![GitHub last commit](https://img.shields.io/github/last-commit/moehrem/DiveraControl)
![GitHub commit activity](https://img.shields.io/github/commit-activity/m/moehrem/DiveraControl)
![GitHub issues](https://img.shields.io/github/issues/moehrem/DiveraControl)
![HA Analytics](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fanalytics.home-assistant.io%2Fcustom_integrations.json&query=%24.diveracontrol.total&label=Active%20Installations)
[![hacs](https://img.shields.io/badge/HACS-Integration-blue.svg)](https://github.com/hacs/integration)
[![HASS QS](https://github.com/moehrem/DiveraControl/actions/workflows/homeassistant_tests.yml/badge.svg)](https://github.com/moehrem/DiveraControl/actions/workflows/homeassistant_tests.yml)
[![HACS QS](https://github.com/moehrem/DiveraControl/actions/workflows/homeassistant_ci.yml/badge.svg)](https://github.com/moehrem/DiveraControl/actions/workflows/homeassistant_ci.yml)

---

# DiveraControl for Home Assistant

💡 **Found a bug or have a feature request?** Please create an [Issue](https://github.com/moehrem/DiveraControl/issues). Thank you! 👍

---

## 🔍 What is DiveraControl?

**DiveraControl** is a **[Home Assistant](https://www.home-assistant.io/)** integration for **[Divera 24/7](https://www.divera247.com)**. It provides comprehensive data from connected Divera units and enables bidirectional data exchange through actions – e.g., to change statuses or trigger alarms.

The integration is aimed at **users, administrators, and unit owners**. Depending on individual permissions in Divera, various functions are available.

> **Note:** By popular demand, **v2.0.0** also implements personal functions, making the integration useful for home use.

Fire stations, vehicles, and devices are becoming increasingly smart. The resulting data can be used effectively to make operations and daily routines **more efficient and automated**. However, there are few affordable solutions for managing and controlling this data. **Home Assistant** provides a cost-effective central system for controlling and monitoring:
- Lighting, doors & gates,
- Monitors & voice outputs,
- Vehicle positions, crews & statuses,
- Device positions & battery levels,
- theoretically **any application**, as long as the data can be processed in Home Assistant.

**DiveraControl** bridges this gap: it provides the **interface to Divera** and enables **seamless integration** of the unit into Home Assistant.

---

## ⚠️ Disclaimer & Privacy

This integration is a **community project with no connection to DIVERA GmbH** and is **not supported** by them.

> **Important:** The operator of the Home Assistant instance is **solely responsible** for:
> - **Data protection compliance** (in particular GDPR, BDSG, organizational requirements)
> - **Secure configuration** (access rights, logging, API keys)
> - **Fallback strategies** for production operation

**No warranty** for availability, freedom from errors, or suitability for specific purposes.
**Thoroughly test the setup before production use!**

---

## ✅ Features

Communication with Divera takes place **exclusively via the APIv2**.

---

### 📥 Data Fetching and Provision

| **Data** | **Description** |
|----------|----------------|
| Alarm data | All non-archived alarms |
| Last alarm | Details of the most recent alarm |
| Unit details | Information about the Divera unit |
| User details | User data and information |
| User status | Current status of users |
| Availability | Availability per status |
| Vehicle data & positions | Data and locations of vehicles |
| Vehicle properties | Individual vehicle settings |
| Permissions | User and unit permissions |
| Message channels | Channels for message exchange |
| Calendar entries | Appointments from Divera |

---

### 📤 Data Submission (Actions)

Divera endpoints are implemented as **actions in Home Assistant** and enable sending data to Divera.

| **Action** | **Description** |
|------------|----------------|
| Set user status | Changes a user's status |
| Create/Modify/Close alarm | Alarm management |
| Update vehicle data | Position, status & properties |
| Operation feedback | Feedback on operations |
| Send messages | Sending messages |
| Create notices | Creating notices |

> **Note:** Detailed descriptions of parameters and usage can be found below under [Actions](#-actions).

---
---

## 💡 Roadmap & Contribution

📌 **Planned features** can be found in the [Issues](https://github.com/moehrem/DiveraControl/issues).
**Feel free to participate in discussions or development!**

💡 **New suggestions** can be submitted as an Issue.

---

## ❌ Not Supported

The following Divera endpoints are **not planned**:

| **Feature** | **Reason** |
|-------------|------------|
| Delete/Archive alarms | Not within the scope of the integration |
| Appointment management (CRUD) | Complexity & permission management |
| Add attachments | Technical limitations |
| Control center functions | Target audience is units, not control centers |
| PRO version features | Cross-unit management |

---

## 📂 Installation

HACS requires Home Assistant Core 2026.9.4 or newer for this build. This is the oldest version tested here. Preventing duplicate writes requires client middleware from aiohttp 3.12 or later.

### 🏆 **HACS (Recommended)**

1. [Install HACS](https://www.hacs.xyz/docs/use/)
2. [![Add HACS Repository](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=moehrem&repository=diveracontrol&category=Integration)
3. **Install:** Click **"Download"** at the bottom right.

---

### 🔧 **Manual Installation**

1. Download the [latest release](https://github.com/moehrem/DiveraControl/releases/latest)
2. Extract the files to `config/custom_components/diveracontrol`

---
---

## ⚙️ Setup

---

### Home mode for a read-only display

Select **Home mode** during setup or in unit settings. It applies to all users in that unit. Each account exposes only an open alarm count. Missing or invalid alarm data means unknown or unavailable. Use only a known numeric state in automations. This display cannot replace emergency alerting.

The integration still receives the full `pull/all` response. In home mode the coordinator keeps only the count. It skips vehicle queries, personal devices, alarm events, trackers, calendars and writes. Home Assistant still stores account details and keys. Use an approved least-privilege account and protect backups. The unit name and user mapping remain visible in configuration.

If the unit ID is missing after an offline migration from version 1, the integration checks the stored user relation when connectivity returns. It only accepts a unique match.

Account numbers follow the configured order even during outages. Deleting a leftover device in home mode keeps the account. If two units share a user relation ID (UCR), the integration blocks the ambiguous mapping. Check the configured units and servers in that case.

Full mode remains the default. It can expose incident details in states, attributes, events, automation traces and the restored last alarm. Switching modes does not erase existing registry entries, history or backups. Choose home mode during initial setup and review existing automations when switching modes.

### 🔑 Authentication

For setup, **username & password** or an **API key** is required.

#### 👤 User Types in Divera

| **User Type** | **Description** | **Recommended?** |
|---------------|----------------|-----------------|
| Personal/Regular User | Full permission control | ✅ **Yes** |
| Monitor User | Limited permissions | ✅ **Yes** |
| System User | Technical user, permission-dependent | ⚠️ Limited |
| Vehicle User | Vehicle-specific data | ⚠️ Limited |

> **Note:**
> - For **full permission control**, **personal or monitor users** should be used.
> - System/Vehicle users work **technically**, but are subject to **Divera-internal restrictions** (e.g., returning TETRAcontrol data).
> - Choose the API key directly in the first step. A rejected password login also opens the key form.

#### 🔑 API Key

The key can be found in:
- **Personal User:** *"Settings" → "Debug"*
- **Unit:** *"Administration" → "Interfaces"*
- **System/Monitor User:** Respective administration options

> **Important:** Each combination of **user + unit** can **only be registered once**.
> However, a user can be added **multiple times** for different units.

---

### ⏳ Polling Intervals

Intervals are configured **per unit**:

| **Interval** | **Description** | **Recommended Value** |
|--------------|----------------|----------------------|
| **Outside of Operations** | Longer interval for normal requests | 60s |
| **During an Operation** | Shorter interval for active alarms | 30s |

> **Note:**
> - The integration **regularly polls** data from Divera.
> - **Minimum value: 5s** (shorter intervals are not possible to limit server load).
> - Only open alarms activate the shorter interval. During an outage, previously displayed data may be stale.

---

### 📅 Per-user calendar filters

Under **Settings → Devices & services → DiveraControl → Configure → Calendar filters**, select the user (UCR) whose calendar you want to filter.

- **Personal addressing:** all events (default), only personally addressed events, or only events not personally addressed.
- **Participation filter:** optionally enable it and select one or more participation states (no response, accepted, tentative, declined).
- **Events without an answer option:** include or exclude these separately when the participation filter is enabled.

Example: Select "Only personally addressed events", enable the participation filter, select "No response yet" and "Accepted", and turn off "Include events without an answer option".

The filters apply to the existing calendar entity. Changes take effect after saving and reloading the integration. Without enabled filters, the previous calendar behavior is preserved. The filters do not modify DIVERA permissions or events and require no additional API requests.

On upgrade, existing users are automatically given disabled default filters. Existing credentials remain unchanged.

---

### 🌐 Base URL

The default is `https://app.divera247.com/`. Use only trusted HTTPS endpoints without embedded credentials, query or fragment. Redirects are blocked. The key travels as a URL parameter. Avoid proxy URL logs. To change servers or replace an HTTP address, set up the unit again with the final HTTPS endpoint and fresh credentials.

### 🔁 Re-Configuration

Use the unit settings to adjust both intervals and home mode. A replacement API key must match the original unit and user relation. When a key is rejected (HTTP 401), Home Assistant offers reauthentication. Healthy accounts in the unit continue working. Home Assistant retries temporary outages.

---
---

## 🔨 Usage

---

### 📟 Actions

The integration offers several actions per device/user, that can be used in **automations, dashboards, or scripts**.

| **Action** | **Parameters** (Examples) | **Description** | **Permission** |
|------------|---------------------------|----------------|----------------|
| **Create alarm** | `title`, `message`, `priority` | Creates a new alarm | Admin/Unit Owner |
| **Modify alarm** | `alarm_id`, `title`, `message` | Edits an existing alarm | Admin |
| **Open/Close alarm** | `alarm_id`, `status` | Changes alarm status | Admin |
| **Confirm alarm** | `alarm_id`, `id`, `note` | Send a response | Alarm permission |
| **Set user status** | `status_id` | Changes the user's status | Personal User |
| **Send message** | `channel_id`, `message` | Sends a message | Depends on channel |
| **Create notice** | `title`, `message`, `recipients` | Creates a notice | Admin |
| **Change vehicle crew** | `vehicle_id`, `user_ids` | Changes the crew | Admin/Vehicle User |
| **Change vehicle properties** | `vehicle_id`, `property`, `value` | Updates properties | Admin |
| **Change vehicle status** | `vehicle_id`, `status`, `latitude`, `longitude` | Position & status | Admin/Vehicle User |
| **Request data update** | – | Forces an immediate fetch | All Users |

> **💡 Tips:**
> - Actions are **device-dependent** → Select the **user device** in Home Assistant as the trigger.
> - Buttons can be linked to actions in dashboards (selection aids available).
> - **Testing:** Actions can be manually tested under *"Settings" → "Developer Tools" → "Actions".*
> - [Home Assistant Actions Documentation](https://www.home-assistant.io/docs/scripts/perform-actions/)

---

### 📟 Trigger

The integration provides triggers for each device/user. They can be used in **Automations**.

> **💡 Note:** In the automation, select the trigger type **"Device"** and then the Divera device. The triggers do not appear in the "target" search because they are not bound to an entity.

| **Trigger**               | **condition to trigger**        |
|---------------------------|---------------------------------|
| **Alarm opened**          | a new open alarm arrived        |
| **Alarm updated**         | an open alarm changed or a closed alarm was reopened |
| **Alarm closed**          | an open alarm was closed         |
| **All alarms closed**     | the last open alarm was closed or archived |

Individual alarm events include alarm details in full mode. The all-closed event carries no individual alarm details. The first complete snapshot after loading establishes a baseline. Existing alarms, including alarms received during downtime, appear in the count without firing a new alarm-opened device trigger.

#### ⚠️ Important Notes on Actions

- Choose alarm and vehicle entities belonging to the selected device or provide the DIVERA ID directly. Renaming an entity keeps the target unchanged. For multiple vehicles the integration removes duplicate IDs and checks all permissions up front. Individual requests may still fail. Check which changes DIVERA confirmed before retrying.
- With multiple alarms, the last alarm option uses the highest unique numeric alarm number in the current response. If numbers can reset, use an explicit alarm ID. A cached alarm alone cannot be targeted automatically. The user status shows the value read back from DIVERA.
- Direct writes and select changes require a Home Assistant administrator. Automations without user context can still write. Review who may trigger them. All writes require DIVERA permissions, full mode and a successful latest refresh. Failed polls block writes until recovery.
- An uncertain write outcome triggers a refresh. The integration never automatically repeats the write. Check DIVERA before trying again.
- **Entities:** Input entities (e.g. user status, vehicle FMS status) are **only created for users with the corresponding write permissions**; otherwise **read-only sensors** are created. Changes to Divera permissions are applied **dynamically**.

---

### 🧩 Entities (Overview)

The integration **dynamically creates entities** per unit:

| **Platform** | **Entities** (Examples) | **Purpose** |
|--------------|-------------------------|-------------|
| **Input Select** | Set user status, set vehicle FMS status | Change status with one click – **only with write permissions** (otherwise read-only sensor) |
| **Sensors** | Availability, open alarms counter, last alarm, diagnostic sensors | Data querying & monitoring |
| **Events** | Alarm events (opened, updated, closed) | Alarm tracking in automations |
| **Device Tracker** | Alarm positions, vehicle positions | Location tracking on maps |
| **Calendar** | Appointments from Divera | Integration into calendar views |

---
---

## ⁉️ Troubleshooting

The integration diagnostics contain only the version, home mode, intervals and counters for accounts and updates. Review any information added by Home Assistant as well. Keep raw logs, diagnostics and screenshots containing real incident data private. Use fictional examples.

### Additional refreshes

In full mode a Home Assistant webhook automation can trigger the request refresh action. Regular polling continues. Normal setup requires no inbound webhook.

Additional vehicle attributes may be missing in large fleets. Queries share a two-second budget with at most four concurrent requests per account. Stale values are discarded.

---

## 🤖 Note on Development

Parts of this project (code, tests, documentation) were created with AI assistance and manually reviewed. Errors cannot be ruled out – please report them as an [Issue](https://github.com/moehrem/DiveraControl/issues).
