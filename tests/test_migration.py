"""Taking over entries of the pre-v3 domain blanco_unit, and later migrations."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.config_entries import SOURCE_BLUETOOTH, SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers import label_registry as lr
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry

from custom_components.blanco_unit_ha import (
    _async_adopt_legacy_entry,
    _async_migrate_device_identifier,
    _async_migrate_unique_ids,
    _async_replace_temperature_selects,
)
from custom_components.blanco_unit_ha.const import (
    CONF_DEV_ID,
    CONF_LEGACY_ENTRY_ID,
    CONF_MAC,
    CONF_NAME,
    CONF_PIN,
    DOMAIN,
    LEGACY_DOMAIN,
    RANDOM_MAC_PLACEHOLDER,
)

MAC = "AA:BB:CC:DD:EE:FF"
DATA = {CONF_MAC: MAC, CONF_NAME: "Kitchen", CONF_PIN: "01234", CONF_DEV_ID: "dev"}
ENTITY_ID = "sensor.kitchen_filter_capacity_remaining"
SETUP_ENTRY = "custom_components.blanco_unit_ha.async_setup_entry"


def _legacy_install(
    hass: HomeAssistant, unique_id: str | None = MAC
) -> MockConfigEntry:
    """Register an entry, device and entity the way v2 left them behind."""
    legacy = MockConfigEntry(
        domain=LEGACY_DOMAIN, title="Kitchen", unique_id=unique_id, data=DATA
    )
    legacy.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=legacy.entry_id,
        identifiers={(LEGACY_DOMAIN, MAC)},
        name="Kitchen",
    )
    er.async_get(hass).async_get_or_create(
        "sensor",
        LEGACY_DOMAIN,
        "filter_remaining",
        config_entry=legacy,
        device_id=device.id,
        suggested_object_id="kitchen_filter_capacity_remaining",
    )
    return legacy


def _discovery(address: str = MAC) -> AsyncMock:
    discovery = AsyncMock()
    discovery.address = address
    discovery.name = "Kitchen"
    return discovery


# -------------------------------
# Setup of an entry created from an old one
# -------------------------------


async def test_device_and_entity_move_and_keep_their_entity_id(
    hass: HomeAssistant,
) -> None:
    legacy = _legacy_install(hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Kitchen",
        unique_id=MAC,
        data={**DATA, CONF_LEGACY_ENTRY_ID: legacy.entry_id},
    )
    entry.add_to_hass(hass)

    await _async_adopt_legacy_entry(hass, entry)

    assert hass.config_entries.async_get_entry(legacy.entry_id) is None
    assert entry.data == DATA
    device = dr.async_get(hass).async_get_device_by_identifier(
        (DOMAIN, MAC), entry.entry_id
    )
    assert device is not None
    assert device.identifiers == {(DOMAIN, MAC)}
    entity = er.async_get(hass).async_get(ENTITY_ID)
    assert entity is not None
    assert entity.platform == DOMAIN
    assert entity.config_entry_id == entry.entry_id
    assert entity.device_id == device.id


async def test_an_entry_set_up_from_scratch_takes_nothing_over(
    hass: HomeAssistant,
) -> None:
    """Only an entry the user created from the old one moves it, not a match."""
    legacy = _legacy_install(hass)
    entry = MockConfigEntry(domain=DOMAIN, unique_id=MAC, data=DATA)
    entry.add_to_hass(hass)

    await _async_adopt_legacy_entry(hass, entry)

    assert hass.config_entries.async_get_entry(legacy.entry_id) is not None
    assert er.async_get(hass).async_get(ENTITY_ID).platform == LEGACY_DOMAIN


async def test_a_vanished_old_entry_only_drops_the_reference(
    hass: HomeAssistant,
) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=MAC, data={**DATA, CONF_LEGACY_ENTRY_ID: "gone"}
    )
    entry.add_to_hass(hass)

    await _async_adopt_legacy_entry(hass, entry)

    assert entry.data == DATA


async def test_startup_asks_to_remove_the_old_folder(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """Both installed would drive the same unit; entities of a loaded one cannot move."""
    _legacy_install(hass)

    with patch(
        "custom_components.blanco_unit_ha.async_get_integration",
        return_value=MagicMock(),
    ):
        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done()

    assert hass.config_entries.async_entries(DOMAIN) == []
    assert "Remove the old custom_components/blanco_unit folder" in caplog.text


async def test_startup_takes_nothing_over_on_its_own(hass: HomeAssistant) -> None:
    legacy = _legacy_install(hass)

    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()

    assert hass.config_entries.async_entries(DOMAIN) == []
    assert hass.config_entries.async_get_entry(legacy.entry_id) is not None


# -------------------------------
# Unique IDs from before v3.1
# -------------------------------


async def test_unique_ids_get_the_unit_prefix_and_keep_their_entity_id(
    hass: HomeAssistant,
) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=MAC, data=DATA)
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    registry.async_get_or_create(
        "sensor",
        DOMAIN,
        "filter_remaining",
        config_entry=entry,
        suggested_object_id="kitchen_filter_capacity_remaining",
    )

    await _async_migrate_unique_ids(hass, entry)
    await _async_migrate_unique_ids(hass, entry)

    entity = registry.async_get(ENTITY_ID)
    assert entity is not None
    assert entity.unique_id == f"{MAC}_filter_remaining"


# -------------------------------
# Device identifier from before v3.2
# -------------------------------

DEV_ID = "52a62a5263f77bd4"
OLD_ADDRESS = "5A:11:22:33:44:55"
NEWER_ADDRESS = "6B:11:22:33:44:55"


def _random_mac_entry(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Kitchen",
        unique_id=DEV_ID,
        data={**DATA, CONF_MAC: RANDOM_MAC_PLACEHOLDER, CONF_DEV_ID: DEV_ID},
    )
    entry.add_to_hass(hass)
    return entry


def _device_with_entity(
    hass: HomeAssistant, entry: MockConfigEntry, address: str, key: str
) -> dr.DeviceEntry:
    """Register a device under the address the unit had and one entity on it."""
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, address)},
        name="Kitchen",
    )
    er.async_get(hass).async_get_or_create(
        "sensor",
        DOMAIN,
        f"{entry.unique_id}_{key}",
        config_entry=entry,
        device_id=device.id,
    )
    return device


async def test_device_of_a_random_mac_unit_gets_its_device_id(
    hass: HomeAssistant,
) -> None:
    """Device ID, area, user's name and entities stay with the device."""
    entry = _random_mac_entry(hass)
    device = _device_with_entity(hass, entry, OLD_ADDRESS, "filter_remaining")
    area = ar.async_get(hass).async_create("Kitchen")
    device_registry = dr.async_get(hass)
    device_registry.async_update_device(
        device.id, area_id=area.id, name_by_user="Water tap"
    )

    _async_migrate_device_identifier(hass, entry)

    migrated = device_registry.async_get(device.id)
    assert migrated is not None
    assert migrated.identifiers == {(DOMAIN, DEV_ID)}
    assert migrated.area_id == area.id
    assert migrated.name_by_user == "Water tap"
    assert [
        entity.device_id
        for entity in er.async_entries_for_config_entry(
            er.async_get(hass), entry.entry_id
        )
    ] == [device.id]


