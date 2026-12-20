"""Integration for a Blanco Unit via BLE."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from bleak.backends.device import BLEDevice
from bleak.exc import BleakError
from homeassistant.components import bluetooth
from homeassistant.components.bluetooth import (
    BluetoothChange,
    BluetoothScanningMode,
    BluetoothServiceInfoBleak,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback, split_entity_id
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    ConfigEntryNotReady,
    HomeAssistantError,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import IntegrationNotFound, async_get_integration

from .client import (
    BlancoUnitClientError,
    establish_validated_connection,
    validate_pin,
)
from .const import (
    BLE_CALLBACK,
    CONF_DEV_ID,
    CONF_LEGACY_ENTRY_ID,
    CONF_MAC,
    CONF_PIN,
    DOMAIN,
    LEGACY_DOMAIN,
    RANDOM_MAC_PLACEHOLDER,
    SERVICE_UUID,
)
from .coordinator import BlancoUnitCoordinator
from .services import async_setup_services

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
]

type BlancoUnitConfigEntry = ConfigEntry[BlancoUnitCoordinator]

# Keys of the temperature selects up to v3.1, number entities since v3.2
TEMPERATURE_SELECT_KEYS = ("temperature", "heating_temperature")
ISSUE_TEMPERATURE_SELECTS_REPLACED = "temperature_selects_replaced"

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the services."""
    async_setup_services(hass)

    if not hass.config_entries.async_entries(LEGACY_DOMAIN):
        return True
    try:
        await async_get_integration(hass, LEGACY_DOMAIN)
    except IntegrationNotFound:
        return True
    # The old version (or Nailik/blanco_unit) is still installed: it would drive
    # the same unit, and entities of a loaded integration cannot move.
    _LOGGER.error(
        "Remove the old custom_components/%s folder and restart before taking "
        "its entries over to %s",
        LEGACY_DOMAIN,
        DOMAIN,
    )
    return True


async def _async_adopt_legacy_entry(
    hass: HomeAssistant, entry: BlancoUnitConfigEntry
) -> None:
    """Move the device and entities of the old entry this one was created from.

    The config flow only creates such an entry after the user confirmed it. This
    runs before the platforms are set up, so the entities are found under their
    old entity IDs and keep their history, dashboards and automations.
    """
    legacy_entry_id = entry.data.get(CONF_LEGACY_ENTRY_ID)
    if legacy_entry_id is None:
        return
    legacy = hass.config_entries.async_get_entry(legacy_entry_id)
    if legacy is not None and legacy.domain == LEGACY_DOMAIN:
        await _async_move_legacy_entry(hass, legacy, entry)
    hass.config_entries.async_update_entry(
        entry,
        data={
            key: value
            for key, value in entry.data.items()
            if key != CONF_LEGACY_ENTRY_ID
        },
    )


async def _async_move_legacy_entry(
    hass: HomeAssistant, legacy: ConfigEntry, entry: BlancoUnitConfigEntry
) -> None:
    """Move the device and entities of an old entry, then remove it."""

    # Entities first: moving the device off the old entry removes every entity
    # on it that still belongs to that entry.
    entity_registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(entity_registry, legacy.entry_id):
        entity_registry.async_update_entity_platform(
            entity.entity_id, DOMAIN, new_config_entry_id=entry.entry_id
        )

    device_registry = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(device_registry, legacy.entry_id):
        device_registry.async_update_device(
            device.id,
            new_config_entry_id=entry.entry_id,
            new_identifiers={
                (DOMAIN if domain == LEGACY_DOMAIN else domain, identifier)
                for domain, identifier in device.identifiers
            },
        )

    await hass.config_entries.async_remove(legacy.entry_id)
    _LOGGER.info("Migrated %s from %s to %s", entry.title, LEGACY_DOMAIN, DOMAIN)


async def _async_migrate_unique_ids(
    hass: HomeAssistant, entry: BlancoUnitConfigEntry
) -> None:
    """Prefix unique IDs from before v3.1 with the unit's; entity IDs stay."""
    prefix = f"{entry.unique_id}_"

    @callback
    def _migrate(entity: er.RegistryEntry) -> dict[str, Any] | None:
        if entity.unique_id.startswith(prefix):
            return None
        return {"new_unique_id": prefix + entity.unique_id}

    await er.async_migrate_entries(hass, entry.entry_id, _migrate)


