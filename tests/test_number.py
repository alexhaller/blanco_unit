"""Tests for the Blanco Unit number entities."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.components.number import NumberMode
from homeassistant.const import EntityCategory, Platform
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

# Per number: value for the data of the mock_coordinator fixture, the
# coordinator method that writes it and its icon
EXPECTED = {
    "calibration_still": (5, "set_calibration_still", "mdi:water"),
    "calibration_soda": (6, "set_calibration_soda", "mdi:cup-water"),
}
SETTERS = {setter for _, setter, _ in EXPECTED.values()}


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
        ),
    )
    coordinator.set_calibration_still = AsyncMock()
    coordinator.set_calibration_soda = AsyncMock()
    return coordinator


@pytest.fixture
def mock_config_entry():
    """Create a mock config entry."""
    entry = MagicMock()
    entry.entry_id = "test_entry_id"
    return entry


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
    assert set(keys) == set(EXPECTED)


@pytest.mark.parametrize("device_type", [None, 1, 2])
async def test_async_setup_entry(
    hass: HomeAssistant, mock_config_entry, mock_coordinator, device_type
) -> None:
    """Test async_setup_entry creates all number entities for every device type."""
    mock_coordinator.data.device_type = device_type
    mock_config_entry.runtime_data = mock_coordinator
    entities_added = []

    def mock_add_entities(entities):
        entities_added.extend(entities)

    await async_setup_entry(hass, mock_config_entry, mock_add_entities)

    assert all(isinstance(entity, BlancoUnitNumber) for entity in entities_added)
    assert len(entities_added) == 2
    assert {entity.unique_id for entity in entities_added} == {
        "AA:BB:CC:DD:EE:FF_calibration_still",
        "AA:BB:CC:DD:EE:FF_calibration_soda",
    }


@pytest.mark.parametrize(
    "description", NUMBERS, ids=lambda description: description.key
)
async def test_number(mock_coordinator, description) -> None:
    """Test the value, the identity and the limits of every number."""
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
    "description", NUMBERS, ids=lambda description: description.key
)
async def test_number_follows_coordinator_data(mock_coordinator, description) -> None:
    """Test every number reads the current coordinator data."""
    number = BlancoUnitNumber(mock_coordinator, description)

    mock_coordinator.data.settings.calib_still_wtr = 250
    mock_coordinator.data.settings.calib_soda_wtr = 250

    assert number.native_value == 250


@pytest.mark.parametrize(
    "description", NUMBERS, ids=lambda description: description.key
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
    """Test every number writes through its own coordinator method."""
    _, setter, _ = EXPECTED[description.key]
    number = BlancoUnitNumber(mock_coordinator, description)

    await number.async_set_native_value(value)

    getattr(mock_coordinator, setter).assert_called_once_with(written)
    for other in SETTERS - {setter}:
        getattr(mock_coordinator, other).assert_not_called()


@pytest.mark.parametrize(
    "description", NUMBERS, ids=lambda description: description.key
)
async def test_number_set_multiple_values(mock_coordinator, description) -> None:
    """Test every number can be set several times."""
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
