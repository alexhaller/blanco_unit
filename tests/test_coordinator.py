"""Tests for the Blanco Unit coordinator."""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from bleak_retry_connector import BleakConnectionError, BleakNotFoundError
from homeassistant.components.bluetooth import BluetoothServiceInfoBleak
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    HomeAssistantError,
    ServiceValidationError,
)
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.blanco_unit_ha.client import BlancoUnitAuthenticationError
from custom_components.blanco_unit_ha.const import CONF_MAC, CONF_PIN
from custom_components.blanco_unit_ha.coordinator import BlancoUnitCoordinator
from custom_components.blanco_unit_ha.data import (
    BlancoUnitData,
    BlancoUnitIdentity,
    BlancoUnitSettings,
    BlancoUnitStatus,
    BlancoUnitSystemInfo,
    BlancoUnitWifiInfo,
    BlancoUnitWifiNetwork,
)


@pytest.fixture
def mock_device():
    """Create a mock BLE device."""
    device = MagicMock()
    device.address = "AA:BB:CC:DD:EE:FF"
    return device


@pytest.fixture
def mock_config_entry():
    """Create a mock config entry."""
    entry = MagicMock(spec=ConfigEntry)
    entry.entry_id = "test_entry_id"
    entry.title = "Test Blanco Unit"
    entry.data = {CONF_MAC: "AA:BB:CC:DD:EE:FF", CONF_PIN: 12345}
    return entry


@pytest.fixture
def mock_client():
    """Create a mock Blanco Unit client."""
    client = MagicMock()
    client.device_id = "test_device_id"
    client.is_connected = True
    client.mtu_size = 517
    client.get_system_info = AsyncMock(
        return_value=BlancoUnitSystemInfo(
            sw_ver_comm_con="1.0.0",
            sw_ver_elec_con="1.0.0",
            sw_ver_main_con="1.0.0",
            dev_name="Test Device",
            reset_cnt=0,
        )
    )
    client.get_settings = AsyncMock(
        return_value=BlancoUnitSettings(
            calib_still_wtr=5,
            calib_soda_wtr=5,
            filter_life_tm=365,
            post_flush_quantity=100,
            set_point_cooling=7,
            wtr_hardness=5,
        )
    )
    client.get_status = AsyncMock(
        return_value=BlancoUnitStatus(
            tap_state=0,
            filter_rest=100,
            co2_rest=100,
            wtr_disp_active=False,
            firm_upd_avlb=False,
            set_point_cooling=7,
            clean_mode_state=0,
            err_bits=0,
        )
    )
    client.get_device_identity = AsyncMock(
        return_value=BlancoUnitIdentity(
            serial_no="123456",
            service_code="ABCDEF",
        )
    )
    client.get_wifi_info = AsyncMock(
        return_value=BlancoUnitWifiInfo(
            cloud_connect=True,
            ssid="TestSSID",
            signal=-50,
            ip="192.168.1.100",
            ble_mac="AA:BB:CC:DD:EE:FF",
            wifi_mac="11:22:33:44:55:66",
            gateway="192.168.1.1",
            gateway_mac="AA:BB:CC:DD:EE:00",
            subnet="255.255.255.0",
        )
    )
    client.disconnect = AsyncMock()
    client.set_temperature = AsyncMock()
    client.set_water_hardness = AsyncMock()
    client.dispense_water = AsyncMock()
    client.change_pin = AsyncMock()
    client.set_calibration_still = AsyncMock()
    client.set_calibration_soda = AsyncMock()
    client.scan_wifi_networks = AsyncMock(
        return_value=[
            BlancoUnitWifiNetwork(ssid="TestWiFi", signal=66, auth_mode=3),
            BlancoUnitWifiNetwork(ssid="OtherWiFi", signal=40, auth_mode=3),
        ]
    )
    client.connect_wifi = AsyncMock()
    client.disconnect_wifi = AsyncMock()
    client.allow_cloud_services = AsyncMock()
    client.factory_reset = AsyncMock()
    return client


async def test_coordinator_init(
    hass: HomeAssistant, mock_device, mock_config_entry
) -> None:
    """Test coordinator initialization."""

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient"
        ) as mock_client_class,
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ) as mock_track_unavailable,
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ) as mock_register_callback,
    ):
        mock_client_class.return_value = MagicMock()

        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        assert coordinator.address == "AA:BB:CC:DD:EE:FF"
        assert coordinator.mac_address == "AA:BB:CC:DD:EE:FF"
        assert coordinator.update_interval == timedelta(minutes=1)

        mock_track_unavailable.assert_called_once()
        mock_register_callback.assert_called_once()