@callback
def _async_migrate_device_identifier(
    hass: HomeAssistant, entry: BlancoUnitConfigEntry
) -> None:
    """Identify the unit's device by the entry's unique ID instead of its address.

    Up to v3.1 the device was identified by the address the unit was found at.
    That address changes for a unit with a random MAC, and each new one created
    another device. Keeps the device's ID, area, name and entities. Runs on
    every setup and does nothing once the device carries the unique ID.
    """
    if entry.unique_id is None:
        return
    device_registry = dr.async_get(hass)
    stable = (DOMAIN, entry.unique_id)
    if device_registry.async_get_device_by_identifier(stable, entry.entry_id):
        return
    devices = [
        device
        for device in dr.async_entries_for_config_entry(device_registry, entry.entry_id)
        if any(domain == DOMAIN for domain, _ in device.identifiers)
    ]
    if not devices:
        return
    # A unit with a random MAC may have left a device per address behind; its
    # entities moved along to the newest one, which is the one the user sees.
    entity_registry = er.async_get(hass)
    device = max(
        devices,
        key=lambda device: (
            len(
                er.async_entries_for_device(
                    entity_registry, device.id, include_disabled_entities=True
                )
            ),
            device.modified_at,
        ),
    )
    try:
        device_registry.async_update_device(
            device.id,
            new_identifiers={
                identifier
                for identifier in device.identifiers
                if identifier[0] != DOMAIN
            }
            | {stable},
        )
    except dr.DeviceIdentifierCollisionError:
        _LOGGER.warning(
            "Device of %s keeps its address as identifier: %s is taken",
            entry.title,
            stable,
        )


@callback
def _async_replace_temperature_selects(
    hass: HomeAssistant, entry: BlancoUnitConfigEntry
) -> None:
    """Replace the registry entries of the temperature selects by numbers.

    The temperatures are number entities since v3.2. An entity cannot change
    its domain, so the select entries go and the number entries are created
    with the same unique ID and object ID: select.x becomes number.x, with the
    user's name, icon, area, labels and disabled or hidden state. A repair
    issue names the entity IDs that changed. Runs on every setup and does
    nothing once no select is left, also for entries taken over from v2.
    """
    registry = er.async_get(hass)
    replaced: list[str] = []
    for key in TEMPERATURE_SELECT_KEYS:
        unique_id = f"{entry.unique_id}_{key}"
        if (
            select_id := registry.async_get_entity_id(
                Platform.SELECT, DOMAIN, unique_id
            )
        ) is None or (select := registry.async_get(select_id)) is None:
            continue
        registry.async_remove(select_id)
        number = registry.async_get_or_create(
            Platform.NUMBER,
            DOMAIN,
            unique_id,
            config_entry=entry,
            device_id=select.device_id,
            suggested_object_id=split_entity_id(select_id)[1],
            disabled_by=select.disabled_by,
            hidden_by=select.hidden_by,
        )
        number = registry.async_update_entity(
            number.entity_id,
            aliases=select.aliases,
            area_id=select.area_id,
            categories=select.categories,
            icon=select.icon,
            labels=select.labels,
            name=select.name,
        )
        replaced.append(f"- `{select_id}` → `{number.entity_id}`")
    if not replaced:
        return
    _LOGGER.info("Replaced the temperature selects of %s by numbers", entry.title)
    ir.async_create_issue(
        hass,
        DOMAIN,
        f"{ISSUE_TEMPERATURE_SELECTS_REPLACED}_{entry.entry_id}",
        config_entry_id=entry.entry_id,
        is_fixable=True,
        is_persistent=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key=ISSUE_TEMPERATURE_SELECTS_REPLACED,
        translation_placeholders={"name": entry.title, "entities": "\n".join(replaced)},
    )


def _is_random_mac(config_entry: BlancoUnitConfigEntry) -> bool:
    """Check if config entry has a randomized MAC address."""
    return config_entry.data.get(CONF_MAC) == RANDOM_MAC_PLACEHOLDER


@dataclass(frozen=True)
class UnitScanResult:
    """Outcome of looking for a unit among the devices that advertise the service.

    device is None if no reachable unit accepted the PIN and has the expected
    device ID; pin_rejected then tells whether a unit rejected the PIN.
    """

    device: BLEDevice | None
    pin_rejected: bool = False


