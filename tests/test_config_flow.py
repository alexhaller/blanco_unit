"""Tests for the Blanco Unit config flow."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import probatio
import pytest
from homeassistant.config_entries import (
    SOURCE_BLUETOOTH,
    SOURCE_REAUTH,
    SOURCE_RECONFIGURE,
    SOURCE_USER,
)
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant.common import MockConfigEntry

from custom_components.blanco_unit_ha.client import PinValidationResult
from custom_components.blanco_unit_ha.config_flow import _has_random_address
from custom_components.blanco_unit_ha.const import (
    CONF_DEV_ID,
    CONF_ERROR,
    CONF_MAC,
    CONF_NAME,
    CONF_PIN,
    DOMAIN,
    RANDOM_MAC_PLACEHOLDER,
    SERVICE_UUID,
)

MOCKED_CONF_MAC = "AA:BB:CC:DD:EE:FF"
MOCKED_CONF_NAME = "Test Blanco Unit"
MOCKED_CONF_PIN = "01234"
MOCKED_CONF_DEV_ID = "test_device_id"

MOCKED_CONFIG: dict[str, Any] = {
    CONF_MAC: MOCKED_CONF_MAC,
    CONF_NAME: MOCKED_CONF_NAME,
    CONF_PIN: MOCKED_CONF_PIN,
}


@pytest.fixture
def mock_bluetooth_device():
    """Create a mock Bluetooth device."""
    device = AsyncMock()
    device.address = MOCKED_CONF_MAC
    device.name = MOCKED_CONF_NAME
    return device


@pytest.fixture
def mock_bleak_client():
    """Create a mock Bleak client."""
    client = AsyncMock()
    client.is_connected = True
    client.mtu_size = 517
    client.disconnect = AsyncMock()
    return client


@pytest.fixture
def mock_discovery():
    """Mock Bluetooth discovery info."""
    discovery = AsyncMock()
    discovery.address = MOCKED_CONF_MAC
    discovery.name = MOCKED_CONF_NAME
    return discovery


# -------------------------------
# User Flow Tests
# -------------------------------


@patch("custom_components.blanco_unit_ha.config_flow.validate_pin")
@patch("custom_components.blanco_unit_ha.client.establish_connection")
@patch(
    "custom_components.blanco_unit_ha.config_flow.bluetooth.async_ble_device_from_address"
)
async def test_user_flow_success(
    mock_device_from_address: AsyncMock,
    mock_establish_connection: AsyncMock,
    mock_validate_pin: AsyncMock,
    hass: HomeAssistant,
    mock_bluetooth_device,
    mock_bleak_client,
) -> None:
    """Test successful user configuration flow."""
    mock_device_from_address.return_value = mock_bluetooth_device
    mock_establish_connection.return_value = mock_bleak_client
    mock_validate_pin.return_value = PinValidationResult(True, "test_device_id", 2)

    # Initialize flow
    flow_result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert flow_result["type"] is FlowResultType.FORM
    assert flow_result["step_id"] == "user"

    # Configure with valid data
    configure_result = await hass.config_entries.flow.async_configure(
        flow_result["flow_id"],
        MOCKED_CONFIG,
    )

    mock_validate_pin.assert_awaited_once()

    assert configure_result["type"] is FlowResultType.CREATE_ENTRY
    assert configure_result["title"] == MOCKED_CONF_NAME
    assert configure_result["data"][CONF_MAC] == MOCKED_CONF_MAC
    assert configure_result["data"][CONF_PIN] == MOCKED_CONF_PIN


async def test_user_flow_already_configured(hass: HomeAssistant) -> None:
    """Test user flow aborts when device is already configured."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=MOCKED_CONF_MAC,
        data=MOCKED_CONFIG,
    )
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.blanco_unit_ha.config_flow.validate_pin",
            return_value=PinValidationResult(True, MOCKED_CONF_DEV_ID, 2),
        ),
        patch(
            "custom_components.blanco_unit_ha.client.establish_connection",
            return_value=AsyncMock(
                is_connected=True, mtu_size=517, disconnect=AsyncMock()
            ),
        ),
        patch(
            "custom_components.blanco_unit_ha.config_flow.bluetooth.async_ble_device_from_address",
            return_value=AsyncMock(address=MOCKED_CONF_MAC, name=MOCKED_CONF_NAME),
        ),
    ):
        flow_result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_USER}
        )

        configure_result = await hass.config_entries.flow.async_configure(
            flow_result["flow_id"],
            MOCKED_CONFIG,
        )

        assert configure_result["type"] is FlowResultType.ABORT
        assert configure_result["reason"] == "already_configured"


