"""Tests for the Blanco Unit binary sensor entities."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.const import EntityCategory, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry, snapshot_platform
from syrupy.assertion import SnapshotAssertion

from custom_components.blanco_unit_ha import binary_sensor
from custom_components.blanco_unit_ha.binary_sensor import (
    BINARY_SENSORS,
    STATUS_BIT_COMPRESSOR,
    STATUS_BIT_HEATER,
    BlancoUnitBinarySensor,
    async_setup_entry,
)
from custom_components.blanco_unit_ha.const import CONF_MAC, CONF_NAME, CONF_PIN, DOMAIN
from custom_components.blanco_unit_ha.data import (
    BlancoUnitData,
    BlancoUnitStatus,
    BlancoUnitWifiInfo,
)

from .conftest import setup_integration

BASE_KEYS = {"connection", "water_dispensing", "firmware_update", "cloud_connection"}
# Binary sensors that only a CHOICE.All (device type 2) gets
CHOICE_ALL_KEYS = {"heater_active", "compressor_active"}
# Base state of the main controller: set whenever the device is running
STATUS_BASE = 65792


@pytest.fixture
def mock_coordinator():
    """Create a mock coordinator whose data turns every binary sensor on."""
    coordinator = MagicMock()
    coordinator.config_entry = MagicMock(unique_id="AA:BB:CC:DD:EE:FF")
    coordinator.data = BlancoUnitData(
        connected=True,
        available=True,
        device_id="test_device_id",
        status=BlancoUnitStatus(
            tap_state=1,
            filter_rest=85,
            co2_rest=90,
            wtr_disp_active=True,
            firm_upd_avlb=True,
            set_point_cooling=7,
            clean_mode_state=0,
            err_bits=0,
            main_controller_status=(
                STATUS_BASE | STATUS_BIT_HEATER | STATUS_BIT_COMPRESSOR
            ),
        ),
        wifi_info=BlancoUnitWifiInfo(
            cloud_connect=True,
            ssid="TestSSID",
            signal=-50,
            ip="192.168.1.100",
            ble_mac="AA:BB:CC:DD:EE:FF",
            wifi_mac="11:22:33:44:55:66",
            gateway="192.168.1.1",
            gateway_mac="AA:BB:CC:DD:EE:00",
            subnet="255.255.255.0",
        ),
    )
    return coordinator


@pytest.fixture
def mock_config_entry():
    """Create a mock config entry."""
    entry = MagicMock()
    entry.entry_id = "test_entry_id"
    return entry


def _description(key: str):
    """Return the binary sensor description with the given key."""
    return next(description for description in BINARY_SENSORS if description.key == key)


def _turn_everything_off(data: BlancoUnitData) -> None:
    """Change the data so that every binary sensor is off."""
    data.connected = False
    data.status.wtr_disp_active = False
    data.status.firm_upd_avlb = False
    data.status.main_controller_status = STATUS_BASE
    data.wifi_info.cloud_connect = False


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
        patch("custom_components.blanco_unit_ha.PLATFORMS", [Platform.BINARY_SENSOR]),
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
    """Test that the descriptions are exactly the expected binary sensors."""
    keys = [description.key for description in BINARY_SENSORS]

    assert len(keys) == len(set(keys))
    assert set(keys) == BASE_KEYS | CHOICE_ALL_KEYS
    assert {
        description.key for description in BINARY_SENSORS if description.choice_all_only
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
    """Test async_setup_entry creates the binary sensors of the device type."""
    mock_coordinator.data.device_type = device_type
    mock_config_entry.runtime_data = mock_coordinator
    entities_added = []

    def mock_add_entities(entities):
        entities_added.extend(entities)

    await async_setup_entry(hass, mock_config_entry, mock_add_entities)

    assert all(isinstance(entity, BlancoUnitBinarySensor) for entity in entities_added)
    assert len(entities_added) == len(expected_keys)
    assert {entity.entity_description.key for entity in entities_added} == (
        expected_keys
    )
    assert {entity.unique_id for entity in entities_added} == {
        f"AA:BB:CC:DD:EE:FF_{key}" for key in expected_keys
    }


@pytest.mark.parametrize(
    "description", BINARY_SENSORS, ids=lambda description: description.key
)
async def test_binary_sensor_on(mock_coordinator, description) -> None:
    """Test the state and the identity of every binary sensor when it is on."""
    sensor = BlancoUnitBinarySensor(mock_coordinator, description)

    assert sensor.available is True
    assert sensor.is_on is True
    assert sensor.unique_id == f"AA:BB:CC:DD:EE:FF_{description.key}"
    assert sensor.translation_key == description.key
    assert sensor.has_entity_name is True
    assert sensor.icon == description.icon


@pytest.mark.parametrize(
    "description", BINARY_SENSORS, ids=lambda description: description.key
)
async def test_binary_sensor_off(mock_coordinator, description) -> None:
    """Test the state of every binary sensor when it is off."""
    _turn_everything_off(mock_coordinator.data)
    sensor = BlancoUnitBinarySensor(mock_coordinator, description)

    assert sensor.available is True
    assert sensor.is_on is False


@pytest.mark.parametrize(
    "description", BINARY_SENSORS, ids=lambda description: description.key
)
async def test_binary_sensor_when_data_unavailable(
    mock_coordinator, description
) -> None:
    """Test every binary sensor is unavailable when the device is unavailable."""
    mock_coordinator.data.available = False
    sensor = BlancoUnitBinarySensor(mock_coordinator, description)

    assert sensor.available is False


@pytest.mark.parametrize(
    ("status", "heater", "compressor"),
    [
        (STATUS_BASE, False, False),
        (STATUS_BASE | STATUS_BIT_HEATER, True, False),
        (STATUS_BASE | STATUS_BIT_COMPRESSOR, False, True),
    ],
)
async def test_main_controller_status_bits(
    mock_coordinator, status, heater, compressor
) -> None:
    """Test heater and compressor are decoded from the main controller status."""
    mock_coordinator.data.status.main_controller_status = status

    assert (
        BlancoUnitBinarySensor(mock_coordinator, _description("heater_active")).is_on
        is heater
    )
    assert (
        BlancoUnitBinarySensor(
            mock_coordinator, _description("compressor_active")
        ).is_on
        is compressor
    )


async def test_binary_sensor_follows_coordinator_data(mock_coordinator) -> None:
    """Test a binary sensor reads the current coordinator data."""
    sensor = BlancoUnitBinarySensor(mock_coordinator, _description("connection"))
    assert sensor.is_on is True

    mock_coordinator.data.connected = False

    assert sensor.is_on is False


async def test_binary_sensor_attributes(mock_coordinator) -> None:
    """Test device class, category and icon of the binary sensors."""
    connection = BlancoUnitBinarySensor(mock_coordinator, _description("connection"))
    dispensing = BlancoUnitBinarySensor(
        mock_coordinator, _description("water_dispensing")
    )
    update = BlancoUnitBinarySensor(mock_coordinator, _description("firmware_update"))

    assert connection.device_class is BinarySensorDeviceClass.CONNECTIVITY
    assert connection.entity_category is EntityCategory.DIAGNOSTIC
    assert dispensing.device_class is None
    assert dispensing.entity_category is None
    assert dispensing.icon == "mdi:water-pump"
    assert update.device_class is BinarySensorDeviceClass.UPDATE
    assert update.entity_category is EntityCategory.DIAGNOSTIC
    assert update.icon == "mdi:update"


async def test_connection_binary_sensor_icon(mock_coordinator) -> None:
    """Test the connection icon depends on the state through icons.json."""
    sensor = BlancoUnitBinarySensor(mock_coordinator, _description("connection"))
    icons = json.loads(
        (Path(binary_sensor.__file__).parent / "icons.json").read_text(encoding="utf-8")
    )

    # No icon of its own, otherwise the frontend would ignore icons.json
    assert sensor.icon is None
    assert icons["entity"]["binary_sensor"][sensor.translation_key] == {
        "default": "mdi:bluetooth-off",
        "state": {"on": "mdi:bluetooth-connect"},
    }
