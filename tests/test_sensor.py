"""Tests for the Blanco Unit sensor entities."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import (
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    EntityCategory,
    Platform,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry, snapshot_platform
from syrupy.assertion import SnapshotAssertion

from custom_components.blanco_unit_ha.const import CONF_MAC, CONF_NAME, CONF_PIN, DOMAIN
from custom_components.blanco_unit_ha.data import (
    BlancoUnitData,
    BlancoUnitIdentity,
    BlancoUnitSettings,
    BlancoUnitStatus,
    BlancoUnitSystemInfo,
    BlancoUnitWifiInfo,
)
from custom_components.blanco_unit_ha.sensor import (
    SENSORS,
    BlancoUnitSensor,
    async_setup_entry,
)

from .conftest import setup_integration

# Value every sensor reports for the data of the mock_coordinator fixture
BASE_VALUES = {
    "filter_remaining": 85,
    "co2_remaining": 90,
    "tap_state": 1,
    "clean_mode_state": 2,
    "error_bits": 3,
    "filter_lifetime": 365,
    "post_flush_quantity": 100,
    "firmware_main": "1.2.0",
    "firmware_comm": "1.0.0",
    "firmware_elec": "1.1.0",
    "device_name": "Test Device",
    "reset_count": 10,
    "device_type": 1,
    "device_id": "test_device_id",
    "serial_number": "123456",
    "service_code": "ABCDEF",
    "wifi_ssid": "TestSSID",
    "wifi_signal": -50,
    "ip_address": "192.168.1.100",
    "ble_mac": "AA:BB:CC:DD:EE:FF",
    "wifi_mac": "11:22:33:44:55:66",
    "gateway": "192.168.1.1",
    "gateway_mac": "AA:BB:CC:DD:EE:00",
    "subnet": "255.255.255.0",
}
# Sensors that only a CHOICE.All (device type 2) gets
CHOICE_ALL_VALUES = {
    "boiler_temp_1": 91,
    "boiler_temp_2": 92,
    "cooling_temp": 33,
    "main_controller_status": 73984,
    "conn_controller_status": 12,
    "medium_carbonation_ratio": 1.5,
    "classic_carbonation_ratio": 2.5,
    "heating_setpoint": 95,
    "hot_water_calibration": 104,
}
EXPECTED_VALUES = BASE_VALUES | CHOICE_ALL_VALUES


@pytest.fixture
def mock_coordinator():
    """Create a mock coordinator."""
    coordinator = MagicMock()
    coordinator.config_entry = MagicMock(unique_id="AA:BB:CC:DD:EE:FF")
    coordinator.data = BlancoUnitData(
        connected=True,
        available=True,
        device_id="test_device_id",
        device_type=1,
        status=BlancoUnitStatus(
            tap_state=1,
            filter_rest=85,
            co2_rest=90,
            wtr_disp_active=True,
            firm_upd_avlb=False,
            set_point_cooling=7,
            clean_mode_state=2,
            err_bits=3,
            temp_boil_1=91,
            temp_boil_2=92,
            temp_comp=33,
            main_controller_status=73984,
            conn_controller_status=12,
        ),
        settings=BlancoUnitSettings(
            calib_still_wtr=5,
            calib_soda_wtr=5,
            filter_life_tm=365,
            post_flush_quantity=100,
            set_point_cooling=7,
            wtr_hardness=5,
            set_point_heating=95,
            calib_hot_wtr=104,
            gbl_medium_wtr_ratio=1.5,
            gbl_classic_wtr_ratio=2.5,
        ),
        system_info=BlancoUnitSystemInfo(
            sw_ver_comm_con="1.0.0",
            sw_ver_elec_con="1.1.0",
            sw_ver_main_con="1.2.0",
            dev_name="Test Device",
            reset_cnt=10,
        ),
        identity=BlancoUnitIdentity(
            serial_no="123456",
            service_code="ABCDEF",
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
    """Return the sensor description with the given key."""
    return next(description for description in SENSORS if description.key == key)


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
        patch("custom_components.blanco_unit_ha.PLATFORMS", [Platform.SENSOR]),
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
    """Test that every description is covered by the expected values."""
    keys = [description.key for description in SENSORS]

    assert len(keys) == len(set(keys))
    assert set(keys) == set(EXPECTED_VALUES)
    assert {
        description.key for description in SENSORS if description.choice_all_only
    } == set(CHOICE_ALL_VALUES)


@pytest.mark.parametrize(
    ("device_type", "expected_keys"),
    [
        (None, set(BASE_VALUES)),
        (1, set(BASE_VALUES)),
        (2, set(EXPECTED_VALUES)),
    ],
)
async def test_async_setup_entry(
    hass: HomeAssistant,
    mock_config_entry,
    mock_coordinator,
    device_type,
    expected_keys,
) -> None:
    """Test async_setup_entry creates the sensors of the device type."""
    mock_coordinator.data.device_type = device_type
    mock_config_entry.runtime_data = mock_coordinator
    entities_added = []

    def mock_add_entities(entities):
        entities_added.extend(entities)

    await async_setup_entry(hass, mock_config_entry, mock_add_entities)

    assert all(isinstance(entity, BlancoUnitSensor) for entity in entities_added)
    assert len(entities_added) == len(expected_keys)
    assert {entity.entity_description.key for entity in entities_added} == (
        expected_keys
    )
    assert {entity.unique_id for entity in entities_added} == {
        f"AA:BB:CC:DD:EE:FF_{key}" for key in expected_keys
    }


@pytest.mark.parametrize(
    "description", SENSORS, ids=lambda description: description.key
)
async def test_sensor(mock_coordinator, description) -> None:
    """Test the value and the identity of every sensor."""
    sensor = BlancoUnitSensor(mock_coordinator, description)

    assert sensor.available is True
    assert sensor.native_value == EXPECTED_VALUES[description.key]
    assert sensor.unique_id == f"AA:BB:CC:DD:EE:FF_{description.key}"
    assert sensor.translation_key == description.key
    assert sensor.has_entity_name is True
    assert sensor.icon == description.icon


@pytest.mark.parametrize(
    "description", SENSORS, ids=lambda description: description.key
)
async def test_sensor_when_data_is_unavailable(mock_coordinator, description) -> None:
    """Test every sensor is unavailable when the device is unavailable."""
    mock_coordinator.data.available = False
    sensor = BlancoUnitSensor(mock_coordinator, description)

    assert sensor.available is False


async def test_sensor_follows_coordinator_data(mock_coordinator) -> None:
    """Test a sensor reads the current coordinator data."""
    sensor = BlancoUnitSensor(mock_coordinator, _description("filter_remaining"))
    assert sensor.native_value == 85

    mock_coordinator.data.status.filter_rest = 12

    assert sensor.native_value == 12


async def test_device_type_sensor_none(mock_coordinator) -> None:
    """Test the device type sensor when device_type is None."""
    mock_coordinator.data.device_type = None
    sensor = BlancoUnitSensor(mock_coordinator, _description("device_type"))

    assert sensor.available is True
    assert sensor.native_value is None


async def test_measurement_sensor_attributes(mock_coordinator) -> None:
    """Test unit, state class and category of a measurement sensor."""
    sensor = BlancoUnitSensor(mock_coordinator, _description("filter_remaining"))

    assert sensor.native_unit_of_measurement == PERCENTAGE
    assert sensor.state_class is SensorStateClass.MEASUREMENT
    assert sensor.device_class is None
    assert sensor.entity_category is None
    assert sensor.icon == "mdi:history"


async def test_diagnostic_sensor_attributes(mock_coordinator) -> None:
    """Test unit, device class and category of a diagnostic sensor."""
    sensor = BlancoUnitSensor(mock_coordinator, _description("wifi_signal"))

    assert sensor.native_unit_of_measurement == SIGNAL_STRENGTH_DECIBELS_MILLIWATT
    assert sensor.state_class is SensorStateClass.MEASUREMENT
    assert sensor.device_class is SensorDeviceClass.SIGNAL_STRENGTH
    assert sensor.entity_category is EntityCategory.DIAGNOSTIC
    assert sensor.icon is None


async def test_choice_all_sensor_attributes(mock_coordinator) -> None:
    """Test unit, device class and category of a CHOICE.All sensor."""
    sensor = BlancoUnitSensor(mock_coordinator, _description("boiler_temp_1"))

    assert sensor.native_unit_of_measurement == UnitOfTemperature.CELSIUS
    assert sensor.state_class is SensorStateClass.MEASUREMENT
    assert sensor.device_class is SensorDeviceClass.TEMPERATURE
    assert sensor.entity_category is None
    assert sensor.icon == "mdi:thermometer-water"