async def test_user_flow_invalid_mac(hass: HomeAssistant) -> None:
    """An address Bluetooth does not know ends in the device-not-found error."""
    flow_result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )

    configure_result = await hass.config_entries.flow.async_configure(
        flow_result["flow_id"],
        {**MOCKED_CONFIG, CONF_MAC: "INVALID-MAC"},
    )

    assert configure_result["type"] is FlowResultType.FORM
    assert configure_result["errors"][CONF_ERROR] == "error_device_not_found"


async def test_user_flow_invalid_pin_format(hass: HomeAssistant) -> None:
    """Test user flow with invalid PIN format."""
    flow_result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )

    configure_result = await hass.config_entries.flow.async_configure(
        flow_result["flow_id"],
        {**MOCKED_CONFIG, CONF_PIN: "123"},  # Only 3 digits
    )

    assert configure_result["type"] is FlowResultType.FORM
    assert configure_result["errors"][CONF_ERROR] == "invalid_pin_format"


@patch(
    "custom_components.blanco_unit_ha.config_flow.bluetooth.async_ble_device_from_address"
)
async def test_user_flow_device_not_found(
    mock_device_from_address: AsyncMock,
    hass: HomeAssistant,
) -> None:
    """Test user flow when device is not found."""
    mock_device_from_address.return_value = None

    flow_result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )

    configure_result = await hass.config_entries.flow.async_configure(
        flow_result["flow_id"],
        MOCKED_CONFIG,
    )

    assert configure_result["type"] is FlowResultType.FORM
    assert configure_result["errors"][CONF_ERROR] == "error_device_not_found"


@patch("custom_components.blanco_unit_ha.config_flow.validate_pin")
@patch("custom_components.blanco_unit_ha.client.establish_connection")
@patch(
    "custom_components.blanco_unit_ha.config_flow.bluetooth.async_ble_device_from_address"
)
async def test_user_flow_invalid_authentication(
    mock_device_from_address: AsyncMock,
    mock_establish_connection: AsyncMock,
    mock_validate_pin: AsyncMock,
    hass: HomeAssistant,
    mock_bluetooth_device,
    mock_bleak_client,
) -> None:
    """Test user flow with invalid authentication."""
    mock_device_from_address.return_value = mock_bluetooth_device
    mock_establish_connection.return_value = mock_bleak_client
    mock_validate_pin.return_value = PinValidationResult(False, "devId", 2)

    flow_result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )

    configure_result = await hass.config_entries.flow.async_configure(
        flow_result["flow_id"],
        MOCKED_CONFIG,
    )

    assert configure_result["type"] is FlowResultType.FORM
    assert configure_result["errors"][CONF_ERROR] == "error_invalid_authentication"


@patch(
    "custom_components.blanco_unit_ha.config_flow.bluetooth.async_ble_device_from_address"
)
async def test_user_flow_unknown_error(
    mock_device_from_address: AsyncMock,
    hass: HomeAssistant,
) -> None:
    """Test user flow with unknown error."""
    mock_device_from_address.side_effect = Exception("Unknown error")

    flow_result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )

    configure_result = await hass.config_entries.flow.async_configure(
        flow_result["flow_id"],
        MOCKED_CONFIG,
    )

    assert configure_result["type"] is FlowResultType.FORM
    assert configure_result["errors"][CONF_ERROR] == "error_unknown"


# -------------------------------
# Bluetooth Discovery Flow Tests
# -------------------------------


async def test_bluetooth_discovery(
    hass: HomeAssistant,
    mock_discovery,
) -> None:
    """Test Bluetooth discovery flow."""
    flow_result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_BLUETOOTH},
        data=mock_discovery,
    )

    assert flow_result["type"] is FlowResultType.FORM
    assert flow_result["step_id"] == "user"

    flow = hass.config_entries.flow.async_get(flow_result["flow_id"])
    assert flow["context"]["unique_id"] == MOCKED_CONF_MAC
    assert flow["context"]["title_placeholders"] == {
        "name": f"{MOCKED_CONF_NAME} ({MOCKED_CONF_MAC})"
    }


async def test_bluetooth_discovery_of_a_second_unit(
    hass: HomeAssistant,
    mock_discovery,
) -> None:
    """A configured unit does not hide the discovery of another one."""
    MockConfigEntry(
        domain=DOMAIN,
        unique_id="11:22:33:44:55:66",
        data={**MOCKED_CONFIG, CONF_MAC: "11:22:33:44:55:66"},
    ).add_to_hass(hass)

    flow_result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_BLUETOOTH},
        data=mock_discovery,
    )

    assert flow_result["type"] is FlowResultType.FORM
    assert flow_result["step_id"] == "user"


