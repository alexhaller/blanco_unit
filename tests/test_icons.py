"""Tests for the entity icons of the Blanco Unit integration."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest
from homeassistant.helpers.entity import Entity

from custom_components.blanco_unit_ha.binary_sensor import (
    BINARY_SENSORS,
    BlancoUnitBinarySensor,
)
from custom_components.blanco_unit_ha.button import DisconnectButton, RefreshDataButton
from custom_components.blanco_unit_ha.number import NUMBERS, BlancoUnitNumber
from custom_components.blanco_unit_ha.select import SELECTS, BlancoUnitSelect
from custom_components.blanco_unit_ha.sensor import SENSORS, BlancoUnitSensor

INTEGRATION = Path(__file__).parents[1] / "custom_components" / "blanco_unit_ha"

# Entities without an entry get the icon of their device class
DEVICE_CLASS_ICONS = {
    "number": {"temperature", "heating_temperature"},
    "sensor": {"wifi_signal"},
}


@pytest.fixture
def entities() -> dict[str, list[Entity]]:
    """Return every entity of the integration by platform."""
    coordinator = MagicMock()
    return {
        "binary_sensor": [
            BlancoUnitBinarySensor(coordinator, d) for d in BINARY_SENSORS
        ],
        "button": [DisconnectButton(coordinator), RefreshDataButton(coordinator)],
        "number": [BlancoUnitNumber(coordinator, d) for d in NUMBERS],
        "select": [BlancoUnitSelect(coordinator, d) for d in SELECTS],
        "sensor": [BlancoUnitSensor(coordinator, d) for d in SENSORS],
    }


@pytest.fixture
def icons() -> dict[str, dict[str, Any]]:
    """Return the entity section of icons.json."""
    return json.loads((INTEGRATION / "icons.json").read_text(encoding="utf-8"))[
        "entity"
    ]


def test_no_entity_sets_its_own_icon(entities) -> None:
    """An icon in the code would make the frontend ignore icons.json."""
    assert [
        entity.translation_key
        for platform_entities in entities.values()
        for entity in platform_entities
        if entity.icon is not None
    ] == []


def test_icons_match_the_entities(entities, icons) -> None:
    """Every entity has an entry in icons.json and every entry an entity."""
    assert {platform: set(entries) for platform, entries in icons.items()} == {
        platform: {entity.translation_key for entity in platform_entities}
        - DEVICE_CLASS_ICONS.get(platform, set())
        for platform, platform_entities in entities.items()
    }


def test_connection_icon_depends_on_the_state(icons) -> None:
    """The connection shows whether Bluetooth is connected."""
    assert icons["binary_sensor"]["connection"] == {
        "default": "mdi:bluetooth-off",
        "state": {"on": "mdi:bluetooth-connect"},
    }