async def test_coordinator_available_callback(
    hass: HomeAssistant, mock_device, mock_config_entry
) -> None:
    """Test available callback triggers refresh."""

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient"
        ) as mock_client_class,
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
    ):
        mock_client_class.return_value = MagicMock()

        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        info = MagicMock(spec=BluetoothServiceInfoBleak)
        info.address = "AA:BB:CC:DD:EE:FF"

        with patch.object(coordinator, "async_request_refresh") as mock_refresh:
            coordinator._available_callback(info, None)
            await hass.async_block_till_done()

            mock_refresh.assert_called_once()


async def test_coordinator_unavailable_callback(
    hass: HomeAssistant, mock_device, mock_config_entry
) -> None:
    """Test unavailable callback sets device unavailable."""

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient"
        ) as mock_client_class,
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
    ):
        mock_client = MagicMock()
        mock_client.is_connected = True
        mock_client.mtu_size = 517
        mock_client_class.return_value = mock_client

        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        # Set initial data
        coordinator.data = BlancoUnitData(
            connected=True,
            available=True,
            device_id="test_device_id",
        )

        info = MagicMock(spec=BluetoothServiceInfoBleak)
        info.address = "AA:BB:CC:DD:EE:FF"

        with patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_rediscover_address"
        ) as mock_rediscover:
            coordinator._unavailable_callback(info)

            mock_rediscover.assert_called_once_with(hass, "AA:BB:CC:DD:EE:FF")
            assert coordinator.data.available is False


async def test_coordinator_unload(
    hass: HomeAssistant, mock_device, mock_config_entry, mock_client
) -> None:
    """Test coordinator unload."""
    unsub_unavailable = MagicMock()
    unsub_available = MagicMock()

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable",
            return_value=unsub_unavailable,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback",
            return_value=unsub_available,
        ),
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        await coordinator.unload()

        unsub_unavailable.assert_called_once()
        unsub_available.assert_called_once()
        mock_client.disconnect.assert_called_once()


async def test_coordinator_refresh_data(
    hass: HomeAssistant, mock_device, mock_config_entry, mock_client
) -> None:
    """Test refresh_data method."""

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        with patch.object(coordinator, "async_request_refresh") as mock_refresh:
            await coordinator.refresh_data()
            await hass.async_block_till_done()

            mock_refresh.assert_called_once()


async def test_coordinator_disconnect(
    hass: HomeAssistant, mock_device, mock_config_entry, mock_client
) -> None:
    """Test disconnect method."""

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        await coordinator.disconnect()

        mock_client.disconnect.assert_called_once()


async def test_coordinator_set_temperature(
    hass: HomeAssistant, mock_device, mock_config_entry, mock_client
) -> None:
    """Test set_temperature method."""

    # Update mock to return the temperature we're setting
    mock_client.get_settings = AsyncMock(
        return_value=BlancoUnitSettings(
            calib_still_wtr=5,
            calib_soda_wtr=5,
            filter_life_tm=365,
            post_flush_quantity=100,
            set_point_cooling=8,  # Match the temperature we're setting
            wtr_hardness=5,
        )
    )

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        coordinator.data = BlancoUnitData(
            connected=True,
            available=True,
            device_id="test_device_id",
        )

        await coordinator.set_temperature(8)

        mock_client.set_temperature.assert_called_once_with(8)
        mock_client.get_settings.assert_called_once()


async def test_coordinator_set_temperature_verification_failed(
    hass: HomeAssistant, mock_device, mock_config_entry, mock_client
) -> None:
    """Test set_temperature when verification fails."""

    # Make get_settings return different value than set
    mock_client.get_settings = AsyncMock(
        return_value=BlancoUnitSettings(
            calib_still_wtr=5,
            calib_soda_wtr=5,
            filter_life_tm=365,
            post_flush_quantity=100,
            set_point_cooling=7,  # Different from the 8 we're trying to set
            wtr_hardness=5,
        )
    )

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        coordinator.data = BlancoUnitData(
            connected=True,
            available=True,
            device_id="test_device_id",
        )

        with pytest.raises(ServiceValidationError, match="not_saved_temperature"):
            await coordinator.set_temperature(8)