async def test_bluetooth_discovery_same_unit_twice(
    hass: HomeAssistant,
    mock_discovery,
) -> None:
    """A unit that is already offered is not offered a second time."""
    await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_BLUETOOTH},
        data=mock_discovery,
    )
    flow_result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_BLUETOOTH},
        data=mock_discovery,
    )

    assert flow_result["type"] is FlowResultType.ABORT
    assert flow_result["reason"] == "already_in_progress"


async def test_bluetooth_discovery_already_configured_in_other_case(
    hass: HomeAssistant,
    mock_discovery,
) -> None:
    """An entry taken over from the old domain may spell its address differently."""
    MockConfigEntry(
        domain=DOMAIN,
        unique_id=MOCKED_CONF_MAC.lower(),
        data=MOCKED_CONFIG,
    ).add_to_hass(hass)

    flow_result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_BLUETOOTH},
        data=mock_discovery,
    )

    assert flow_result["type"] is FlowResultType.ABORT
    assert flow_result["reason"] == "already_configured"


async def test_bluetooth_discovery_random_address_with_a_unit_set_up(
    hass: HomeAssistant,
    mock_discovery,
) -> None:
    """A changing address cannot tell a new unit from the one that is set up."""
    mock_discovery.device.details = MagicMock(address_type="random")
    MockConfigEntry(
        domain=DOMAIN,
        unique_id=MOCKED_CONF_DEV_ID,
        data={
            **MOCKED_CONFIG,
            CONF_MAC: RANDOM_MAC_PLACEHOLDER,
            CONF_DEV_ID: MOCKED_CONF_DEV_ID,
        },
    ).add_to_hass(hass)

    flow_result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_BLUETOOTH},
        data=mock_discovery,
    )

    assert flow_result["type"] is FlowResultType.ABORT
    assert flow_result["reason"] == "already_configured"


@patch("custom_components.blanco_unit_ha.config_flow.validate_pin")
@patch("custom_components.blanco_unit_ha.client.establish_connection")
async def test_bluetooth_discovery_creates_the_entry(
    mock_establish_connection: AsyncMock,
    mock_validate_pin: AsyncMock,
    hass: HomeAssistant,
    mock_discovery,
    mock_bleak_client,
) -> None:
    """The discovered unit is set up under the address the discovery used."""
    mock_discovery.device = MagicMock(address=MOCKED_CONF_MAC, details={})
    mock_discovery.device.name = MOCKED_CONF_NAME
    mock_establish_connection.return_value = mock_bleak_client
    mock_validate_pin.return_value = PinValidationResult(True, MOCKED_CONF_DEV_ID, 2)

    flow_result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_BLUETOOTH},
        data=mock_discovery,
    )
    with patch("custom_components.blanco_unit_ha.async_setup_entry", return_value=True):
        configure_result = await hass.config_entries.flow.async_configure(
            flow_result["flow_id"],
            MOCKED_CONFIG,
        )
        await hass.async_block_till_done()

    assert configure_result["type"] is FlowResultType.CREATE_ENTRY
    assert configure_result["result"].unique_id == MOCKED_CONF_MAC
    assert configure_result["data"][CONF_MAC] == MOCKED_CONF_MAC
    assert (
        mock_establish_connection.await_args.kwargs["device"] is mock_discovery.device
    )


