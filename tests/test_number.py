"""Tests for the Blanco Unit number entities."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.components.number import NumberDeviceClass, NumberMode
from homeassistant.const import EntityCategory, Platform, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry, snapshot_platform
from syrupy.assertion import SnapshotAssertion

from custom_components.blanco_unit_ha.const import CONF_MAC, CONF_NAME, CONF_PIN, DOMAIN
from custom_components.blanco_unit_ha.data import BlancoUnitData, BlancoUnitSettings
from custom_components.blanco_unit_ha.number import (
    NUMBERS,
    BlancoUnitNumber,
    async_setup_entry,
)

from .conftest import setup_integration

# Per calibration number: value for the data of the mock_coordinator fixture,
# the coordinator method that writes it and its icon
EXPECTED = {
    "calibration_still": (5, "set_calibration_still", "mdi:water"),
    "calibration_soda": (6, "set_calibration_soda", "mdi:cup-water"),
}
# Per temperature number: value for the data of the mock_coordinator fixture,
# the coordinator method that writes it, its settings field and its range
TEMPERATURES = {
    "temperature": (7, "set_temperature", "set_point_cooling", 4, 10),
    "heating_temperature": (
        95,
        "set_heating_temperature",
        "set_point_heating",
        60,
        100,
    ),
}
SETTERS = {setter for _, setter, _ in EXPECTED.values()} | {
    setter for _, setter, _, _, _ in TEMPERATURES.values()
}
BASE_KEYS = {"calibration_still", "calibration_soda", "temperature"}
# Numbers that only a CHOICE.All (device type 2) gets
CHOICE_ALL_KEYS = {"heating_temperature"}

CALIBRATIONS = [d for d in NUMBERS if d.key in EXPECTED]
TEMPERATURE_NUMBERS = [d for d in NUMBERS if d.key in TEMPERATURES]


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
    for setter in SETTERS:
        setattr(coordinator, setter, AsyncMock())
    return coordinator


@pytest.fixture
def mock_config_entry():
    """Create a mock config entry."""
    entry = MagicMock()
    entry.entry_id = "test_entry_id"
    return entry


def _description(key: str):
    return next(description for description in NUMBERS if description.key == key)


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
        patch("custom_components.blanco_unit_ha.PLATFORMS", [Platform.NUMBER]),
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
    """Test that the descriptions are exactly the expected numbers."""
    keys = [description.key for description in NUMBERS]

    assert len(keys) == len(set(keys))
    assert set(keys) == set(EXPECTED) | set(TEMPERATURES)
    assert {
        description.key for description in NUMBERS if description.choice_all_only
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
    """Test async_setup_entry creates the number entities per device type."""
    mock_coordinator.data.device_type = device_type
    mock_config_entry.runtime_data = mock_coordinator
    entities_added = []

    def mock_add_entities(entities):
        entities_added.extend(entities)

    await async_setup_entry(hass, mock_config_entry, mock_add_entities)

    assert all(isinstance(entity, BlancoUnitNumber) for entity in entities_added)
    assert {entity.unique_id for entity in entities_added} == {
        f"AA:BB:CC:DD:EE:FF_{key}" for key in expected_keys
    }


@pytest.mark.parametrize(
    "description", CALIBRATIONS, ids=lambda description: description.key
)
async def test_number(mock_coordinator, description) -> None:
    """Test the value, the identity and the limits of every calibration."""
    value, _, icon = EXPECTED[description.key]
    number = BlancoUnitNumber(mock_coordinator, description)

    assert number.available is True
    assert number.native_value == value
    assert number.unique_id == f"AA:BB:CC:DD:EE:FF_{description.key}"
    assert number.translation_key == description.key
    assert number.has_entity_name is True
    assert number.native_min_value == 1
    assert number.native_max_value == 1000
    assert number.native_step == 1
    assert number.mode is NumberMode.BOX
    assert number.native_unit_of_measurement == "mL"
    assert number.entity_category is EntityCategory.CONFIG
    assert number.icon == icon


@pytest.mark.parametrize(
    "description", CALIBRATIONS, ids=lambda description: description.key
)
async def test_number_follows_coordinator_data(mock_coordinator, description) -> None:
    """Test every calibration reads the current coordinator data."""
    number = BlancoUnitNumber(mock_coordinator, description)

    mock_coordinator.data.settings.calib_still_wtr = 250
    mock_coordinator.data.settings.calib_soda_wtr = 250

    assert number.native_value == 250


@pytest.mark.parametrize(
    "description", CALIBRATIONS, ids=lambda description: description.key
)
@pytest.mark.parametrize(
    ("value", "written"),
    [
        (7.0, 7),
        (1.0, 1),
        (1000.0, 1000),
        # Fractions are cut off, the device takes whole millilitres
        (7.5, 7),
        (8.9, 8),
    ],
)
async def test_number_set_value(mock_coordinator, description, value, written) -> None:
    """Test every calibration writes through its own coordinator method."""
    _, setter, _ = EXPECTED[description.key]
    number = BlancoUnitNumber(mock_coordinator, description)

    await number.async_set_native_value(value)

    getattr(mock_coordinator, setter).assert_called_once_with(written)
    for other in SETTERS - {setter}:
        getattr(mock_coordinator, other).assert_not_called()


@pytest.mark.parametrize(
    "description", CALIBRATIONS, ids=lambda description: description.key
)
async def test_number_set_multiple_values(mock_coordinator, description) -> None:
    """Test every calibration can be set several times."""
    _, setter, _ = EXPECTED[description.key]
    number = BlancoUnitNumber(mock_coordinator, description)

    await number.async_set_native_value(1.0)
    await number.async_set_native_value(5.0)
    await number.async_set_native_value(10.0)

    mock_setter = getattr(mock_coordinator, setter)
    assert mock_setter.call_count == 3
    mock_setter.assert_any_call(1)
    mock_setter.assert_any_call(5)
    mock_setter.assert_any_call(10)


@pytest.mark.parametrize(
    "description", NUMBERS, ids=lambda description: description.key
)
async def test_number_when_data_unavailable(mock_coordinator, description) -> None:
    """Test every number is unavailable when the device is unavailable."""
    mock_coordinator.data.available = False
    number = BlancoUnitNumber(mock_coordinator, description)

    assert number.available is False


# -------------------------------
# Temperatures, selects up to v3.1
# -------------------------------


@pytest.mark.parametrize(
    "description", TEMPERATURE_NUMBERS, ids=lambda description: description.key
)
async def test_temperature_number(mock_coordinator, description) -> None:
    """Same range, step and unit as the select had, which listed each degree."""
    value, _, _, minimum, maximum = TEMPERATURES[description.key]
    number = BlancoUnitNumber(mock_coordinator, description)

    assert number.available is True
    assert number.native_value == value
    assert number.unique_id == f"AA:BB:CC:DD:EE:FF_{description.key}"
    assert number.translation_key == description.key
    assert number.has_entity_name is True
    assert number.native_min_value == minimum
    assert number.native_max_value == maximum
    assert number.native_step == 1
    assert number.native_unit_of_measurement == UnitOfTemperature.CELSIUS
    assert number.device_class is NumberDeviceClass.TEMPERATURE
    assert number.entity_category is EntityCategory.CONFIG
    assert number.icon is None


@pytest.mark.parametrize(
    "description", TEMPERATURE_NUMBERS, ids=lambda description: description.key
)
async def test_temperature_number_follows_coordinator_data(
    mock_coordinator, description
) -> None:
    _, _, field, minimum, maximum = TEMPERATURES[description.key]
    number = BlancoUnitNumber(mock_coordinator, description)

    for value in (minimum, maximum):
        setattr(mock_coordinator.data.settings, field, value)
        assert number.native_value == value


@pytest.mark.parametrize(
    "description", TEMPERATURE_NUMBERS, ids=lambda description: description.key
)
async def test_temperature_number_writes_each_degree_like_the_select(
    mock_coordinator, description
) -> None:
    """The select wrote int(option) for each option from minimum to maximum."""
    _, setter, _, minimum, maximum = TEMPERATURES[description.key]
    number = BlancoUnitNumber(mock_coordinator, description)

    for degree in range(minimum, maximum + 1):
        await number.async_set_native_value(float(degree))

    mock_setter = getattr(mock_coordinator, setter)
    assert [call.args for call in mock_setter.call_args_list] == [
        (degree,) for degree in range(minimum, maximum + 1)
    ]
    assert all(type(call.args[0]) is int for call in mock_setter.call_args_list)
    for other in SETTERS - {setter}:
        getattr(mock_coordinator, other).assert_not_called()


@pytest.mark.parametrize(
    ("value", "written"),
    [
        # 44 °F and 45 °F, converted back to Celsius by Home Assistant
        (6.666666666666667, 7),
        (7.222222222222222, 7),
        (6.999999999999999, 7),
    ],
)
async def test_temperature_converted_from_fahrenheit_is_rounded(
    mock_coordinator, value, written
) -> None:
    number = BlancoUnitNumber(mock_coordinator, _description("temperature"))

    await number.async_set_native_value(value)

    mock_coordinator.set_temperature.assert_called_once_with(written)


async def test_heating_temperature_unavailable_without_setpoint(
    mock_coordinator,
) -> None:
    """Test the heating temperature needs a heating setpoint to be available."""
    mock_coordinator.data.settings.set_point_heating = 0

    heating = BlancoUnitNumber(mock_coordinator, _description("heating_temperature"))
    cooling = BlancoUnitNumber(mock_coordinator, _description("temperature"))

    assert heating.available is False
    assert heating.native_value == 0
    assert cooling.available is True