async def test_coordinator_set_water_hardness(
    hass: HomeAssistant, mock_device, mock_config_entry, mock_client
) -> None:
    """Test set_water_hardness method."""

    # Update mock to return the hardness we're setting
    mock_client.get_settings = AsyncMock(
        return_value=BlancoUnitSettings(
            calib_still_wtr=5,
            calib_soda_wtr=5,
            filter_life_tm=365,
            post_flush_quantity=100,
            set_point_cooling=7,
            wtr_hardness=7,  # Match the hardness we're setting
        )
    )

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        coordinator.data = BlancoUnitData(
            connected=True,
            available=True,
            device_id="test_device_id",
        )

        await coordinator.set_water_hardness(7)

        mock_client.set_water_hardness.assert_called_once_with(7)
        mock_client.get_settings.assert_called_once()


async def test_coordinator_set_water_hardness_verification_failed(
    hass: HomeAssistant, mock_device, mock_config_entry, mock_client
) -> None:
    """Test set_water_hardness when verification fails."""

    # Make get_settings return different value than set
    mock_client.get_settings = AsyncMock(
        return_value=BlancoUnitSettings(
            calib_still_wtr=5,
            calib_soda_wtr=5,
            filter_life_tm=365,
            post_flush_quantity=100,
            set_point_cooling=7,
            wtr_hardness=5,  # Different from the 7 we're trying to set
        )
    )

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        coordinator.data = BlancoUnitData(
            connected=True,
            available=True,
            device_id="test_device_id",
        )

        with pytest.raises(ServiceValidationError, match="not_saved_water_hardness"):
            await coordinator.set_water_hardness(7)


async def test_coordinator_dispense_water(
    hass: HomeAssistant, mock_device, mock_config_entry, mock_client
) -> None:
    """Test dispense_water method."""

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        with patch.object(coordinator, "async_request_refresh") as mock_refresh:
            await coordinator.dispense_water(500, 2)
            await hass.async_block_till_done()

            mock_client.dispense_water.assert_called_once_with(500, 2)
            mock_refresh.assert_called_once()


async def test_coordinator_change_pin(
    hass: HomeAssistant, mock_device, mock_config_entry, mock_client
) -> None:
    """Test change_pin method."""

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        await coordinator.change_pin("54321")

        mock_client.change_pin.assert_called_once_with("54321")
        mock_client.disconnect.assert_called_once()


async def test_coordinator_set_calibration_still(
    hass: HomeAssistant, mock_device, mock_config_entry, mock_client
) -> None:
    """Test set_calibration_still method."""

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        coordinator.data = BlancoUnitData(
            connected=True,
            available=True,
            device_id="test_device_id",
        )

        await coordinator.set_calibration_still(7)

        mock_client.set_calibration_still.assert_called_once_with(7)
        mock_client.get_settings.assert_called_once()


async def test_coordinator_set_calibration_soda(
    hass: HomeAssistant, mock_device, mock_config_entry, mock_client
) -> None:
    """Test set_calibration_soda method."""

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        coordinator.data = BlancoUnitData(
            connected=True,
            available=True,
            device_id="test_device_id",
        )

        await coordinator.set_calibration_soda(8)

        mock_client.set_calibration_soda.assert_called_once_with(8)
        mock_client.get_settings.assert_called_once()


async def test_coordinator_connection_changed(
    hass: HomeAssistant, mock_device, mock_config_entry, mock_client
) -> None:
    """Test _connection_changed callback."""

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        coordinator.data = BlancoUnitData(
            connected=True,
            available=True,
            device_id="test_device_id",
        )

        coordinator._connection_changed(False)

        assert coordinator.data.connected is False


async def test_coordinator_async_update_data_success(
    hass: HomeAssistant, mock_device, mock_config_entry, mock_client
) -> None:
    """Test successful data update."""

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        data = await coordinator._async_update_data()

        assert data.connected is True
        assert data.available is True
        assert data.device_id == "test_device_id"
        assert data.system_info is not None
        assert data.settings is not None
        assert data.status is not None
        assert data.identity is not None
        assert data.wifi_info is not None


async def test_coordinator_async_update_data_auth_error(
    hass: HomeAssistant, mock_device, mock_config_entry, mock_client
) -> None:
    """Test data update with authentication error."""

    mock_client.get_system_info = AsyncMock(
        side_effect=BlancoUnitAuthenticationError("Auth failed")
    )

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_rediscover_address"
        ),
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        with pytest.raises(ConfigEntryAuthFailed):
            await coordinator._async_update_data()