async def test_device_identifier_migration_runs_once(hass: HomeAssistant) -> None:
    entry = _random_mac_entry(hass)
    device = _device_with_entity(hass, entry, OLD_ADDRESS, "filter_remaining")
    device_registry = dr.async_get(hass)

    _async_migrate_device_identifier(hass, entry)
    modified_at = device_registry.async_get(device.id).modified_at
    _async_migrate_device_identifier(hass, entry)

    migrated = device_registry.async_get(device.id)
    assert migrated.identifiers == {(DOMAIN, DEV_ID)}
    assert migrated.modified_at == modified_at


async def test_device_identifier_of_a_fixed_mac_unit_stays(
    hass: HomeAssistant,
) -> None:
    """Its unique ID is the address the device was already identified by."""
    entry = MockConfigEntry(domain=DOMAIN, unique_id=MAC, data=DATA)
    entry.add_to_hass(hass)
    device = _device_with_entity(hass, entry, MAC, "filter_remaining")
    modified_at = device.modified_at

    _async_migrate_device_identifier(hass, entry)

    unchanged = dr.async_get(hass).async_get(device.id)
    assert unchanged.identifiers == {(DOMAIN, MAC)}
    assert unchanged.modified_at == modified_at


async def test_the_device_with_the_entities_gets_the_device_id(
    hass: HomeAssistant,
) -> None:
    """Every new address left a device behind; the entities are on the newest."""
    entry = _random_mac_entry(hass)
    device_registry = dr.async_get(hass)
    stale = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, OLD_ADDRESS)},
        name="Kitchen",
    )
    current = _device_with_entity(hass, entry, NEWER_ADDRESS, "filter_remaining")

    _async_migrate_device_identifier(hass, entry)

    assert device_registry.async_get(current.id).identifiers == {(DOMAIN, DEV_ID)}
    assert device_registry.async_get(stale.id).identifiers == {(DOMAIN, OLD_ADDRESS)}


