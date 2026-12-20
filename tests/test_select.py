"""Tests for the Blanco Unit select entities."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import EntityCategory, Platform, UnitOfTemperature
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

# Per select: option for the data of the mock_coordinator fixture, the
# coordinator method that writes it, the settings field it shows and its options
EXPECTED = {
    "temperature": (
        "7",
        "set_temperature",
        "set_point_cooling",
        ["4", "5", "6", "7", "8", "9", "10"],
    ),
    "water_hardness": (
        "5",
        "set_water_hardness",
        "wtr_hardness",
        ["1", "2", "3", "4", "5", "6", "7", "8", "9"],
    ),
    "heating_temperature": (
        "95",
        "set_heating_temperature",
        "set_point_heating",
        [str(temperature) for temperature in range(60, 101)],
    ),
}
SETTERS = {setter for _, setter, _, _ in EXPECTED.values()}
BASE_KEYS = {"temperature", "water_hardness"}
# Selects that only a CHOICE.All (device type 2) gets
CHOICE_ALL_KEYS = {"heating_temperature"}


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


def _description(key: str):
    """Return the select description with the given key."""
    return next(description for description in SELECTS if description.key == key)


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
    """Test that the descriptions are exactly the expected selects."""
    keys = [description.key for description in SELECTS]

    assert len(keys) == len(set(keys))
    assert set(keys) == set(EXPECTED)
    assert {
        description.key for description in SELECTS if description.choice_all_only
    } == CHOICE_ALL_KEYS


@pytest.mark.parametrize(
    ("device_type", "expected_keys"),
    [
        (None, BASE_KEYS),
        (1, BASE_KEYS),
        (2, BASE_KEYS | CHOICE_ALL_KEYS),
    ],
)
async def test_async_setup_entry(
    hass: HomeAssistant,
    mock_config_entry,
    mock_coordinator,
    device_type,
    expected_keys,
) -> None:
    """Test async_setup_entry creates correct select entities per device type."""
    mock_coordinator.data.device_type = device_type
    mock_config_entry.runtime_data = mock_coordinator
    entities_added = []

    def mock_add_entities(entities):
        entities_added.extend(entities)

    await async_setup_entry(hass, mock_config_entry, mock_add_entities)

    assert all(isinstance(entity, BlancoUnitSelect) for entity in entities_added)
    assert len(entities_added) == len(expected_keys)
    assert {entity.entity_description.key for entity in entities_added} == (
        expected_keys
    )
    assert {entity.unique_id for entity in entities_added} == {
        f"AA:BB:CC:DD:EE:FF_{key}" for key in expected_keys
    }


@pytest.mark.parametrize(
    "description", SELECTS, ids=lambda description: description.key
)
async def test_select(mock_coordinator, description) -> None:
    """Test the option, the identity and the options of every select."""
    option, _, _, options = EXPECTED[description.key]
    select = BlancoUnitSelect(mock_coordinator, description)

    assert select.available is True
    assert select.current_option == option
    assert select.options == options
    assert select.unique_id == f"AA:BB:CC:DD:EE:FF_{description.key}"
    assert select.translation_key == description.key
    assert select.has_entity_name is True
    assert select.entity_category is EntityCategory.CONFIG
    assert select.entity_registry_visible_default is True
    assert select.icon == description.icon


@pytest.mark.parametrize(
    "description", SELECTS, ids=lambda description: description.key
)
async def test_select_different_values(mock_coordinator, description) -> None:
    """Test every select shows the current value of its settings field."""
    _, _, field, options = EXPECTED[description.key]
    select = BlancoUnitSelect(mock_coordinator, description)

    for option in (options[0], options[-1]):
        setattr(mock_coordinator.data.settings, field, int(option))
        assert select.current_option == option


@pytest.mark.parametrize(
    "description", SELECTS, ids=lambda description: description.key
)
async def test_select_all_options(mock_coordinator, description) -> None:
    """Test every select writes each of its options as an integer."""
    _, setter, _, options = EXPECTED[description.key]
    select = BlancoUnitSelect(mock_coordinator, description)

    for option in options:
        await select.async_select_option(option)

    mock_setter = getattr(mock_coordinator, setter)
    assert mock_setter.call_count == len(options)
    for option in options:
        mock_setter.assert_any_call(int(option))
    for other in SETTERS - {setter}:
        getattr(mock_coordinator, other).assert_not_called()


async def test_temperature_select_option(mock_coordinator) -> None:
    """Test the cooling temperature is written as an integer."""
    select = BlancoUnitSelect(mock_coordinator, _description("temperature"))

    await select.async_select_option("8")

    mock_coordinator.set_temperature.assert_called_once_with(8)


async def test_water_hardness_select_option(mock_coordinator) -> None:
    """Test the water hardness is written as an integer."""
    select = BlancoUnitSelect(mock_coordinator, _description("water_hardness"))

    await select.async_select_option("7")

    mock_coordinator.set_water_hardness.assert_called_once_with(7)


async def test_heating_temperature_select_option(mock_coordinator) -> None:
    """Test the heating temperature is written as an integer."""
    select = BlancoUnitSelect(mock_coordinator, _description("heating_temperature"))

    await select.async_select_option("99")

    mock_coordinator.set_heating_temperature.assert_called_once_with(99)


@pytest.mark.parametrize(
    "description", SELECTS, ids=lambda description: description.key
)
async def test_select_when_data_unavailable(mock_coordinator, description) -> None:
    """Test every select is unavailable when the device is unavailable."""
    mock_coordinator.data.available = False
    select = BlancoUnitSelect(mock_coordinator, description)

    assert select.available is False


async def test_heating_temperature_select_unavailable_without_setpoint(
    mock_coordinator,
) -> None:
    """Test the heating temperature needs a heating setpoint to be available."""
    mock_coordinator.data.settings.set_point_heating = 0

    heating = BlancoUnitSelect(mock_coordinator, _description("heating_temperature"))
    cooling = BlancoUnitSelect(mock_coordinator, _description("temperature"))
    hardness = BlancoUnitSelect(mock_coordinator, _description("water_hardness"))

    assert heating.available is False
    assert heating.current_option == "0"
    assert cooling.available is True
    assert hardness.available is True


async def test_temperature_select_attributes(mock_coordinator) -> None:
    """Test device class, unit and icon of the selects."""
    cooling = BlancoUnitSelect(mock_coordinator, _description("temperature"))
    heating = BlancoUnitSelect(mock_coordinator, _description("heating_temperature"))
    hardness = BlancoUnitSelect(mock_coordinator, _description("water_hardness"))

    for select in (cooling, heating):
        assert select.device_class == SensorDeviceClass.TEMPERATURE
        assert select.unit_of_measurement == UnitOfTemperature.CELSIUS
        assert select.icon is None
    assert hardness.device_class is None
    assert hardness.unit_of_measurement is None
    assert hardness.icon == "mdi:water-opacity"