async def test_coordinator_async_update_data_connection_error(
    hass: HomeAssistant, mock_device, mock_config_entry, mock_client
) -> None:
    """Test data update with connection error."""

    mock_client.get_system_info = AsyncMock(side_effect=BleakConnectionError("Error"))

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        # Set initial data so _set_unavailable can work properly
        coordinator.data = BlancoUnitData(
            connected=True,
            available=True,
            device_id="test_device_id",
        )

        with pytest.raises(UpdateFailed):
            await coordinator._async_update_data()


async def test_coordinator_async_update_data_not_found_error(
    hass: HomeAssistant, mock_device, mock_config_entry, mock_client
) -> None:
    """Test data update with device not found error."""

    mock_client.get_system_info = AsyncMock(side_effect=BleakNotFoundError("Error"))

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_rediscover_address"
        ),
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        # Set initial data so _set_unavailable can work properly
        coordinator.data = BlancoUnitData(
            connected=True,
            available=True,
            device_id="test_device_id",
        )

        with pytest.raises(UpdateFailed):
            await coordinator._async_update_data()


async def test_coordinator_async_update_data_generic_error(
    hass: HomeAssistant, mock_device, mock_config_entry, mock_client
) -> None:
    """Test data update with generic error."""

    mock_client.get_system_info = AsyncMock(side_effect=ValueError("Error"))

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_rediscover_address"
        ),
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        # Set initial data so _set_unavailable can work properly
        coordinator.data = BlancoUnitData(
            connected=True,
            available=True,
            device_id="test_device_id",
        )

        with pytest.raises(UpdateFailed):
            await coordinator._async_update_data()


async def test_coordinator_call_auth_error(
    hass: HomeAssistant, mock_device, mock_config_entry, mock_client
) -> None:
    """Test _call method with authentication error."""

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        async def failing_func():
            raise BlancoUnitAuthenticationError("Auth failed")

        with pytest.raises(HomeAssistantError) as exc_info:
            await coordinator._call(failing_func)

        # ConfigEntryAuthFailed would not start reauth outside of a poll
        assert not isinstance(exc_info.value, ConfigEntryAuthFailed)
        assert exc_info.value.translation_key == "error_invalid_authentication"
        mock_config_entry.async_start_reauth.assert_called_once_with(hass)


async def test_coordinator_call_connection_error(
    hass: HomeAssistant, mock_device, mock_config_entry, mock_client
) -> None:
    """Test _call method with connection error."""

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_rediscover_address"
        ),
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        coordinator.data = BlancoUnitData(
            connected=True,
            available=True,
            device_id="test_device_id",
        )

        async def failing_func():
            raise BleakConnectionError("Error")

        with pytest.raises(HomeAssistantError) as exc_info:
            await coordinator._call(failing_func)

        # the unit failed, the user's input was not invalid
        assert not isinstance(exc_info.value, ServiceValidationError)
        assert exc_info.value.translation_key == "error_device_not_found"
        assert coordinator.data.available is False


async def test_coordinator_call_not_found_error(
    hass: HomeAssistant, mock_device, mock_config_entry, mock_client
) -> None:
    """Test _call method with not found error."""

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_rediscover_address"
        ),
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        coordinator.data = BlancoUnitData(
            connected=True,
            available=True,
            device_id="test_device_id",
        )

        async def failing_func():
            raise BleakNotFoundError("Error")

        with pytest.raises(HomeAssistantError) as exc_info:
            await coordinator._call(failing_func)

        # the unit failed, the user's input was not invalid
        assert not isinstance(exc_info.value, ServiceValidationError)
        assert exc_info.value.translation_key == "error_device_not_found"
        assert coordinator.data.available is False


async def test_coordinator_call_generic_error(
    hass: HomeAssistant, mock_device, mock_config_entry, mock_client
) -> None:
    """Test _call method with generic error."""

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_rediscover_address"
        ),
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        coordinator.data = BlancoUnitData(
            connected=True,
            available=True,
            device_id="test_device_id",
        )

        async def failing_func():
            raise ValueError("Error")

        with pytest.raises(HomeAssistantError) as exc_info:
            await coordinator._call(failing_func)

        # the unit failed, the user's input was not invalid
        assert not isinstance(exc_info.value, ServiceValidationError)
        assert exc_info.value.translation_key == "error_unknown"
        assert coordinator.data.available is False