async def test_bluetooth_discovery_already_configured(
    hass: HomeAssistant,
    mock_discovery,
) -> None:
    """Test Bluetooth discovery when device is already configured."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=MOCKED_CONF_MAC,
        data=MOCKED_CONFIG,
    )
    entry.add_to_hass(hass)

    flow_result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_BLUETOOTH},
        data=mock_discovery,
    )

    assert flow_result["type"] is FlowResultType.ABORT
    assert flow_result["reason"] == "already_configured"


# -------------------------------
# Reauth Flow Tests
# -------------------------------


@patch("custom_components.blanco_unit_ha.config_flow.validate_pin")
@patch("custom_components.blanco_unit_ha.client.establish_connection")
@patch(
    "custom_components.blanco_unit_ha.config_flow.bluetooth.async_ble_device_from_address"
)
async def test_reauth_flow_success(
    mock_device_from_address: AsyncMock,
    mock_establish_connection: AsyncMock,
    mock_validate_pin: AsyncMock,
    hass: HomeAssistant,
    mock_bluetooth_device,
    mock_bleak_client,
) -> None:
    """Test successful reauth flow."""
    mock_device_from_address.return_value = mock_bluetooth_device
    mock_establish_connection.return_value = mock_bleak_client
    mock_validate_pin.return_value = PinValidationResult(True, MOCKED_CONF_DEV_ID, 2)

    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=MOCKED_CONF_MAC,
        data=MOCKED_CONFIG,
    )
    entry.add_to_hass(hass)

    flow_result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_REAUTH, "entry_id": entry.entry_id},
    )

    assert flow_result["type"] is FlowResultType.FORM

    configure_result = await hass.config_entries.flow.async_configure(
        flow_result["flow_id"],
        MOCKED_CONFIG,
    )

    assert configure_result["type"] is FlowResultType.ABORT
    assert configure_result["reason"] == "reauth_successful"


@patch("custom_components.blanco_unit_ha.config_flow.validate_pin")
async def test_reauth_flow_asks_before_testing_a_pin(
    mock_validate_pin: AsyncMock, hass: HomeAssistant
) -> None:
    """Reauth starts with the entry's data and must not test the rejected PIN."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=MOCKED_CONF_MAC,
        data=MOCKED_CONFIG,
    )
    entry.add_to_hass(hass)

    flow_result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_REAUTH, "entry_id": entry.entry_id},
        data=entry.data,
    )

    assert flow_result["type"] is FlowResultType.FORM
    assert flow_result["step_id"] == "reauth_confirm"
    assert not flow_result["errors"]
    mock_validate_pin.assert_not_called()

    # the rejected PIN is not shown again, and a new one is typed masked
    schema = flow_result["data_schema"]
    with pytest.raises(probatio.Invalid):
        schema({})
    assert schema({CONF_PIN: "54321"})[CONF_MAC] == MOCKED_CONF_MAC
    assert schema.schema[CONF_PIN].config["type"] == "password"


@patch("custom_components.blanco_unit_ha.config_flow.validate_pin")
@patch("custom_components.blanco_unit_ha.client.establish_connection")
@patch(
    "custom_components.blanco_unit_ha.config_flow.bluetooth.async_ble_device_from_address"
)
async def test_reauth_flow_wrong_device(
    mock_device_from_address: AsyncMock,
    mock_establish_connection: AsyncMock,
    mock_validate_pin: AsyncMock,
    hass: HomeAssistant,
    mock_bleak_client,
) -> None:
    """Test reauth flow with wrong device (random MAC, dev_id mismatch)."""
    # Create a mock device with random MAC so dev_id is used as unique_id
    mock_device = AsyncMock()
    mock_device.address = MOCKED_CONF_MAC
    mock_device.name = MOCKED_CONF_NAME
    mock_device.details = MagicMock()
    mock_device.details.address_type = "random"

    mock_device_from_address.return_value = mock_device
    mock_establish_connection.return_value = mock_bleak_client
    # Return a different dev_id than the one stored in the entry
    mock_validate_pin.return_value = PinValidationResult(True, "different_dev_id", 2)

    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=MOCKED_CONF_DEV_ID,
        data=MOCKED_CONFIG,
    )
    entry.add_to_hass(hass)

    flow_result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_REAUTH, "entry_id": entry.entry_id},
    )

    configure_result = await hass.config_entries.flow.async_configure(
        flow_result["flow_id"],
        MOCKED_CONFIG,
    )

    assert configure_result["type"] is FlowResultType.ABORT
    assert configure_result["reason"] == "wrong_device"


def _bluez_device(address_type: str) -> MagicMock:
    """Return a device the way BlueZ and habluetooth's HCI scanner describe it."""
    device = MagicMock()
    device.address = MOCKED_CONF_MAC
    device.name = MOCKED_CONF_NAME
    device.details = {
        "path": "/org/bluez/hci0/dev_AA_BB_CC_DD_EE_FF",
        "address_type": 2 if address_type == "random" else 1,
        "props": {"Adapter": "/org/bluez/hci0", "AddressType": address_type},
    }
    return device


@pytest.mark.parametrize(
    ("address_type", "random"), [("random", True), ("public", False)]
)
def test_random_address_of_a_bluez_device(address_type: str, random: bool) -> None:
    """BlueZ details are a dict; the address type is in its props."""
    assert _has_random_address(_bluez_device(address_type)) is random


def test_device_without_address_type_has_a_fixed_address() -> None:
    device = MagicMock()
    device.details = {"source": "esphome-proxy"}

    assert _has_random_address(device) is False