async def test_device_identifier_migration_without_a_device(
    hass: HomeAssistant,
) -> None:
    entry = _random_mac_entry(hass)

    _async_migrate_device_identifier(hass, entry)

    assert dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id) == []


async def test_device_identifier_migration_without_unique_id(
    hass: HomeAssistant,
) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=None, data=DATA)
    entry.add_to_hass(hass)
    device = _device_with_entity(hass, entry, OLD_ADDRESS, "filter_remaining")

    _async_migrate_device_identifier(hass, entry)

    assert dr.async_get(hass).async_get(device.id).identifiers == {
        (DOMAIN, OLD_ADDRESS)
    }


async def test_device_identifier_collision_keeps_the_address(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    entry = _random_mac_entry(hass)
    device = _device_with_entity(hass, entry, OLD_ADDRESS, "filter_remaining")
    device_registry = dr.async_get(hass)
    other = device_registry.async_get(device.id)

    with patch.object(
        device_registry,
        "async_update_device",
        side_effect=dr.DeviceIdentifierCollisionError({(DOMAIN, DEV_ID)}, other),
    ):
        _async_migrate_device_identifier(hass, entry)

    assert device_registry.async_get(device.id).identifiers == {(DOMAIN, OLD_ADDRESS)}
    assert "keeps its address as identifier" in caplog.text


async def test_device_of_an_old_entry_gets_the_device_id_after_taking_it_over(
    hass: HomeAssistant,
) -> None:
    """A random MAC unit's v2 device arrives under its address; setup fixes it."""
    legacy = MockConfigEntry(
        domain=LEGACY_DOMAIN,
        title="Kitchen",
        unique_id=DEV_ID,
        data={**DATA, CONF_MAC: RANDOM_MAC_PLACEHOLDER, CONF_DEV_ID: DEV_ID},
    )
    legacy.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=legacy.entry_id,
        identifiers={(LEGACY_DOMAIN, OLD_ADDRESS)},
        name="Kitchen",
    )
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Kitchen",
        unique_id=DEV_ID,
        data={
            **DATA,
            CONF_MAC: RANDOM_MAC_PLACEHOLDER,
            CONF_DEV_ID: DEV_ID,
            CONF_LEGACY_ENTRY_ID: legacy.entry_id,
        },
    )
    entry.add_to_hass(hass)

    await _async_adopt_legacy_entry(hass, entry)
    _async_migrate_device_identifier(hass, entry)

    migrated = dr.async_get(hass).async_get(device.id)
    assert migrated.config_entry_id == entry.entry_id
    assert migrated.identifiers == {(DOMAIN, DEV_ID)}


# -------------------------------
# Temperature selects from before v3.2
# -------------------------------

ISSUE_ID = "temperature_selects_replaced"


def _temperature_select(
    hass: HomeAssistant, entry: MockConfigEntry, key: str, object_id: str, **kwargs
) -> er.RegistryEntry:
    """Register a temperature select the way v3.1 left it behind."""
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={(DOMAIN, MAC)}, name="Kitchen"
    )
    registry = er.async_get(hass)
    select = registry.async_get_or_create(
        "select",
        DOMAIN,
        f"{MAC}_{key}",
        config_entry=entry,
        device_id=device.id,
        suggested_object_id=object_id,
        **kwargs,
    )
    return select


def _unit_entry(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, title="Kitchen", unique_id=MAC, data=DATA)
    entry.add_to_hass(hass)
    return entry


