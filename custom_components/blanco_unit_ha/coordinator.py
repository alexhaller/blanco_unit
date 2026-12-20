"""Coordinator for Blanco Unit BLE integration in order to communicate with client."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import replace
from datetime import timedelta
from typing import Any

from bleak.backends.device import BLEDevice
from bleak_retry_connector import BleakConnectionError, BleakNotFoundError
from homeassistant.components import bluetooth
from homeassistant.components.bluetooth import (
    BluetoothChange,
    BluetoothScanningMode,
    BluetoothServiceInfoBleak,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    HomeAssistantError,
    ServiceValidationError,
)
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .client import BlancoUnitAuthenticationError, BlancoUnitBluetoothClient
from .const import CONF_MAC, CONF_PIN, DOMAIN, RANDOM_MAC_PLACEHOLDER, SERVICE_UUID
from .data import BlancoUnitData, BlancoUnitSettings, BlancoUnitWifiNetwork

_LOGGER = logging.getLogger(__name__)


def _error_translation(err: Exception) -> dict[str, Any]:
    """Return the translated message for a failed request to the unit."""
    if isinstance(err, (BleakConnectionError, BleakNotFoundError)):
        return {
            "translation_domain": DOMAIN,
            "translation_key": "error_device_not_found",
        }
    return {
        "translation_domain": DOMAIN,
        "translation_key": "error_unknown",
        "translation_placeholders": {"error": repr(err)},
    }


class BlancoUnitCoordinator(DataUpdateCoordinator[BlancoUnitData]):
    """Blanco Unit BLE coordinator."""

    config_entry: ConfigEntry

    # -------------------------------
    # region Setup
    # -------------------------------

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: ConfigEntry,
        device: BLEDevice,
    ) -> None:
        """Initialize coordinator and setup client."""
        _LOGGER.debug("Startup coordinator for %s", config_entry.data[CONF_MAC])

        # Store setup data
        self.address = device.address
        self.mac_address = config_entry.data[CONF_MAC]
        self._random_mac = self.mac_address == RANDOM_MAC_PLACEHOLDER

        # Create client
        self._client = BlancoUnitBluetoothClient(
            pin=str(config_entry.data[CONF_PIN]).zfill(5),
            device=device,
            connection_callback=self._connection_changed,
        )

        # Initialise DataUpdateCoordinator
        # Water dispenser - update more frequently than motion mount (1 minute vs 5 minutes)
        super().__init__(
            hass,
            _LOGGER,
            name=config_entry.title,
            config_entry=config_entry,
            update_interval=timedelta(minutes=1),
        )

        # Setup listeners

        self._unsub_unavailable_update_listener = bluetooth.async_track_unavailable(
            hass, self._unavailable_callback, self.address, connectable=True
        )
        if self._random_mac:
            # For random MAC, listen for any device advertising our service UUID
            self._unsub_available_update_listener = bluetooth.async_register_callback(
                hass,
                self._available_callback,
                {"service_uuid": SERVICE_UUID, "connectable": True},
                BluetoothScanningMode.ACTIVE,
            )
        else:
            self._unsub_available_update_listener = bluetooth.async_register_callback(
                hass,
                self._available_callback,
                {"address": self.address, "connectable": True},
                BluetoothScanningMode.ACTIVE,
            )

        _LOGGER.debug("Coordinator startup finished (random_mac=%s)", self._random_mac)

    def _available_callback(
        self, info: BluetoothServiceInfoBleak, change: BluetoothChange
    ) -> None:
        _LOGGER.debug("%s is discovered again", info.address)
        self.hass.async_create_task(self.async_request_refresh())  # load the data

    def _unavailable_callback(self, info: BluetoothServiceInfoBleak) -> None:
        _LOGGER.debug("%s is no longer seen", info.address)
        self._set_unavailable()

    async def unload(self) -> None:
        """Disconnect and unload."""
        _LOGGER.debug("unload coordinator")
        self._unsub_unavailable_update_listener()
        self._unsub_available_update_listener()
        await self._client.disconnect()

    async def refresh_data(self) -> None:
        """Load data from client."""
        await self.async_request_refresh()

    # -------------------------------
    # region Control
    # -------------------------------

    async def disconnect(self) -> None:
        """Disconnect from client."""
        await self._call(self._client.disconnect)

    async def set_temperature(self, cooling_celsius: int) -> None:
        """Set target cooling temperature (4-10°C)."""
        await self._write_setting(
            self._client.set_temperature,
            cooling_celsius,
            ("not_saved_temperature", lambda settings: settings.set_point_cooling),
        )

    async def set_heating_temperature(self, heating_celsius: int) -> None:
        """Set target heating temperature (60-100°C, CHOICE.All only)."""
        await self._write_setting(
            self._client.set_heating_temperature,
            heating_celsius,
            (
                "not_saved_heating_temperature",
                lambda settings: settings.set_point_heating,
            ),
        )

    async def set_water_hardness(self, level: int) -> None:
        """Set water hardness level (1-9)."""
        await self._write_setting(
            self._client.set_water_hardness,
            level,
            ("not_saved_water_hardness", lambda settings: settings.wtr_hardness),
        )

    async def dispense_water(self, amount_ml: int, co2_intensity: int) -> None:
        """Dispense water with specified amount and CO2 intensity."""
        await self._command(self._client.dispense_water, amount_ml, co2_intensity)
        await self.async_request_refresh()

    async def change_pin(self, new_pin: str) -> None:
        """Change the device PIN."""
        if not await self._call(self._client.change_pin, new_pin):
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="pin_change_rejected"
            )
        # Disconnect after PIN change as reconnection with new PIN is needed
        await self.disconnect()

    async def set_calibration_still(self, amount: int) -> None:
        """Set calibration for still water."""
        await self._write_setting(self._client.set_calibration_still, amount)

    async def set_calibration_soda(self, amount: int) -> None:
        """Set calibration for soda water."""
        await self._write_setting(self._client.set_calibration_soda, amount)

    async def _write_setting(
        self,
        write: Callable[[int], Awaitable[bool]],
        value: int,
        verify: tuple[str, Callable[[BlancoUnitSettings], int]] | None = None,
    ) -> None:
        """Write a setting, read the settings back and check the unit took it.

        verify names the error for a value the unit did not save and how to
        read that value from the settings.
        """
        accepted = await self._call(write, value)
        settings: BlancoUnitSettings = await self._call(self._client.get_settings)
        self.async_set_updated_data(replace(self.data, settings=settings))
        if verify is not None:
            translation_key, read_back = verify
            if (actual := read_back(settings)) != value:
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key=translation_key,
                    translation_placeholders={
                        "expected": str(value),
                        "actual": str(actual),
                    },
                )
        if not accepted:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="command_rejected"
            )

    # -------------------------------
    # region Notifications
    # -------------------------------

    def _connection_changed(self, connected: bool) -> None:
        if self.data is not None:
            self.async_set_updated_data(replace(self.data, connected=connected))

    # -------------------------------
    # region WiFi & Device Management
    # -------------------------------

    async def scan_wifi_networks(self) -> list[BlancoUnitWifiNetwork]:
        """Scan for available WiFi networks."""
        return await self._call(self._client.scan_wifi_networks)

    async def connect_wifi(self, ssid: str, password: str) -> None:
        """Connect the device to a WiFi network."""
        await self._command(self._client.connect_wifi, ssid, password)
        await self._wait_for_ble_disconnect_and_reconnect()

    async def disconnect_wifi(self) -> None:
        """Disconnect the device from WiFi."""
        await self._command(self._client.disconnect_wifi)
        await self._wait_for_ble_disconnect_and_reconnect()

    async def allow_cloud_services(self, rca_id: str = "") -> None:
        """Allow cloud services (Freigabe)."""
        await self._command(self._client.allow_cloud_services, rca_id)

    async def factory_reset(self) -> None:
        """Perform a full software reset of the device."""
        await self._command(self._client.factory_reset)
        await self.refresh_data()

    async def _wait_for_ble_disconnect_and_reconnect(self) -> None:
        """Wait for BLE device to disconnect, then trigger reconnect."""
        for _ in range(10):  # poll every 1s
            if not self._client.is_connected:
                break
            await asyncio.sleep(1)
        else:
            _LOGGER.warning("BLE device did not disconnect within 10s timeout")
        await self.async_request_refresh()

    # -------------------------------
    # region Testing
    # -------------------------------

    async def test_protocol_parameters(
        self, evt_type: int, ctrl: int | None = None, pars: dict[str, Any] | None = None
    ) -> dict[str, Any] | None:
        """Test protocol parameters by sending a custom event."""
        return await self._call(
            self._client.test_protocol_parameters, evt_type, ctrl, pars
        )

    # -------------------------------
    # region internal
    # -------------------------------

    async def _async_update_data(self) -> BlancoUnitData:
        """Fetch data from device."""
        try:
            return BlancoUnitData(
                system_info=await self._client.get_system_info(),
                settings=await self._client.get_settings(),
                status=await self._client.get_status(),
                identity=await self._client.get_device_identity(),
                wifi_info=await self._client.get_wifi_info(),
                connected=self._client.is_connected,
                available=True,
                device_id=self._client.device_id or "",
                device_type=self._client.device_type,
            )
        except BlancoUnitAuthenticationError as err:
            self._set_unavailable()
            # reraise auth issues
            _LOGGER.debug("_async_update_data ConfigEntryAuthFailed %s", str(err))
            raise ConfigEntryAuthFailed from err
        except Exception as err:
            _LOGGER.debug("_async_update_data Exception %s", repr(err))
            # a refused connection alone does not mean the unit is gone
            if not isinstance(err, BleakConnectionError):
                self._set_unavailable()
            # Device unreachable → tell HA gracefully
            raise UpdateFailed(**_error_translation(err)) from err

    async def _call(self, func: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        """Execute a BLE client call safely."""
        try:
            return await func(*args, **kwargs)
        except BlancoUnitAuthenticationError as err:
            _LOGGER.debug("_call authentication failed %s", str(err))
            # ConfigEntryAuthFailed only starts reauth when a poll raises it
            self.config_entry.async_start_reauth(self.hass)
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="error_invalid_authentication",
            ) from err
        except Exception as err:
            _LOGGER.debug("_call Exception %s", repr(err))
            self._set_unavailable()
            raise HomeAssistantError(**_error_translation(err)) from err

    async def _command(self, func: Callable[..., Awaitable[bool]], *args: Any) -> None:
        """Send a command and fail if the unit does not acknowledge it."""
        if not await self._call(func, *args):
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="command_rejected"
            )

    def _set_unavailable(self) -> None:
        _LOGGER.debug("_set_unavailable with data %s", str(self.data))
        # trigger rediscovery for the device (only for static MAC)
        if not self._random_mac:
            bluetooth.async_rediscover_address(self.hass, self.mac_address)
        if self.data is None:  # may be called before data is available
            return
        # tell HA to refresh all entities
        self.async_set_updated_data(replace(self.data, available=False))
