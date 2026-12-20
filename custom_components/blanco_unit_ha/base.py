"""Base entity to define common properties and methods for Blanco Unit BLE entities."""

from __future__ import annotations

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from propcache.api import cached_property

from .const import DOMAIN
from .coordinator import BlancoUnitCoordinator


class BlancoUnitBaseEntity(CoordinatorEntity[BlancoUnitCoordinator]):
    """Base Entity Class for all Entities."""

    _attr_has_entity_name: bool = True

    def __init__(self, coordinator: BlancoUnitCoordinator) -> None:
        """Prefix the entity key with the unit's unique ID."""
        super().__init__(coordinator)
        # Subclasses set _attr_unique_id to the entity key. The registry keys
        # unique IDs per platform, not per device, so a second unit needs its own.
        assert coordinator.config_entry is not None
        self._attr_unique_id = (
            f"{coordinator.config_entry.unique_id}_{self._attr_unique_id}"
        )

    @cached_property
    def device_info(self) -> DeviceInfo:
        """Return device information.

        The device is identified by the entry's unique ID: the address for a
        unit with a fixed MAC, the device ID for one whose address changes.
        """
        return DeviceInfo(
            name=self.coordinator.name,
            manufacturer="Blanco",
            model="Unit",
            identifiers={
                (
                    DOMAIN,
                    self.coordinator.config_entry.unique_id or self.coordinator.address,
                )
            },
        )

    @property
    def available(self) -> bool:
        """Return whether the last poll worked and the unit is still seen.

        The unit also turns unavailable between polls: when Bluetooth stops
        seeing it and when a command fails.
        """
        return super().available and self.coordinator.data.available

    @callback
    def _handle_coordinator_update(self) -> None:
        """Update sensor with latest data from coordinator."""
        self.async_write_ha_state()
