"""Diagnostics support for Blanco Unit BLE."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import BlancoUnitConfigEntry
from .const import CONF_DEV_ID, CONF_MAC, CONF_PIN
from .coordinator import BlancoUnitCoordinator

TO_REDACT = {CONF_PIN, CONF_MAC, CONF_DEV_ID}
# what identifies the unit, its owner's network or its place in it
TO_REDACT_DATA = {
    "device_id",
    "serial_no",
    "service_code",
    "ssid",
    "ip",
    "ble_mac",
    "wifi_mac",
    "gateway",
    "gateway_mac",
}


async def async_get_config_entry_diagnostics(
    _: HomeAssistant, config_entry: BlancoUnitConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    coordinator: BlancoUnitCoordinator = config_entry.runtime_data

    return {
        "config_entry_data": async_redact_data(dict(config_entry.data), TO_REDACT),
        "blanco_unit_data": async_redact_data(asdict(coordinator.data), TO_REDACT_DATA),
    }