async def async_scan_for_unit(
    hass: HomeAssistant, pin: str, expected_dev_id: str
) -> UnitScanResult:
    """Find a unit by its device ID, for units whose MAC address changes.

    Uses the shared HA BLE scanner to look for devices that advertise the
    Blanco Unit service UUID, sorts them by RSSI (closest first), and connects
    to each one to compare its device ID.
    """
    scanner = bluetooth.async_get_scanner(hass)
    discovered = scanner.discovered_devices_and_advertisement_data

    # Filter by SERVICE_UUID and sort by RSSI (closest first)
    candidates: list[tuple[BLEDevice, int]] = []
    for device, adv_data in discovered.values():
        if SERVICE_UUID in adv_data.service_uuids:
            candidates.append((device, adv_data.rssi))
    candidates.sort(key=lambda item: item[1], reverse=True)

    _LOGGER.debug(
        "Random MAC scan: found %d candidates with UUID %s",
        len(candidates),
        SERVICE_UUID,
    )

    had_auth_failure = False

    for device, rssi in candidates:
        _LOGGER.debug("Random MAC scan: trying %s (RSSI: %s)", device.address, rssi)
        client = None
        try:
            client, result = await establish_validated_connection(
                device, lambda client: validate_pin(client, pin)
            )

            if not result.is_valid:
                _LOGGER.debug("Random MAC scan: PIN rejected by %s", device.address)
                had_auth_failure = True
                continue

            if result.dev_id == expected_dev_id:
                _LOGGER.debug(
                    "Random MAC scan: matched device %s (dev_id: %s)",
                    device.address,
                    result.dev_id,
                )
                return UnitScanResult(device)

            _LOGGER.debug(
                "Random MAC scan: dev_id mismatch on %s (got %s, expected %s)",
                device.address,
                result.dev_id,
                expected_dev_id,
            )
        except (BleakError, BlancoUnitClientError, OSError, TimeoutError):
            _LOGGER.debug(
                "Random MAC scan: connection failed for %s",
                device.address,
                exc_info=True,
            )
        finally:
            if client is not None and client.is_connected:
                await client.disconnect()

    return UnitScanResult(None, pin_rejected=had_auth_failure)


async def _find_device_by_scanning(
    hass: HomeAssistant, pin: str, expected_dev_id: str
) -> BLEDevice:
    """Find the unit of a random MAC entry for its setup.

    Raises:
        ConfigEntryNotReady: No devices with the correct UUID were found.
        ConfigEntryAuthFailed: Devices were found but none matched PIN + dev_id.
    """
    result = await async_scan_for_unit(hass, pin, expected_dev_id)
    if result.device is not None:
        return result.device

    if result.pin_rejected:
        raise ConfigEntryAuthFailed(
            translation_domain=DOMAIN,
            translation_key="error_invalid_authentication",
        )

    raise ConfigEntryNotReady(
        translation_domain=DOMAIN,
        translation_key="error_device_not_found",
    )


def _unregister_retry_callback(
    hass: HomeAssistant, config_entry: BlancoUnitConfigEntry
) -> None:
    """Drop the retry callback of an earlier setup attempt, if there is one."""
    entry_data = hass.data.get(DOMAIN, {}).get(config_entry.entry_id, {})
    if unregister_ble_callback := entry_data.pop(BLE_CALLBACK, None):
        _LOGGER.debug("unregister_ble_callback")
        unregister_ble_callback()