async def test_temperature_selects_become_numbers_with_the_same_object_id(
    hass: HomeAssistant,
) -> None:
    entry = _unit_entry(hass)
    cooling = _temperature_select(
        hass, entry, "temperature", "kitchen_cooling_temperature"
    )
    _temperature_select(hass, entry, "heating_temperature", "my_boiler")
    registry = er.async_get(hass)

    _async_replace_temperature_selects(hass, entry)

    assert registry.async_get("select.kitchen_cooling_temperature") is None
    assert registry.async_get("select.my_boiler") is None
    number = registry.async_get("number.kitchen_cooling_temperature")
    assert number is not None
    assert number.unique_id == f"{MAC}_temperature"
    assert number.platform == DOMAIN
    assert number.config_entry_id == entry.entry_id
    assert number.device_id == cooling.device_id
    heating = registry.async_get("number.my_boiler")
    assert heating is not None
    assert heating.unique_id == f"{MAC}_heating_temperature"

    issue = ir.async_get(hass).async_get_issue(DOMAIN, f"{ISSUE_ID}_{entry.entry_id}")
    assert issue is not None
    assert issue.is_fixable is True
    assert issue.is_persistent is True
    assert issue.severity is ir.IssueSeverity.WARNING
    assert issue.config_entry_id == entry.entry_id
    assert issue.translation_key == ISSUE_ID
    assert issue.translation_placeholders == {
        "name": "Kitchen",
        "entities": (
            "- `select.kitchen_cooling_temperature` → "
            "`number.kitchen_cooling_temperature`\n"
            "- `select.my_boiler` → `number.my_boiler`"
        ),
    }


async def test_temperature_number_keeps_what_the_user_set_on_the_select(
    hass: HomeAssistant,
) -> None:
    entry = _unit_entry(hass)
    _temperature_select(
        hass,
        entry,
        "temperature",
        "kitchen_cooling_temperature",
        disabled_by=er.RegistryEntryDisabler.USER,
        hidden_by=er.RegistryEntryHider.USER,
    )
    area = ar.async_get(hass).async_create("Kitchen")
    label = lr.async_get(hass).async_create("Water")
    registry = er.async_get(hass)
    registry.async_update_entity(
        "select.kitchen_cooling_temperature",
        area_id=area.id,
        icon="mdi:snowflake",
        labels={label.label_id},
        name="Fridge water",
    )

    _async_replace_temperature_selects(hass, entry)

    number = registry.async_get("number.kitchen_cooling_temperature")
    assert number.area_id == area.id
    assert number.icon == "mdi:snowflake"
    assert number.labels == {label.label_id}
    assert number.name == "Fridge water"
    assert number.disabled_by is er.RegistryEntryDisabler.USER
    assert number.hidden_by is er.RegistryEntryHider.USER


async def test_temperature_select_replacement_runs_once(hass: HomeAssistant) -> None:
    entry = _unit_entry(hass)
    _temperature_select(hass, entry, "temperature", "kitchen_cooling_temperature")
    issues = ir.async_get(hass)

    _async_replace_temperature_selects(hass, entry)
    issues.async_delete(DOMAIN, f"{ISSUE_ID}_{entry.entry_id}")
    _async_replace_temperature_selects(hass, entry)

    assert issues.async_get_issue(DOMAIN, f"{ISSUE_ID}_{entry.entry_id}") is None
    assert [
        entity.entity_id
        for entity in er.async_entries_for_config_entry(
            er.async_get(hass), entry.entry_id
        )
    ] == ["number.kitchen_cooling_temperature"]


async def test_nothing_to_replace_raises_no_issue(hass: HomeAssistant) -> None:
    """A unit set up with v3.2 never had temperature selects."""
    entry = _unit_entry(hass)
    er.async_get(hass).async_get_or_create(
        "select", DOMAIN, f"{MAC}_water_hardness", config_entry=entry
    )

    _async_replace_temperature_selects(hass, entry)

    assert (
        ir.async_get(hass).async_get_issue(DOMAIN, f"{ISSUE_ID}_{entry.entry_id}")
        is None
    )
    assert er.async_get(hass).async_get_entity_id(
        "select", DOMAIN, f"{MAC}_water_hardness"
    )