@patch("custom_components.blanco_unit_ha.config_flow.validate_pin")
@patch("custom_components.blanco_unit_ha.client.establish_connection")
@patch(
    "custom_components.blanco_unit_ha.config_flow.bluetooth.async_ble_device_from_address"
)
async def test_user_flow_stores_a_random_address_unit_by_device_id(
    mock_device_from_address: AsyncMock,
    mock_establish_connection: AsyncMock,
    mock_validate_pin: AsyncMock,
    hass: HomeAssistant,
    mock_bleak_client,
) -> None:
    mock_device_from_address.return_value = _bluez_device("random")
    mock_establish_connection.return_value = mock_bleak_client
    mock_validate_pin.return_value = PinValidationResult(True, MOCKED_CONF_DEV_ID, 2)

    flow_result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    with patch("custom_components.blanco_unit_ha.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(
            flow_result["flow_id"], MOCKED_CONFIG
        )
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == MOCKED_CONF_DEV_ID
    assert result["data"][CONF_MAC] == RANDOM_MAC_PLACEHOLDER


@patch("custom_components.blanco_unit_ha.config_flow.validate_pin")
@patch("custom_components.blanco_unit_ha.client.establish_connection")
@patch(
    "custom_components.blanco_unit_ha.config_flow.bluetooth.async_ble_device_from_address"
)
async def test_reauth_keeps_the_address_of_an_entry_set_up_by_it(
    mock_device_from_address: AsyncMock,
    mock_establish_connection: AsyncMock,
    mock_validate_pin: AsyncMock,
    hass: HomeAssistant,
    mock_bleak_client,
) -> None:
    """Up to v3.1 BlueZ units were never detected as random: keep such entries."""
    mock_device_from_address.return_value = _bluez_device("random")
    mock_establish_connection.return_value = mock_bleak_client
    mock_validate_pin.return_value = PinValidationResult(True, MOCKED_CONF_DEV_ID, 2)
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=MOCKED_CONF_MAC,
        data={**MOCKED_CONFIG, CONF_DEV_ID: MOCKED_CONF_DEV_ID},
    )
    entry.add_to_hass(hass)

    flow_result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_REAUTH, "entry_id": entry.entry_id}
    )
    with patch("custom_components.blanco_unit_ha.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(
            flow_result["flow_id"], {**MOCKED_CONFIG, CONF_PIN: "54321"}
        )
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.unique_id == MOCKED_CONF_MAC
    assert entry.data[CONF_MAC] == MOCKED_CONF_MAC


def _random_mac_entry(hass: HomeAssistant) -> MockConfigEntry:
    """Add an entry of a unit that is found by its device ID, not by address."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=MOCKED_CONF_NAME,
        unique_id=MOCKED_CONF_DEV_ID,
        data={
            **MOCKED_CONFIG,
            CONF_MAC: RANDOM_MAC_PLACEHOLDER,
            CONF_DEV_ID: MOCKED_CONF_DEV_ID,
        },
    )
    entry.add_to_hass(hass)
    return entry


def _scanner_with_one_unit() -> MagicMock:
    """Return a scanner that sees one device advertising the unit's service."""
    device = MagicMock()
    device.address = "5A:11:22:33:44:55"
    device.name = "Blanco"
    advertisement = MagicMock(service_uuids=[SERVICE_UUID], rssi=-50)
    scanner = MagicMock()
    scanner.discovered_devices_and_advertisement_data = {
        device.address: (device, advertisement)
    }
    return scanner


RANDOM_MAC_INPUT = {**MOCKED_CONFIG, CONF_MAC: RANDOM_MAC_PLACEHOLDER}


