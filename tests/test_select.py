"""Tests for the Blanco Unit select entities."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.const import EntityCategory, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry, snapshot_platform
from syrupy.assertion import SnapshotAssertion

from custom_components.blanco_unit_ha.const import CONF_MAC, CONF_NAME, CONF_PIN, DOMAIN
from custom_components.blanco_unit_ha.data import BlancoUnitData, BlancoUnitSettings
from custom_components.blanco_unit_ha.select import (
    SELECTS,
    BlancoUnitSelect,
    async_setup_entry,
)

from .conftest import setup_integration

HARDNESS_OPTIONS = ["1", "2", "3", "4", "5", "6", "7", "8", "9"]


@pytest.fixture
def mock_coordinator():
    """Create a mock coordinator."""
    coordinator = MagicMock()
    coordinator.config_entry = MagicMock(unique_id="AA:BB:CC:DD:EE:FF")
    coordinator.data = BlancoUnitData(
        connected=True,
        available=True,
        device_id="test_device_id",
        settings=BlancoUnitSettings(
            calib_still_wtr=5,
            calib_soda_wtr=6,
            filter_life_tm=365,
            post_flush_quantity=100,
            set_point_cooling=7,
            wtr_hardness=5,
            set_point_heating=95,
        ),
    )
    coordinator.set_temperature = AsyncMock()
    coordinator.set_heating_temperature = AsyncMock()
    coordinator.set_water_hardness = AsyncMock()
    return coordinator


@pytest.fixture
def mock_config_entry():
    """Create a mock config entry."""
    entry = MagicMock()
    entry.entry_id = "test_entry_id"
    return entry


def _hardness(coordinator) -> BlancoUnitSelect:
    return BlancoUnitSelect(coordinator, SELECTS[0])


async def test_all_entities(
    hass: HomeAssistant,
    snapshot: SnapshotAssertion,
    entity_registry: er.EntityRegistry,
    mock_blanco_unit_data,
    mock_bluetooth_device,
) -> None:
    """Test all entities."""
    mock_config_entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_MAC: "AA:BB:CC:DD:EE:FF",
            CONF_NAME: "Test Blanco Unit",
            CONF_PIN: 12345,
        },
        unique_id="AA:BB:CC:DD:EE:FF",
    )

    with (
        patch("custom_components.blanco_unit_ha.PLATFORMS", [Platform.SELECT]),
        patch(
            "custom_components.blanco_unit_ha.bluetooth.async_ble_device_from_address",
            return_value=mock_bluetooth_device,
        ),
    ):
        await setup_integration(hass, mock_config_entry)

        await snapshot_platform(
            hass, entity_registry, snapshot, mock_config_entry.entry_id
        )


def test_descriptions_are_complete() -> None:
    """The temperatures are numbers since v3.2: only the water hardness is left."""
    assert [description.key for description in SELECTS] == ["water_hardness"]


@pytest.mark.parametrize("device_type", [None, 1, 2])
async def test_async_setup_entry(
    hass: HomeAssistant, mock_config_entry, mock_coordinator, device_type
) -> None:
    """Every device type gets the water hardness select."""
    mock_coordinator.data.device_type = device_type
    mock_config_entry.runtime_data = mock_coordinator
    entities_added = []

    def mock_add_entities(entities):
        entities_added.extend(entities)

    await async_setup_entry(hass, mock_config_entry, mock_add_entities)

    assert [entity.unique_id for entity in entities_added] == [
        "AA:BB:CC:DD:EE:FF_water_hardness"
    ]
    assert all(isinstance(entity, BlancoUnitSelect) for entity in entities_added)


async def test_select(mock_coordinator) -> None:
    """Test the option, the identity and the options of the select."""
    select = _hardness(mock_coordinator)

    assert select.available is True
    assert select.current_option == "5"
    assert select.options == HARDNESS_OPTIONS
    assert select.unique_id == "AA:BB:CC:DD:EE:FF_water_hardness"
    assert select.translation_key == "water_hardness"
    assert select.has_entity_name is True
    assert select.entity_category is EntityCategory.CONFIG
    assert select.entity_registry_visible_default is True
    assert select.icon == "mdi:water-opacity"
    assert select.device_class is None
    assert select.unit_of_measurement is None


async def test_select_different_values(mock_coordinator) -> None:
    """Test the select shows the current value of its settings field."""
    select = _hardness(mock_coordinator)

    for option in (HARDNESS_OPTIONS[0], HARDNESS_OPTIONS[-1]):
        mock_coordinator.data.settings.wtr_hardness = int(option)
        assert select.current_option == option


async def test_select_all_options(mock_coordinator) -> None:
    """Test the select writes each of its options as an integer."""
    select = _hardness(mock_coordinator)

    for option in HARDNESS_OPTIONS:
        await select.async_select_option(option)

    assert mock_coordinator.set_water_hardness.call_count == len(HARDNESS_OPTIONS)
    for option in HARDNESS_OPTIONS:
        mock_coordinator.set_water_hardness.assert_any_call(int(option))
    mock_coordinator.set_temperature.assert_not_called()
    mock_coordinator.set_heating_temperature.assert_not_called()


async def test_water_hardness_select_option(mock_coordinator) -> None:
    """Test the water hardness is written as an integer."""
    await _hardness(mock_coordinator).async_select_option("7")

    mock_coordinator.set_water_hardness.assert_called_once_with(7)


async def test_select_when_data_unavailable(mock_coordinator) -> None:
    """Test the select is unavailable when the device is unavailable."""
    mock_coordinator.data.available = False

    assert _hardness(mock_coordinator).available is False
