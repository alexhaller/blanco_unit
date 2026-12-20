"""Binary sensor entities to define properties for Blanco Unit BLE entities."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import BlancoUnitConfigEntry
from .base import BlancoUnitBaseEntity
from .const import DEVICE_TYPE_CHOICE_ALL
from .coordinator import BlancoUnitCoordinator
from .data import BlancoUnitData, required

# Main controller status bitmask constants (CHOICE.All)
# Base state (bits 8 + 16) = 65792 is always set when device is running
STATUS_BIT_HEATER = 0x2000  # Bit 13 (8192) - Boiler heater element active
STATUS_BIT_COMPRESSOR = 0x4000  # Bit 14 (16384) - Cooling compressor active


# Read-only: the coordinator already serializes the BLE traffic
PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class BlancoUnitBinarySensorEntityDescription(BinarySensorEntityDescription):
    """Describes a Blanco Unit binary sensor."""

    is_on_fn: Callable[[BlancoUnitData], bool]
    choice_all_only: bool = False


BINARY_SENSORS: tuple[BlancoUnitBinarySensorEntityDescription, ...] = (
    # The icon depends on the state and comes from icons.json
    BlancoUnitBinarySensorEntityDescription(
        key="connection",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=lambda data: data.connected,
    ),
    BlancoUnitBinarySensorEntityDescription(
        key="water_dispensing",
        icon="mdi:water-pump",
        is_on_fn=lambda data: required(data.status).wtr_disp_active,
    ),
    BlancoUnitBinarySensorEntityDescription(
        key="firmware_update",
        device_class=BinarySensorDeviceClass.UPDATE,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:update",
        is_on_fn=lambda data: required(data.status).firm_upd_avlb,
    ),
    BlancoUnitBinarySensorEntityDescription(
        key="cloud_connection",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:cloud",
        is_on_fn=lambda data: required(data.wifi_info).cloud_connect,
    ),
    # CHOICE.All binary sensors (decoded from main_controller_status).
    # Heater and compressor never run simultaneously (load management).
    BlancoUnitBinarySensorEntityDescription(
        key="heater_active",
        device_class=BinarySensorDeviceClass.RUNNING,
        icon="mdi:fire",
        is_on_fn=lambda data: bool(
            required(data.status).main_controller_status & STATUS_BIT_HEATER
        ),
        choice_all_only=True,
    ),
    BlancoUnitBinarySensorEntityDescription(
        key="compressor_active",
        device_class=BinarySensorDeviceClass.RUNNING,
        icon="mdi:snowflake",
        is_on_fn=lambda data: bool(
            required(data.status).main_controller_status & STATUS_BIT_COMPRESSOR
        ),
        choice_all_only=True,
    ),
)


async def async_setup_entry(
    _: HomeAssistant,
    config_entry: BlancoUnitConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the binary sensors."""
    coordinator: BlancoUnitCoordinator = config_entry.runtime_data
    choice_all = coordinator.data.device_type == DEVICE_TYPE_CHOICE_ALL

    async_add_entities(
        BlancoUnitBinarySensor(coordinator, description)
        for description in BINARY_SENSORS
        if choice_all or not description.choice_all_only
    )


class BlancoUnitBinarySensor(BlancoUnitBaseEntity, BinarySensorEntity):
    """Binary sensor for one state of the Blanco Unit."""

    entity_description: BlancoUnitBinarySensorEntityDescription

    def __init__(
        self,
        coordinator: BlancoUnitCoordinator,
        description: BlancoUnitBinarySensorEntityDescription,
    ) -> None:
        """Initialize the binary sensor from its description."""
        self.entity_description = description
        self._attr_unique_id = description.key
        self._attr_translation_key = description.key
        super().__init__(coordinator)

    @property
    def is_on(self) -> bool:
        """Return the state of the binary sensor."""
        return self.entity_description.is_on_fn(self.coordinator.data)