@pytest.mark.parametrize("source", [SOURCE_REAUTH, SOURCE_RECONFIGURE])
async def test_random_mac_entry_is_found_by_scanning(
    hass: HomeAssistant, mock_bleak_client, source: str
) -> None:
    """Reauth and reconfigure find a random MAC unit the way its setup does."""
    entry = _random_mac_entry(hass)

    flow_result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": source, "entry_id": entry.entry_id}
    )
    assert flow_result["type"] is FlowResultType.FORM

    with (
        patch(
            "custom_components.blanco_unit_ha.bluetooth.async_get_scanner",
            return_value=_scanner_with_one_unit(),
        ),
        patch(
            "custom_components.blanco_unit_ha.client.establish_connection",
            return_value=mock_bleak_client,
        ),
        patch(
            "custom_components.blanco_unit_ha.validate_pin",
            return_value=PinValidationResult(True, MOCKED_CONF_DEV_ID, 2),
        ) as mock_validate_pin,
        patch(
            "custom_components.blanco_unit_ha.config_flow.bluetooth.async_ble_device_from_address"
        ) as mock_device_from_address,
        patch("custom_components.blanco_unit_ha.async_setup_entry", return_value=True),
    ):
        configure_result = await hass.config_entries.flow.async_configure(
            flow_result["flow_id"],
            {**RANDOM_MAC_INPUT, CONF_PIN: "54321"},
        )
        await hass.async_block_till_done()

    assert configure_result["type"] is FlowResultType.ABORT
    assert configure_result["reason"] == f"{source}_successful"
    # the placeholder is no address to look up
    mock_device_from_address.assert_not_called()
    assert mock_validate_pin.await_args.args[1] == "54321"
    assert entry.unique_id == MOCKED_CONF_DEV_ID
    assert entry.data[CONF_MAC] == RANDOM_MAC_PLACEHOLDER
    assert entry.data[CONF_DEV_ID] == MOCKED_CONF_DEV_ID
    assert entry.data[CONF_PIN] == "54321"


@pytest.mark.parametrize(
    ("scan", "expected"),
    [
        ((None, False), "error_device_not_found"),
        ((None, True), "error_invalid_authentication"),
    ],
)
async def test_random_mac_reauth_reports_why_the_unit_was_not_found(
    hass: HomeAssistant, scan: tuple, expected: str
) -> None:
    """The setup exceptions of the scan do not leak into the flow."""
    from custom_components.blanco_unit_ha import UnitScanResult

    entry = _random_mac_entry(hass)
    flow_result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_REAUTH, "entry_id": entry.entry_id}
    )

    with patch(
        "custom_components.blanco_unit_ha.config_flow.async_scan_for_unit",
        return_value=UnitScanResult(*scan),
    ):
        configure_result = await hass.config_entries.flow.async_configure(
            flow_result["flow_id"], RANDOM_MAC_INPUT
        )

    assert configure_result["type"] is FlowResultType.FORM
    assert configure_result["step_id"] == "reauth_confirm"
    assert configure_result["errors"] == {CONF_ERROR: expected}
    assert entry.data[CONF_PIN] == MOCKED_CONF_PIN


# -------------------------------
# Reconfigure Flow Tests
# -------------------------------


@patch("custom_components.blanco_unit_ha.config_flow.validate_pin")
@patch("custom_components.blanco_unit_ha.client.establish_connection")
@patch(
    "custom_components.blanco_unit_ha.config_flow.bluetooth.async_ble_device_from_address"
)
async def test_reconfigure_flow_success(
    mock_device_from_address: AsyncMock,
    mock_establish_connection: AsyncMock,
    mock_validate_pin: AsyncMock,
    hass: HomeAssistant,
    mock_bluetooth_device,
    mock_bleak_client,
) -> None:
    """Test successful reconfigure flow."""
    mock_device_from_address.return_value = mock_bluetooth_device
    mock_establish_connection.return_value = mock_bleak_client
    mock_validate_pin.return_value = PinValidationResult(True, MOCKED_CONF_DEV_ID, 2)

    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=MOCKED_CONF_MAC,
        data=MOCKED_CONFIG,
    )
    entry.add_to_hass(hass)

    flow_result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id},
    )

    assert flow_result["type"] is FlowResultType.FORM

    configure_result = await hass.config_entries.flow.async_configure(
        flow_result["flow_id"],
        {**MOCKED_CONFIG, CONF_NAME: "New Name"},
    )

    assert configure_result["type"] is FlowResultType.ABORT
    assert configure_result["reason"] == "reconfigure_successful"


# -------------------------------
# Validation Tests
# -------------------------------


@patch("custom_components.blanco_unit_ha.config_flow.validate_pin")
@patch("custom_components.blanco_unit_ha.client.establish_connection")
@patch(
    "custom_components.blanco_unit_ha.config_flow.bluetooth.async_ble_device_from_address"
)
async def test_validate_input_success(
    mock_device_from_address: AsyncMock,
    mock_establish_connection: AsyncMock,
    mock_validate_pin: AsyncMock,
    hass: HomeAssistant,
    mock_bluetooth_device,
    mock_bleak_client,
) -> None:
    """Test successful input validation."""
    from custom_components.blanco_unit_ha.config_flow import BlancoUnitConfigFlow

    mock_device_from_address.return_value = mock_bluetooth_device
    mock_establish_connection.return_value = mock_bleak_client
    mock_validate_pin.return_value = PinValidationResult(True, "test_device_id", 2)

    flow = BlancoUnitConfigFlow()
    flow.hass = hass

    result = await flow.validate_input(MOCKED_CONFIG)

    assert not result.errors
    assert result.description_placeholders is None
    mock_establish_connection.assert_awaited_once_with(
        client_class=mock_establish_connection.await_args.kwargs["client_class"],
        device=mock_bluetooth_device,
        name=mock_bluetooth_device.name,
        pair=True,
        timeout=120,
    )