async def test_temperature_select_of_another_unit_stays(hass: HomeAssistant) -> None:
    entry = _unit_entry(hass)
    other = MockConfigEntry(domain=DOMAIN, unique_id="11:22:33:44:55:66", data=DATA)
    other.add_to_hass(hass)
    er.async_get(hass).async_get_or_create(
        "select", DOMAIN, "11:22:33:44:55:66_temperature", config_entry=other
    )

    _async_replace_temperature_selects(hass, entry)

    assert er.async_get(hass).async_get_entity_id(
        "select", DOMAIN, "11:22:33:44:55:66_temperature"
    )


async def test_number_left_by_an_earlier_test_install_is_reused(
    hass: HomeAssistant,
) -> None:
    """After going back to v3.1 the select returns; the number entry was kept."""
    entry = _unit_entry(hass)
    registry = er.async_get(hass)
    kept = registry.async_get_or_create(
        "number",
        DOMAIN,
        f"{MAC}_temperature",
        config_entry=entry,
        suggested_object_id="kitchen_cooling_temperature",
    )
    _temperature_select(hass, entry, "temperature", "kitchen_cooling_temperature")

    _async_replace_temperature_selects(hass, entry)

    number = registry.async_get("number.kitchen_cooling_temperature")
    assert number.id == kept.id
    assert registry.async_get("select.kitchen_cooling_temperature") is None


async def test_temperature_selects_of_an_old_entry_are_replaced_too(
    hass: HomeAssistant,
) -> None:
    """v2 had the selects with unique IDs without the unit's prefix."""
    legacy = _legacy_install(hass)
    er.async_get(hass).async_get_or_create(
        "select",
        LEGACY_DOMAIN,
        "temperature",
        config_entry=legacy,
        suggested_object_id="kitchen_cooling_temperature",
    )
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Kitchen",
        unique_id=MAC,
        data={**DATA, CONF_LEGACY_ENTRY_ID: legacy.entry_id},
    )
    entry.add_to_hass(hass)

    await _async_adopt_legacy_entry(hass, entry)
    await _async_migrate_unique_ids(hass, entry)
    _async_replace_temperature_selects(hass, entry)

    number = er.async_get(hass).async_get("number.kitchen_cooling_temperature")
    assert number is not None
    assert number.unique_id == f"{MAC}_temperature"


# -------------------------------
# Adding the integration
# -------------------------------


async def test_adding_offers_to_take_over_an_old_entry(hass: HomeAssistant) -> None:
    _legacy_install(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )

    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "choose"
    assert result["menu_options"] == ["migrate", "manual"]


async def test_taking_over_the_chosen_entry(hass: HomeAssistant) -> None:
    legacy = _legacy_install(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "migrate"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "migrate"

    with patch(SETUP_ENTRY, return_value=True):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_LEGACY_ENTRY_ID: legacy.entry_id}
        )
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Kitchen"
    assert result["data"] == {**DATA, CONF_LEGACY_ENTRY_ID: legacy.entry_id}
    assert result["result"].unique_id == MAC


async def test_setting_up_a_new_unit_instead(hass: HomeAssistant) -> None:
    _legacy_install(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "manual"}
    )

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"


async def test_adding_shows_the_form_when_nothing_is_left_to_migrate(
    hass: HomeAssistant,
) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"


async def test_adding_offers_nothing_while_the_old_folder_is_installed(
    hass: HomeAssistant,
) -> None:
    _legacy_install(hass)

    with patch(
        "custom_components.blanco_unit_ha.config_flow.async_get_integration",
        return_value=MagicMock(),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_USER}
        )

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"


# -------------------------------
# Bluetooth discovery
# -------------------------------


async def test_discovery_asks_before_taking_over_that_units_entry(
    hass: HomeAssistant,
) -> None:
    legacy = _legacy_install(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=_discovery()
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "migrate_confirm"
    assert result["description_placeholders"] == {"name": "Kitchen", "mac": MAC}

    with patch(SETUP_ENTRY, return_value=True):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {**DATA, CONF_LEGACY_ENTRY_ID: legacy.entry_id}


async def test_discovery_of_another_unit_leaves_the_old_entry_alone(
    hass: HomeAssistant,
) -> None:
    _legacy_install(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_BLUETOOTH},
        data=_discovery("11:22:33:44:55:66"),
    )

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