def _register_retry_callback(
    hass: HomeAssistant, config_entry: BlancoUnitConfigEntry
) -> None:
    """Register a BLE callback to retry setup when device appears."""
    random_mac = _is_random_mac(config_entry)

    def _available_callback(
        info: BluetoothServiceInfoBleak, _change: BluetoothChange
    ) -> None:
        if random_mac:
            _LOGGER.debug("Random MAC: device with UUID discovered at %s", info.address)
        else:
            _LOGGER.debug("%s is discovered again", info.address)
        hass.async_create_task(hass.config_entries.async_reload(config_entry.entry_id))

    _LOGGER.debug(
        "async_setup_entry async_register_callback (random_mac=%s)", random_mac
    )

    if random_mac:
        # For random MAC, listen for any device advertising our service UUID
        unregister_ble_callback = bluetooth.async_register_callback(
            hass,
            _available_callback,
            {"service_uuid": SERVICE_UUID, "connectable": True},
            BluetoothScanningMode.ACTIVE,
        )
    else:
        # For static MAC, listen for the specific address
        unregister_ble_callback = bluetooth.async_register_callback(
            hass,
            _available_callback,
            {"address": config_entry.data[CONF_MAC], "connectable": True},
            BluetoothScanningMode.ACTIVE,
        )

    hass.data[DOMAIN][config_entry.entry_id][BLE_CALLBACK] = unregister_ble_callback


async def _resolve_device(
    hass: HomeAssistant, config_entry: BlancoUnitConfigEntry
) -> BLEDevice:
    """Resolve the BLE device, handling both static and random MAC cases.

    Raises:
        ConfigEntryNotReady: Device not found.
        ConfigEntryAuthFailed: Device found but PIN/dev_id mismatch (random MAC only).
    """
    if _is_random_mac(config_entry):
        _LOGGER.debug("async_setup_entry: random MAC, scanning for device")
        return await _find_device_by_scanning(
            hass,
            pin=str(config_entry.data[CONF_PIN]).zfill(5),
            expected_dev_id=config_entry.data[CONF_DEV_ID],
        )

    device = bluetooth.async_ble_device_from_address(
        hass=hass,
        address=config_entry.data[CONF_MAC],
        connectable=True,
    )

    if device is None:
        _LOGGER.debug("async_setup_entry device not found")
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="error_device_not_found",
        )

    return device


async def async_setup_entry(
    hass: HomeAssistant, config_entry: BlancoUnitConfigEntry
) -> bool:
    """Set up Blanco Unit Integration from a config entry."""
    await _async_adopt_legacy_entry(hass, config_entry)
    await _async_migrate_unique_ids(hass, config_entry)
    _async_migrate_device_identifier(hass, config_entry)
    _async_replace_temperature_selects(hass, config_entry)
    _LOGGER.debug("async_setup_entry called with config_entry: %s", config_entry)

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN].setdefault(config_entry.entry_id, {})
    # Home Assistant does not unload an entry whose setup failed, so the
    # callback of that attempt is still registered when setup is retried
    _unregister_retry_callback(hass, config_entry)

    try:
        device = await _resolve_device(hass, config_entry)
    except ConfigEntryNotReady:
        _register_retry_callback(hass, config_entry)
        raise

    coordinator = BlancoUnitCoordinator(
        hass=hass,
        config_entry=config_entry,
        device=device,
    )
    config_entry.runtime_data = coordinator

    try:
        await coordinator.async_config_entry_first_refresh()
    except ConfigEntryAuthFailed as err:
        _LOGGER.debug("async_setup_entry ConfigEntryAuthFailed %s", str(err))
        # setup is retried with a new coordinator: release this one
        await coordinator.unload()
        raise
    except HomeAssistantError as err:
        _LOGGER.debug("async_setup_entry HomeAssistantError %s", str(err))
        await coordinator.unload()
        raise ConfigEntryNotReady(
            translation_domain=err.translation_domain,
            translation_key=err.translation_key,
            translation_placeholders=err.translation_placeholders,
        ) from err
    except Exception as err:
        _LOGGER.debug("async_setup_entry Exception %s", str(err))
        await coordinator.unload()
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="error_unknown",
            translation_placeholders={"error": repr(err)},
        ) from err

    await hass.config_entries.async_forward_entry_setups(config_entry, PLATFORMS)

    return True


async def async_unload_entry(
    hass: HomeAssistant, config_entry: BlancoUnitConfigEntry
) -> bool:
    """Unload a config entry."""
    _LOGGER.debug("async_unload_entry")

    _unregister_retry_callback(hass, config_entry)

    if unload_ok := await hass.config_entries.async_unload_platforms(
        config_entry, PLATFORMS
    ):
        coordinator: BlancoUnitCoordinator = config_entry.runtime_data
        await coordinator.unload()
        if not _is_random_mac(config_entry):
            bluetooth.async_rediscover_address(hass, config_entry.data[CONF_MAC])

    return unload_ok
