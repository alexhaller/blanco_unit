"""Sensor entities to define properties for Blanco Unit BLE entities."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    EntityCategory,
    UnitOfTemperature,
    UnitOfTime,
    UnitOfVolume,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import StateType

from . import BlancoUnitConfigEntry
from .base import BlancoUnitBaseEntity
from .const import DEVICE_TYPE_CHOICE_ALL
from .coordinator import BlancoUnitCoordinator
from .data import BlancoUnitData, required

# Read-only: the coordinator already serializes the BLE traffic
PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class BlancoUnitSensorEntityDescription(SensorEntityDescription):
    """Describes a Blanco Unit sensor."""

    value_fn: Callable[[BlancoUnitData], StateType]
    choice_all_only: bool = False


SENSORS: tuple[BlancoUnitSensorEntityDescription, ...] = (
    # Status sensors
    BlancoUnitSensorEntityDescription(
        key="filter_remaining",
        icon="mdi:history",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda data: required(data.status).filter_rest,
    ),
    BlancoUnitSensorEntityDescription(
        key="co2_remaining",
        icon="mdi:history",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda data: required(data.status).co2_rest,
    ),
    BlancoUnitSensorEntityDescription(
        key="tap_state",
        icon="mdi:water-pump",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: required(data.status).tap_state,
    ),
    BlancoUnitSensorEntityDescription(
        key="clean_mode_state",
        icon="mdi:spray",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: required(data.status).clean_mode_state,
    ),
    BlancoUnitSensorEntityDescription(
        key="error_bits",
        icon="mdi:alert-circle",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: required(data.status).err_bits,
    ),
    # Settings sensors
    BlancoUnitSensorEntityDescription(
        key="filter_lifetime",
        device_class=SensorDeviceClass.DURATION,
        icon="mdi:calendar-clock",
        native_unit_of_measurement=UnitOfTime.DAYS,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: required(data.settings).filter_life_tm,
    ),
    BlancoUnitSensorEntityDescription(
        key="post_flush_quantity",
        device_class=SensorDeviceClass.VOLUME,
        icon="mdi:water",
        native_unit_of_measurement=UnitOfVolume.MILLILITERS,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: required(data.settings).post_flush_quantity,
    ),
    # System info sensors
    BlancoUnitSensorEntityDescription(
        key="firmware_main",
        icon="mdi:chip",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: required(data.system_info).sw_ver_main_con,
    ),
    BlancoUnitSensorEntityDescription(
        key="firmware_comm",
        icon="mdi:chip",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: required(data.system_info).sw_ver_comm_con,
    ),
    BlancoUnitSensorEntityDescription(
        key="firmware_elec",
        icon="mdi:chip",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: required(data.system_info).sw_ver_elec_con,
    ),
    BlancoUnitSensorEntityDescription(
        key="device_name",
        icon="mdi:label",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: required(data.system_info).dev_name,
    ),
    BlancoUnitSensorEntityDescription(
        key="reset_count",
        icon="mdi:counter",
        entity_category=EntityCategory.DIAGNOSTIC,
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda data: required(data.system_info).reset_cnt,
    ),
    BlancoUnitSensorEntityDescription(
        key="device_type",
        icon="mdi:information",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: data.device_type,
    ),
    BlancoUnitSensorEntityDescription(
        key="device_id",
        icon="mdi:information",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: data.device_id,
    ),
    # Identity sensors
    BlancoUnitSensorEntityDescription(
        key="serial_number",
        icon="mdi:barcode",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: required(data.identity).serial_no,
    ),
    BlancoUnitSensorEntityDescription(
        key="service_code",
        icon="mdi:barcode-scan",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: required(data.identity).service_code,
    ),
    # WiFi sensors
    BlancoUnitSensorEntityDescription(
        key="wifi_ssid",
        icon="mdi:wifi",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: required(data.wifi_info).ssid,
    ),
    BlancoUnitSensorEntityDescription(
        key="wifi_signal",
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: required(data.wifi_info).signal,
    ),
    BlancoUnitSensorEntityDescription(
        key="ip_address",
        icon="mdi:ip-network",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: required(data.wifi_info).ip,
    ),
    BlancoUnitSensorEntityDescription(
        key="ble_mac",
        icon="mdi:bluetooth",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: required(data.wifi_info).ble_mac,
    ),
    BlancoUnitSensorEntityDescription(
        key="wifi_mac",
        icon="mdi:network",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: required(data.wifi_info).wifi_mac,
    ),
    BlancoUnitSensorEntityDescription(
        key="gateway",
        icon="mdi:router-network",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: required(data.wifi_info).gateway,
    ),
    BlancoUnitSensorEntityDescription(
        key="gateway_mac",
        icon="mdi:router-network",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: required(data.wifi_info).gateway_mac,
    ),
    BlancoUnitSensorEntityDescription(
        key="subnet",
        icon="mdi:ip-network-outline",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: required(data.wifi_info).subnet,
    ),
    # CHOICE.All status sensors
    BlancoUnitSensorEntityDescription(
        key="boiler_temp_1",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:thermometer-water",
        value_fn=lambda data: required(data.status).temp_boil_1,
        choice_all_only=True,
    ),
    BlancoUnitSensorEntityDescription(
        key="boiler_temp_2",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:thermometer-water",
        value_fn=lambda data: required(data.status).temp_boil_2,
        choice_all_only=True,
    ),
    # Compressor/condenser temperature (hot side of the cooling system):
    # idles at ~32-34°C, spikes to ~52-55°C while the compressor is running
    BlancoUnitSensorEntityDescription(
        key="cooling_temp",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:heat-wave",
        value_fn=lambda data: required(data.status).temp_comp,
        choice_all_only=True,
    ),
    BlancoUnitSensorEntityDescription(
        key="main_controller_status",
        icon="mdi:chip",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: required(data.status).main_controller_status,
        choice_all_only=True,
    ),
    BlancoUnitSensorEntityDescription(
        key="conn_controller_status",
        icon="mdi:chip",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: required(data.status).conn_controller_status,
        choice_all_only=True,
    ),
    # CHOICE.All settings sensors
    BlancoUnitSensorEntityDescription(
        key="medium_carbonation_ratio",
        icon="mdi:gas-cylinder",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: required(data.settings).gbl_medium_wtr_ratio,
        choice_all_only=True,
    ),
    BlancoUnitSensorEntityDescription(
        key="classic_carbonation_ratio",
        icon="mdi:gas-cylinder",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: required(data.settings).gbl_classic_wtr_ratio,
        choice_all_only=True,
    ),
    BlancoUnitSensorEntityDescription(
        key="heating_setpoint",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        icon="mdi:thermometer-high",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: required(data.settings).set_point_heating,
        choice_all_only=True,
    ),
    BlancoUnitSensorEntityDescription(
        key="hot_water_calibration",
        device_class=SensorDeviceClass.VOLUME,
        icon="mdi:water-thermometer",
        native_unit_of_measurement=UnitOfVolume.MILLILITERS,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: required(data.settings).calib_hot_wtr,
        choice_all_only=True,
    ),
)


async def async_setup_entry(
    _: HomeAssistant,
    config_entry: BlancoUnitConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the sensors for Blanco Unit."""
    coordinator: BlancoUnitCoordinator = config_entry.runtime_data
    choice_all = coordinator.data.device_type == DEVICE_TYPE_CHOICE_ALL

    async_add_entities(
        BlancoUnitSensor(coordinator, description)
        for description in SENSORS
        if choice_all or not description.choice_all_only
    )


class BlancoUnitSensor(BlancoUnitBaseEntity, SensorEntity):
    """Sensor for one value of the Blanco Unit."""

    entity_description: BlancoUnitSensorEntityDescription

    def __init__(
        self,
        coordinator: BlancoUnitCoordinator,
        description: BlancoUnitSensorEntityDescription,
    ) -> None:
        """Initialize the sensor from its description."""
        self.entity_description = description
        self._attr_unique_id = description.key
        self._attr_translation_key = description.key
        super().__init__(coordinator)

    @property
    def native_value(self) -> StateType:
        """Return the value of the sensor."""
        return self.entity_description.value_fn(self.coordinator.data)
