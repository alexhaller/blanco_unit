"""Number entities to define properties that can be changed for Blanco Unit BLE entities."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from homeassistant.components.number import (
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.const import EntityCategory, UnitOfVolume
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import BlancoUnitConfigEntry
from .base import BlancoUnitBaseEntity
from .coordinator import BlancoUnitCoordinator
from .data import BlancoUnitData, required

# Writes go to the device one at a time
PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class BlancoUnitNumberEntityDescription(NumberEntityDescription):
    """Describes a Blanco Unit number."""

    value_fn: Callable[[BlancoUnitData], int]
    set_fn: Callable[[BlancoUnitCoordinator, int], Awaitable[None]]


NUMBERS: tuple[BlancoUnitNumberEntityDescription, ...] = (
    BlancoUnitNumberEntityDescription(
        key="calibration_still",
        mode=NumberMode.BOX,
        native_min_value=1,
        native_max_value=1000,
        native_step=1,
        icon="mdi:water",
        entity_category=EntityCategory.CONFIG,
        native_unit_of_measurement=UnitOfVolume.MILLILITERS,
        value_fn=lambda data: required(data.settings).calib_still_wtr,
        set_fn=lambda coordinator, value: coordinator.set_calibration_still(value),
    ),
    BlancoUnitNumberEntityDescription(
        key="calibration_soda",
        mode=NumberMode.BOX,
        native_min_value=1,
        native_max_value=1000,
        native_step=1,
        icon="mdi:cup-water",
        entity_category=EntityCategory.CONFIG,
        native_unit_of_measurement=UnitOfVolume.MILLILITERS,
        value_fn=lambda data: required(data.settings).calib_soda_wtr,
        set_fn=lambda coordinator, value: coordinator.set_calibration_soda(value),
    ),
)


async def async_setup_entry(
    _: HomeAssistant,
    config_entry: BlancoUnitConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Number entities for calibration."""
    coordinator: BlancoUnitCoordinator = config_entry.runtime_data

    async_add_entities(
        BlancoUnitNumber(coordinator, description) for description in NUMBERS
    )


class BlancoUnitNumber(BlancoUnitBaseEntity, NumberEntity):
    """Number for one setting of the Blanco Unit."""

    entity_description: BlancoUnitNumberEntityDescription

    def __init__(
        self,
        coordinator: BlancoUnitCoordinator,
        description: BlancoUnitNumberEntityDescription,
    ) -> None:
        """Initialize the number from its description."""
        self.entity_description = description
        self._attr_unique_id = description.key
        self._attr_translation_key = description.key
        super().__init__(coordinator)

    @property
    def native_value(self) -> float:
        """Return the state of the entity."""
        return self.entity_description.value_fn(self.coordinator.data)

    async def async_set_native_value(self, value: float) -> None:
        """Set the value from the UI."""
        await self.entity_description.set_fn(self.coordinator, int(value))
