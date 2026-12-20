"""Select entities to define properties for Blanco Unit BLE entities."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Final

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import BlancoUnitConfigEntry
from .base import BlancoUnitBaseEntity
from .coordinator import BlancoUnitCoordinator
from .data import BlancoUnitData, required

_HARDNESS_OPTIONS: Final = ["1", "2", "3", "4", "5", "6", "7", "8", "9"]


# Writes go to the device one at a time
PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class BlancoUnitSelectEntityDescription(SelectEntityDescription):
    """Describes a Blanco Unit select."""

    value_fn: Callable[[BlancoUnitData], int]
    set_fn: Callable[[BlancoUnitCoordinator, int], Awaitable[None]]


# The temperatures are number entities since v3.2, see
# _async_replace_temperature_selects
SELECTS: tuple[BlancoUnitSelectEntityDescription, ...] = (
    BlancoUnitSelectEntityDescription(
        key="water_hardness",
        options=_HARDNESS_OPTIONS,
        icon="mdi:water-opacity",
        entity_category=EntityCategory.CONFIG,
        value_fn=lambda data: required(data.settings).wtr_hardness,
        set_fn=lambda coordinator, value: coordinator.set_water_hardness(value),
    ),
)


async def async_setup_entry(
    _: HomeAssistant,
    config_entry: BlancoUnitConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Selector for the water hardness."""
    coordinator: BlancoUnitCoordinator = config_entry.runtime_data

    async_add_entities(
        BlancoUnitSelect(coordinator, description) for description in SELECTS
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
    def current_option(self) -> str:
        """Return the current setting."""
        return str(self.entity_description.value_fn(self.coordinator.data))

    async def async_select_option(self, option: str) -> None:
        """Select an option."""
        await self.entity_description.set_fn(self.coordinator, int(option))