async def test_validate_input_value_error(hass: HomeAssistant) -> None:
    """Test input validation with value error."""
    from custom_components.blanco_unit_ha.config_flow import BlancoUnitConfigFlow

    flow = BlancoUnitConfigFlow()
    flow.hass = hass

    result = await flow.validate_input({**MOCKED_CONFIG, CONF_PIN: "abc"})

    assert result.errors[CONF_ERROR] == "invalid_pin_format"


@patch("custom_components.blanco_unit_ha.config_flow.validate_pin")
@patch("custom_components.blanco_unit_ha.client.establish_connection")
@patch(
    "custom_components.blanco_unit_ha.config_flow.bluetooth.async_ble_device_from_address"
)
async def test_validate_input_disconnects_on_success(
    mock_device_from_address: AsyncMock,
    mock_establish_connection: AsyncMock,
    mock_validate_pin: AsyncMock,
    hass: HomeAssistant,
    mock_bluetooth_device,
    mock_bleak_client,
) -> None:
    """Test that validate_input disconnects client after success."""
    from custom_components.blanco_unit_ha.config_flow import BlancoUnitConfigFlow

    mock_device_from_address.return_value = mock_bluetooth_device
    mock_establish_connection.return_value = mock_bleak_client
    mock_validate_pin.return_value = (True, None)

    flow = BlancoUnitConfigFlow()
    flow.hass = hass

    await flow.validate_input(MOCKED_CONFIG)

    mock_bleak_client.disconnect.assert_awaited_once()


@patch("custom_components.blanco_unit_ha.config_flow.validate_pin")
@patch("custom_components.blanco_unit_ha.client.establish_connection")
@patch(
    "custom_components.blanco_unit_ha.config_flow.bluetooth.async_ble_device_from_address"
)
async def test_validate_input_disconnects_on_error(
    mock_device_from_address: AsyncMock,
    mock_establish_connection: AsyncMock,
    mock_validate_pin: AsyncMock,
    hass: HomeAssistant,
    mock_bluetooth_device,
    mock_bleak_client,
) -> None:
    """Test that validate_input disconnects client after error."""
    from custom_components.blanco_unit_ha.config_flow import BlancoUnitConfigFlow

    mock_device_from_address.return_value = mock_bluetooth_device
    mock_establish_connection.return_value = mock_bleak_client
    mock_validate_pin.side_effect = Exception("Test error")

    flow = BlancoUnitConfigFlow()
    flow.hass = hass

    await flow.validate_input(MOCKED_CONFIG)

    mock_bleak_client.disconnect.assert_awaited_once()


# -------------------------------
# Prefilled Form Tests
# -------------------------------


async def test_prefilled_form_with_data(hass: HomeAssistant) -> None:
    """Test prefilled form with existing data."""
    from custom_components.blanco_unit_ha.config_flow import BlancoUnitConfigFlow

    flow = BlancoUnitConfigFlow()
    flow.hass = hass

    schema = flow._prefilled_form(data=MOCKED_CONFIG)

    # Validate schema creates proper defaults
    validated = schema({CONF_PIN: MOCKED_CONF_PIN})
    assert validated[CONF_MAC] == MOCKED_CONF_MAC
    assert validated[CONF_NAME] == MOCKED_CONF_NAME
    assert validated[CONF_PIN] == MOCKED_CONF_PIN


async def test_prefilled_form_with_discovery_info(
    hass: HomeAssistant,
    mock_discovery,
) -> None:
    """Test prefilled form with discovery info."""
    from custom_components.blanco_unit_ha.config_flow import BlancoUnitConfigFlow

    flow = BlancoUnitConfigFlow()
    flow.hass = hass
    flow._discovery_info = mock_discovery

    schema = flow._prefilled_form()

    # Validate schema uses discovery info
    validated = schema({CONF_PIN: MOCKED_CONF_PIN})
    assert validated[CONF_MAC] == MOCKED_CONF_MAC
    assert validated[CONF_NAME] == MOCKED_CONF_NAME


