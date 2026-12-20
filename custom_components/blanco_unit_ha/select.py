"""Select entities to define properties for Blanco Unit BLE entities."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Final

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import EntityCategory, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import BlancoUnitConfigEntry
from .base import BlancoUnitBaseEntity
from .const import DEVICE_TYPE_CHOICE_ALL
from .coordinator import BlancoUnitCoordinator
from .data import BlancoUnitData, required

_COOLING_OPTIONS: Final = ["4", "5", "6", "7", "8", "9", "10"]
_HEATING_OPTIONS: Final = [str(t) for t in range(60, 101)]
_HARDNESS_OPTIONS: Final = ["1", "2", "3", "4", "5", "6", "7", "8", "9"]


# Writes go to the device one at a time
PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class BlancoUnitSelectEntityDescription(SelectEntityDescription):
    """Describes a Blanco Unit select."""

    value_fn: Callable[[BlancoUnitData], int]
    set_fn: Callable[[BlancoUnitCoordinator, int], Awaitable[None]]
    available_fn: Callable[[BlancoUnitData], bool] = lambda _: True
    choice_all_only: bool = False


SELECTS: tuple[BlancoUnitSelectEntityDescription, ...] = (
    BlancoUnitSelectEntityDescription(
        key="temperature",
        options=_COOLING_OPTIONS,
        device_class=SensorDeviceClass.TEMPERATURE,
        entity_category=EntityCategory.CONFIG,
        unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=lambda data: required(data.settings).set_point_cooling,
        set_fn=lambda coordinator, value: coordinator.set_temperature(value),
    ),
    BlancoUnitSelectEntityDescription(
        key="water_hardness",
        options=_HARDNESS_OPTIONS,
        icon="mdi:water-opacity",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda data: required(data.settings).wtr_hardness,
        set_fn=lambda coordinator, value: coordinator.set_water_hardness(value),
    ),
    BlancoUnitSelectEntityDescription(
        key="heating_temperature",
        options=_HEATING_OPTIONS,
        device_class=SensorDeviceClass.TEMPERATURE,
        entity_category=EntityCategory.CONFIG,
        unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=lambda data: required(data.settings).set_point_heating,
        set_fn=lambda coordinator, value: coordinator.set_heating_temperature(value),
        available_fn=lambda data: required(data.settings).set_point_heating > 0,
        choice_all_only=True,
    ),
)


async def async_setup_entry(
    _: HomeAssistant,
    config_entry: BlancoUnitConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Selectors for temperature and water hardness."""
    coordinator: BlancoUnitCoordinator = config_entry.runtime_data
    choice_all = coordinator.data.device_type == DEVICE_TYPE_CHOICE_ALL

    async_add_entities(
        BlancoUnitSelect(coordinator, description)
        for description in SELECTS
        if choice_all or not description.choice_all_only
    )


class BlancoUnitSelect(BlancoUnitBaseEntity, SelectEntity):
    """Selector for one setting of the Blanco Unit."""

    entity_description: BlancoUnitSelectEntityDescription

    def __init__(
        self,
        coordinator: BlancoUnitCoordinator,
        description: BlancoUnitSelectEntityDescription,
    ) -> None:
        """Initialize the selector from its description."""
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
    def current_option(self) -> str:
        """Return the current setting."""
        return str(self.entity_description.value_fn(self.coordinator.data))

    async def async_select_option(self, option: str) -> None:
        """Select an option."""
        await self.entity_description.set_fn(self.coordinator, int(option))
