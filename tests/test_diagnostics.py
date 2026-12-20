"""Tests for the Blanco Unit diagnostics."""

from __future__ import annotations

from dataclasses import asdict
from unittest.mock import MagicMock

from homeassistant.components.diagnostics import REDACTED
from homeassistant.core import HomeAssistant

from custom_components.blanco_unit_ha.const import CONF_DEV_ID, CONF_MAC, CONF_PIN
from custom_components.blanco_unit_ha.data import (
    BlancoUnitData,
    BlancoUnitIdentity,
    BlancoUnitSettings,
    BlancoUnitStatus,
    BlancoUnitSystemInfo,
    BlancoUnitWifiInfo,
)
from custom_components.blanco_unit_ha.diagnostics import (
    async_get_config_entry_diagnostics,
)


async def test_async_get_config_entry_diagnostics(hass: HomeAssistant) -> None:
    """Test async_get_config_entry_diagnostics returns proper data."""
    # Create mock coordinator with data
    mock_coordinator = MagicMock()
    mock_coordinator.data = BlancoUnitData(
        connected=True,
        available=True,
        device_id="test_device_id",
        system_info=BlancoUnitSystemInfo(
            sw_ver_comm_con="1.0.0",
            sw_ver_elec_con="1.0.0",
            sw_ver_main_con="1.0.0",
            dev_name="Test Device",
            reset_cnt=5,
        ),
        settings=BlancoUnitSettings(
            calib_still_wtr=5,
            calib_soda_wtr=5,
            filter_life_tm=365,
            post_flush_quantity=100,
            set_point_cooling=7,
            wtr_hardness=5,
        ),
        status=BlancoUnitStatus(
            tap_state=0,
            filter_rest=100,
            co2_rest=100,
            wtr_disp_active=False,
            firm_upd_avlb=False,
            set_point_cooling=7,
            clean_mode_state=0,
            err_bits=0,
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

    # Create mock config entry
    mock_entry = MagicMock()
    mock_entry.data = {
        CONF_MAC: "AA:BB:CC:DD:EE:FF",
        CONF_PIN: 12345,
        "conf_name": "Test Device",
    }
    mock_entry.runtime_data = mock_coordinator

    # Get diagnostics
    diagnostics = await async_get_config_entry_diagnostics(hass, mock_entry)

    # Verify structure
    assert "config_entry_data" in diagnostics
    assert "blanco_unit_data" in diagnostics

    # Verify coordinator data is included, without what identifies the unit
    expected = asdict(mock_coordinator.data)
    expected["device_id"] = REDACTED
    expected["identity"] = {"serial_no": REDACTED, "service_code": REDACTED}
    expected["wifi_info"] = {
        "cloud_connect": True,
        "ssid": REDACTED,
        "signal": -50,
        "ip": REDACTED,
        "ble_mac": REDACTED,
        "wifi_mac": REDACTED,
        "gateway": REDACTED,
        "gateway_mac": REDACTED,
        "subnet": "255.255.255.0",
    }
    assert diagnostics["blanco_unit_data"] == expected

    # Verify config entry data is present
    assert diagnostics["config_entry_data"] is not None


async def test_diagnostics_redacts_sensitive_data(hass: HomeAssistant) -> None:
    """Test that diagnostics redacts sensitive data like MAC and PIN."""
    # Create mock coordinator with data
    mock_coordinator = MagicMock()
    mock_coordinator.data = BlancoUnitData(
        connected=True,
        available=True,
        device_id="test_device_id",
    )

    # Create mock config entry with sensitive data
    mock_entry = MagicMock()
    mock_entry.data = {
        CONF_MAC: "AA:BB:CC:DD:EE:FF",
        CONF_PIN: 12345,
        CONF_DEV_ID: "test_device_id",
        "conf_name": "Test Device",
    }
    mock_entry.runtime_data = mock_coordinator

    # Get diagnostics
    diagnostics = await async_get_config_entry_diagnostics(hass, mock_entry)

    # Verify sensitive data is redacted
    assert diagnostics["config_entry_data"][CONF_MAC] == "**REDACTED**"
    assert diagnostics["config_entry_data"][CONF_PIN] == "**REDACTED**"
    assert diagnostics["config_entry_data"][CONF_DEV_ID] == "**REDACTED**"
    assert "test_device_id" not in str(diagnostics)

    # Verify non-sensitive data is not redacted
    assert diagnostics["config_entry_data"]["conf_name"] == "Test Device"


async def test_diagnostics_with_partial_data(hass: HomeAssistant) -> None:
    """Test diagnostics when coordinator has partial data."""
    # Create mock coordinator with minimal data
    mock_coordinator = MagicMock()
    mock_coordinator.data = BlancoUnitData(
        connected=False,
        available=False,
        device_id="test_device_id",
        system_info=None,
        settings=None,
        status=None,
        identity=None,
        wifi_info=None,
    )

    # Create mock config entry
    mock_entry = MagicMock()
    mock_entry.data = {
        CONF_MAC: "AA:BB:CC:DD:EE:FF",
        CONF_PIN: 12345,
    }
    mock_entry.runtime_data = mock_coordinator

    # Get diagnostics
    diagnostics = await async_get_config_entry_diagnostics(hass, mock_entry)

    # Verify structure exists
    assert "config_entry_data" in diagnostics
    assert "blanco_unit_data" in diagnostics

    # Verify partial data is included
    assert diagnostics["blanco_unit_data"]["connected"] is False
    assert diagnostics["blanco_unit_data"]["available"] is False
    assert diagnostics["blanco_unit_data"]["system_info"] is None
    assert diagnostics["blanco_unit_data"]["wifi_info"] is None


async def test_diagnostics_includes_all_data_fields(hass: HomeAssistant) -> None:
    """Test that diagnostics includes all data fields."""
    # Create mock coordinator with complete data
    mock_coordinator = MagicMock()
    mock_coordinator.data = BlancoUnitData(
        connected=True,
        available=True,
        device_id="test_device_id",
        system_info=BlancoUnitSystemInfo(
            sw_ver_comm_con="1.0.0",
            sw_ver_elec_con="1.1.0",
            sw_ver_main_con="1.2.0",
            dev_name="Test Device",
            reset_cnt=10,
        ),
        settings=BlancoUnitSettings(
            calib_still_wtr=6,
            calib_soda_wtr=7,
            filter_life_tm=400,
            post_flush_quantity=150,
            set_point_cooling=8,
            wtr_hardness=6,
        ),
        status=BlancoUnitStatus(
            tap_state=1,
            filter_rest=85,
            co2_rest=90,
            wtr_disp_active=True,
            firm_upd_avlb=True,
            set_point_cooling=8,
            clean_mode_state=1,
            err_bits=2,
        ),
        identity=BlancoUnitIdentity(
            serial_no="789012",
            service_code="GHIJKL",
        ),
        wifi_info=BlancoUnitWifiInfo(
            cloud_connect=False,
            ssid="MyNetwork",
            signal=-60,
            ip="10.0.0.50",
            ble_mac="BB:CC:DD:EE:FF:00",
            wifi_mac="CC:DD:EE:FF:00:11",
            gateway="10.0.0.1",
            gateway_mac="DD:EE:FF:00:11:22",
            subnet="255.255.255.0",
        ),
    )

    # Create mock config entry
    mock_entry = MagicMock()
    mock_entry.data = {
        CONF_MAC: "BB:CC:DD:EE:FF:00",
        CONF_PIN: 54321,
    }
    mock_entry.runtime_data = mock_coordinator

    # Get diagnostics
    diagnostics = await async_get_config_entry_diagnostics(hass, mock_entry)

    # Verify all data fields are present
    data = diagnostics["blanco_unit_data"]
    assert data["connected"] is True
    assert data["available"] is True
    assert data["device_type"] is None

    # what does not identify the unit is reported as it is
    source = mock_coordinator.data
    assert data["system_info"] == asdict(source.system_info)
    assert data["settings"] == asdict(source.settings)
    assert data["status"] == asdict(source.status)
    assert data["wifi_info"]["cloud_connect"] is False
    assert data["wifi_info"]["signal"] == -60
    assert data["wifi_info"]["subnet"] == "255.255.255.0"

    # nothing that identifies the unit or its network is left
    report = str(diagnostics)
    for secret in (
        "test_device_id",
        "789012",
        "GHIJKL",
        "MyNetwork",
        "10.0.0.50",
        "10.0.0.1",
        "BB:CC:DD:EE:FF:00",
        "CC:DD:EE:FF:00:11",
        "DD:EE:FF:00:11:22",
        "54321",
    ):
        assert secret not in report