async def test_prefilled_form_without_data(hass: HomeAssistant) -> None:
    """Test prefilled form without data."""
    from custom_components.blanco_unit_ha.config_flow import BlancoUnitConfigFlow

    flow = BlancoUnitConfigFlow()
    flow.hass = hass

    schema = flow._prefilled_form()

    # Schema should accept full input
    validated = schema(MOCKED_CONFIG)
    assert validated[CONF_MAC] == MOCKED_CONF_MAC
    assert validated[CONF_NAME] == MOCKED_CONF_NAME
    assert validated[CONF_PIN] == MOCKED_CONF_PIN


async def test_prefilled_form_mac_not_editable(
    hass: HomeAssistant,
    mock_discovery,
) -> None:
    """Test prefilled form with MAC not editable when discovery info present."""
    from custom_components.blanco_unit_ha.config_flow import BlancoUnitConfigFlow

    flow = BlancoUnitConfigFlow()
    flow.hass = hass
    flow._discovery_info = mock_discovery

    schema = flow._prefilled_form()

    # Check that MAC field is read-only
    mac_field = schema.schema[CONF_MAC]
    assert hasattr(mac_field, "config")
    assert mac_field.config["read_only"] is True


async def test_prefilled_form_name_not_editable(hass: HomeAssistant) -> None:
    """Test prefilled form with name not editable."""
    from custom_components.blanco_unit_ha.config_flow import BlancoUnitConfigFlow

    flow = BlancoUnitConfigFlow()
    flow.hass = hass

    schema = flow._prefilled_form(data=MOCKED_CONFIG, name_editable=False)

    # Check that name field is read-only
    name_field = schema.schema[CONF_NAME]
    assert hasattr(name_field, "config")
    assert name_field.config["read_only"] is True


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        ("gatt_timeout", "error_device_not_responding"),
        ("no_slot", "error_no_connection_slot"),
    ],
)
@patch(
    "custom_components.blanco_unit_ha.config_flow.bluetooth.async_ble_device_from_address"
)
async def test_validate_input_names_the_connection_problem(
    mock_device_from_address: AsyncMock,
    hass: HomeAssistant,
    mock_bluetooth_device,
    error: str,
    expected: str,
) -> None:
    """Connection problems get their own message in the config flow."""
    from bleak_retry_connector import BleakOutOfConnectionSlotsError

    from custom_components.blanco_unit_ha.client import BlancoUnitGattTimeoutError
    from custom_components.blanco_unit_ha.config_flow import BlancoUnitConfigFlow

    mock_device_from_address.return_value = mock_bluetooth_device
    side_effect = (
        BlancoUnitGattTimeoutError()
        if error == "gatt_timeout"
        else BleakOutOfConnectionSlotsError("no slot")
    )
    flow = BlancoUnitConfigFlow()
    flow.hass = hass

    with patch(
        "custom_components.blanco_unit_ha.config_flow.establish_validated_connection",
        side_effect=side_effect,
    ):
        result = await flow.validate_input(MOCKED_CONFIG)

    assert result.errors == {CONF_ERROR: expected}


@patch(
    "custom_components.blanco_unit_ha.config_flow.bluetooth.async_ble_device_from_address"
)
async def test_validate_input_unreadable_response_is_a_connection_error(
    mock_device_from_address: AsyncMock,
    hass: HomeAssistant,
    mock_bluetooth_device,
) -> None:
    """A response that cannot be parsed is no problem of the PIN format."""
    from custom_components.blanco_unit_ha.config_flow import BlancoUnitConfigFlow

    mock_device_from_address.return_value = mock_bluetooth_device
    flow = BlancoUnitConfigFlow()
    flow.hass = hass

    with patch(
        "custom_components.blanco_unit_ha.config_flow.establish_validated_connection",
        side_effect=ValueError("Invalid chunk stream"),
    ):
        result = await flow.validate_input(MOCKED_CONFIG)

    assert result.errors == {CONF_ERROR: "error_connection"}
    assert result.description_placeholders == {
        "error": "ValueError: Invalid chunk stream"
    }


async def test_prefilled_form_masks_the_pin(hass: HomeAssistant) -> None:
    """The PIN is entered in a password field."""
    from custom_components.blanco_unit_ha.config_flow import BlancoUnitConfigFlow

    flow = BlancoUnitConfigFlow()
    flow.hass = hass

    schema = flow._prefilled_form(data=MOCKED_CONFIG)

    assert schema.schema[CONF_PIN].config["type"] == "password"