async def test_coordinator_set_unavailable_with_no_data(
    hass: HomeAssistant, mock_device, mock_config_entry, mock_client
) -> None:
    """Test _set_unavailable when no data exists yet."""

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_rediscover_address"
        ) as mock_rediscover,
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        coordinator.data = None

        coordinator._set_unavailable()

        # Should still trigger rediscovery
        mock_rediscover.assert_called_once_with(hass, "AA:BB:CC:DD:EE:FF")


async def test_coordinator_scan_wifi_networks(
    hass: HomeAssistant, mock_device, mock_config_entry, mock_client
) -> None:
    """Test scan_wifi_networks method."""

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        result = await coordinator.scan_wifi_networks()

        mock_client.scan_wifi_networks.assert_called_once()
        assert isinstance(result, list)
        assert len(result) == 2


async def test_coordinator_connect_wifi(
    hass: HomeAssistant, mock_device, mock_config_entry, mock_client
) -> None:
    """Test connect_wifi method."""

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        coordinator.data = BlancoUnitData(
            connected=True,
            available=True,
            device_id="test_device_id",
        )

        await coordinator.connect_wifi("TestSSID", "password123")


async def test_coordinator_disconnect_wifi(
    hass: HomeAssistant, mock_device, mock_config_entry, mock_client
) -> None:
    """Test disconnect_wifi method."""

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        coordinator.data = BlancoUnitData(
            connected=True,
            available=True,
            device_id="test_device_id",
        )

        await coordinator.disconnect_wifi()


async def test_coordinator_allow_cloud_services(
    hass: HomeAssistant, mock_device, mock_config_entry, mock_client
) -> None:
    """Test allow_cloud_services method."""

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        await coordinator.allow_cloud_services("test_id")

        mock_client.allow_cloud_services.assert_called_once_with("test_id")


async def test_coordinator_allow_cloud_services_default_rca(
    hass: HomeAssistant, mock_device, mock_config_entry, mock_client
) -> None:
    """Test allow_cloud_services method with default rca_id."""

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        await coordinator.allow_cloud_services()

        mock_client.allow_cloud_services.assert_called_once_with("")


async def test_coordinator_factory_reset(
    hass: HomeAssistant, mock_device, mock_config_entry, mock_client
) -> None:
    """Test factory_reset method."""

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        await coordinator.factory_reset()


async def test_random_mac_listens_for_the_advertised_service(
    hass: HomeAssistant, mock_device, mock_config_entry
) -> None:
    """The device advertises SERVICE_UUID, never the characteristic UUID."""
    from custom_components.blanco_unit_ha.const import (
        RANDOM_MAC_PLACEHOLDER,
        SERVICE_UUID,
    )

    mock_config_entry.data = {CONF_MAC: RANDOM_MAC_PLACEHOLDER, CONF_PIN: "12345"}
    with (
        patch("custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient"),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ) as mock_register_callback,
    ):
        BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

    matcher = mock_register_callback.call_args.args[2]
    assert matcher["service_uuid"] == SERVICE_UUID


@pytest.mark.parametrize(("stored", "expected"), [("01234", "01234"), (1234, "01234")])
async def test_pin_is_padded_to_five_digits(
    hass: HomeAssistant, mock_device, mock_config_entry, stored, expected: str
) -> None:
    """Older versions stored the PIN as a number and lost its leading zero."""
    mock_config_entry.data = {CONF_MAC: "AA:BB:CC:DD:EE:FF", CONF_PIN: stored}
    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient"
        ) as mock_client_class,
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
    ):
        BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

    assert mock_client_class.call_args.kwargs["pin"] == expected


async def test_coordinator_change_pin_rejected(
    hass: HomeAssistant, mock_device, mock_config_entry, mock_client
) -> None:
    """A PIN change the unit does not acknowledge is an error, not a success."""
    mock_client.change_pin = AsyncMock(return_value=False)

    with (
        patch(
            "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_track_unavailable"
        ),
        patch(
            "custom_components.blanco_unit_ha.coordinator.bluetooth.async_register_callback"
        ),
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)

        with pytest.raises(HomeAssistantError) as exc_info:
            await coordinator.change_pin("54321")

        assert exc_info.value.translation_key == "pin_change_rejected"
        mock_client.disconnect.assert_not_called()


