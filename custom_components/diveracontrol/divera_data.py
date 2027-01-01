"""Updates and processes data from Divera API."""

import asyncio
from typing import Any

from .const import (
    D_ALARM,
    D_CLUSTER,
    D_DATA,
    D_DM,
    D_EVENTS,
    D_LAST_ALARM,
    D_LOCALMONITOR,
    D_MESSAGE,
    D_MESSAGE_CHANNEL,
    D_MONITOR,
    D_NEWS,
    D_OPEN_ALARMS,
    D_STATUS,
    D_STATUSPLAN,
    D_TS,
    D_UCR,
    D_UCR_ACTIVE,
    D_UCR_DEFAULT,
    D_USER,
    D_VEHICLE,
)
from .divera_api import DiveraAPI

_VEHICLE_TIMEOUT = 2.0


def _convert_empty_lists_to_dicts(data: dict[str, Any]) -> dict[str, Any]:
    """Recursively convert empty lists to empty dicts in nested structures.

    Divera API sometimes returns empty lists instead of empty dicts for
    collections like alarm.items or cluster.vehicle when no data is present.

    Args:
        data: Dictionary potentially containing empty lists

    Returns:
        Dictionary with empty lists converted to empty dicts

    """
    result: dict[str, Any] = {}
    for key, value in data.items():
        if value == []:
            # Convert empty list to empty dict
            result[key] = {}
        elif isinstance(value, dict):
            # Recursively process nested dicts
            result[key] = _convert_empty_lists_to_dicts(value)
        else:
            # Keep other values as-is
            result[key] = value
    return result


def count_open_alarms(alarm: object) -> int:
    """Distinguish a known empty collection from an incomplete snapshot."""
    if not isinstance(alarm, dict):
        raise TypeError("Missing alarm data")
    items = alarm.get("items")
    if items == []:
        return 0
    if not isinstance(items, dict) or any(
        not isinstance(item, dict) or not isinstance(item.get("closed"), bool)
        for item in items.values()
    ):
        raise ValueError("Incomplete alarm data")
    return sum(not item["closed"] for item in items.values())


async def _update_vehicles(api: DiveraAPI, vehicles: dict[str, Any]) -> None:
    """Bound optional enrichment so a slow vehicle cannot stall alarm polling."""
    limit = asyncio.Semaphore(4)

    async def enrich(vehicle_id: str, vehicle: dict[str, Any]) -> None:
        async with limit:
            response = await api.get_vehicle_property(vehicle_id)
        if isinstance(response, dict) and isinstance(response.get(D_DATA), dict):
            vehicle.update(response[D_DATA])

    try:
        async with asyncio.timeout(_VEHICLE_TIMEOUT):
            await asyncio.gather(
                *(
                    enrich(uid, vehicle)
                    for uid, vehicle in vehicles.items()
                    if isinstance(vehicle, dict)
                ),
                return_exceptions=True,
            )
    except TimeoutError:
        # Keep the base data and completed responses from this poll.
        pass


def _latest_alarm(items: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    """Do not guess a target for use_last_alarm when ordering is ambiguous."""
    if len(items) == 1:
        return next(iter(items.values()))
    by_number: dict[int, dict[str, Any]] = {}
    for item in items.values():
        number = item.get("number")
        if isinstance(number, bool) or not isinstance(number, (int, str)):
            return None
        try:
            index = int(number)
        except ValueError:
            return None
        if index in by_number:
            return None
        by_number[index] = item
    return by_number[max(by_number)]


async def update_data(
    api: DiveraAPI,
    raw_ucr_data: dict[str, Any],
    cluster_data: dict[str, Any] | None,
) -> dict[str, Any]:
    """Build a fresh snapshot so a failed poll cannot mutate published data."""
    data = raw_ucr_data.get(D_DATA)
    if raw_ucr_data.get("success") is not True or not isinstance(data, dict):
        return cluster_data or {}

    keys = (
        D_UCR,
        D_UCR_DEFAULT,
        D_UCR_ACTIVE,
        D_TS,
        D_USER,
        D_STATUS,
        D_CLUSTER,
        D_MONITOR,
        D_ALARM,
        D_NEWS,
        D_EVENTS,
        D_DM,
        D_MESSAGE_CHANNEL,
        D_MESSAGE,
        D_LOCALMONITOR,
        D_STATUSPLAN,
    )
    snapshot = _convert_empty_lists_to_dicts(
        {key: data[key] if data.get(key) is not None else {} for key in keys}
    )
    previous = (cluster_data or {}).get(D_ALARM, {})
    alarm = snapshot[D_ALARM]
    # Some accounts have no alarm permission. Once alarm data is available,
    # an omitted collection must never be treated as all alarms having closed.
    if data.get(D_ALARM) is None or data.get(D_ALARM) == []:
        # An absent section on an otherwise complete response may mean
        # revoked alarm access. Expose no count, events or last alarm.
        if D_OPEN_ALARMS in previous and not isinstance(data.get(D_CLUSTER), dict):
            raise ValueError("Incomplete snapshot")
    else:
        alarm[D_OPEN_ALARMS] = count_open_alarms(alarm)
        if items := alarm["items"]:
            if latest := _latest_alarm(items):
                alarm[D_LAST_ALARM] = latest
        elif D_LAST_ALARM in previous:
            alarm[D_LAST_ALARM] = previous[D_LAST_ALARM]

    vehicles = snapshot[D_CLUSTER].get(D_VEHICLE)
    if isinstance(vehicles, dict) and vehicles:
        await _update_vehicles(api, vehicles)
    return snapshot
