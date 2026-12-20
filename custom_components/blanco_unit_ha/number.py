"""Number entities to define properties that can be changed for Blanco Unit BLE entities."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.const import EntityCategory, UnitOfTemperature, UnitOfVolume
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import BlancoUnitConfigEntry
from .base import BlancoUnitBaseEntity
from .const import DEVICE_TYPE_CHOICE_ALL
from .coordinator import BlancoUnitCoordinator
from .data import BlancoUnitData, required

# Writes go to the device one at a time
PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class BlancoUnitNumberEntityDescription(NumberEntityDescription):
    """Describes a Blanco Unit number."""

    value_fn: Callable[[BlancoUnitData], int]
    set_fn: Callable[[BlancoUnitCoordinator, int], Awaitable[None]]
    # how a value from Home Assistant becomes the whole number the unit takes
    to_device: Callable[[float], int] = int
    available_fn: Callable[[BlancoUnitData], bool] = lambda _: True
    choice_all_only: bool = False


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
    # The temperatures were selects up to v3.1, see
    # _async_replace_temperature_selects. Home Assistant converts them for a
    # Fahrenheit system: rounding back hits the Celsius degree that was meant.
    BlancoUnitNumberEntityDescription(
        key="temperature",
        native_min_value=4,
        native_max_value=10,
        native_step=1,
        device_class=NumberDeviceClass.TEMPERATURE,
        entity_category=EntityCategory.CONFIG,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=lambda data: required(data.settings).set_point_cooling,
        set_fn=lambda coordinator, value: coordinator.set_temperature(value),
        to_device=round,
    ),
    BlancoUnitNumberEntityDescription(
        key="heating_temperature",
        native_min_value=60,
        native_max_value=100,
        native_step=1,
        device_class=NumberDeviceClass.TEMPERATURE,
        entity_category=EntityCategory.CONFIG,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=lambda data: required(data.settings).set_point_heating,
        set_fn=lambda coordinator, value: coordinator.set_heating_temperature(value),
        to_device=round,
        available_fn=lambda data: required(data.settings).set_point_heating > 0,
        choice_all_only=True,
    ),
)


async def async_setup_entry(
    _: HomeAssistant,
    config_entry: BlancoUnitConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Number entities for calibration and temperatures."""
    coordinator: BlancoUnitCoordinator = config_entry.runtime_data
    choice_all = coordinator.data.device_type == DEVICE_TYPE_CHOICE_ALL

    async_add_entities(
        BlancoUnitNumber(coordinator, description)
        for description in NUMBERS
        if choice_all or not description.choice_all_only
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
    def available(self) -> bool:
        """Set availability if the device supports the setting."""
        return super().available and self.entity_description.available_fn(
            self.coordinator.data
        )

    @property
    def native_value(self) -> float:
        """Return the state of the entity."""
        return self.entity_description.value_fn(self.coordinator.data)

    async def async_set_native_value(self, value: float) -> None:
        """Set the value from the UI."""
        await self.entity_description.set_fn(
            self.coordinator, self.entity_description.to_device(value)
        )