PATCH_CLIENT = "custom_components.blanco_unit_ha.coordinator.BlancoUnitBluetoothClient"
PATCH_BLUETOOTH = "custom_components.blanco_unit_ha.coordinator.bluetooth"


@pytest.fixture
def coordinator(hass: HomeAssistant, mock_device, mock_config_entry, mock_client):
    """Create a coordinator on the mocked client that already has data."""
    with (
        patch(PATCH_CLIENT, return_value=mock_client),
        patch(f"{PATCH_BLUETOOTH}.async_track_unavailable"),
        patch(f"{PATCH_BLUETOOTH}.async_register_callback"),
        patch(f"{PATCH_BLUETOOTH}.async_rediscover_address"),
    ):
        coordinator = BlancoUnitCoordinator(hass, mock_config_entry, mock_device)
        coordinator.data = BlancoUnitData(
            connected=True, available=True, device_id="test_device_id"
        )
        yield coordinator


@pytest.mark.parametrize(
    ("method", "args"),
    [
        ("dispense_water", (500, 2)),
        ("connect_wifi", ("TestSSID", "password123")),
        ("disconnect_wifi", ()),
        ("allow_cloud_services", ("test_id",)),
        ("factory_reset", ()),
        ("set_calibration_still", (7,)),
        ("set_calibration_soda", (8,)),
    ],
)
async def test_coordinator_command_rejected(
    coordinator: BlancoUnitCoordinator, mock_client, method: str, args: tuple
) -> None:
    """A command the unit does not acknowledge is an error, not a success."""
    setattr(mock_client, method, AsyncMock(return_value=False))

    with (
        patch.object(coordinator, "async_request_refresh") as mock_refresh,
        pytest.raises(HomeAssistantError) as exc_info,
    ):
        await getattr(coordinator, method)(*args)

    assert exc_info.value.translation_key == "command_rejected"
    assert not isinstance(exc_info.value, ServiceValidationError)
    getattr(mock_client, method).assert_awaited_once_with(*args)
    mock_refresh.assert_not_called()


async def test_coordinator_setting_rejected_although_the_value_matches(
    coordinator: BlancoUnitCoordinator, mock_client
) -> None:
    """The settings are read back even when the unit rejects the write."""
    mock_client.set_water_hardness = AsyncMock(return_value=False)

    with pytest.raises(HomeAssistantError) as exc_info:
        await coordinator.set_water_hardness(5)

    assert exc_info.value.translation_key == "command_rejected"
    assert coordinator.data.settings is mock_client.get_settings.return_value


async def test_coordinator_set_heating_temperature_verification_failed(
    coordinator: BlancoUnitCoordinator, mock_client
) -> None:
    """A heating temperature the unit did not save names both values."""
    mock_client.set_heating_temperature = AsyncMock(return_value=True)

    with pytest.raises(ServiceValidationError) as exc_info:
        await coordinator.set_heating_temperature(95)

    assert exc_info.value.translation_key == "not_saved_heating_temperature"
    assert exc_info.value.translation_placeholders == {"expected": "95", "actual": "0"}
    mock_client.set_heating_temperature.assert_awaited_once_with(95)


async def test_coordinator_refresh_is_awaited_after_dispensing(
    coordinator: BlancoUnitCoordinator, mock_client
) -> None:
    """The new state is there when the service call returns."""
    mock_client.dispense_water = AsyncMock(return_value=True)

    with patch.object(coordinator, "async_request_refresh") as mock_refresh:
        await coordinator.dispense_water(500, 2)

    mock_refresh.assert_awaited_once()


@pytest.mark.parametrize(
    ("error", "translation_key", "available"),
    [
        (BleakConnectionError("Error"), "error_device_not_found", True),
        (BleakNotFoundError("Error"), "error_device_not_found", False),
        (ValueError("Error"), "error_unknown", False),
    ],
)
async def test_coordinator_failed_poll_translation(
    coordinator: BlancoUnitCoordinator,
    mock_client,
    error: Exception,
    translation_key: str,
    available: bool,
) -> None:
    """A failed poll names its cause; a refused connection keeps the flag."""
    mock_client.get_system_info = AsyncMock(side_effect=error)

    with pytest.raises(UpdateFailed) as exc_info:
        await coordinator._async_update_data()

    assert exc_info.value.translation_key == translation_key
    assert coordinator.data.available is available
