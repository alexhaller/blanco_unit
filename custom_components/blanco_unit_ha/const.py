"""Constants for the Blanco Unit integration."""

from __future__ import annotations

DOMAIN = "blanco_unit_ha"
# Domain up to v2: it collides with Nailik/blanco_unit, the integration this
# one was forked from. Entries left under it are migrated on startup.
LEGACY_DOMAIN = "blanco_unit"
# Entry data key of an entry created from an old one: the entry_id of the
# old entry, whose device and entities move over on setup
CONF_LEGACY_ENTRY_ID = "legacy_entry_id"

# Config Entry Keys
CONF_MAC = "conf_mac"
CONF_NAME = "conf_name"
CONF_PIN = "conf_pin"
CONF_DEV_ID = "conf_dev_id"
CONF_ERROR = "base"
RANDOM_MAC_PLACEHOLDER = "randomized:mac"
BLE_CALLBACK = "unregister_ble_callback"

# BLE Protocol Constants
# Advertised service, used for discovery (see manifest.json)
SERVICE_UUID = "847bba10-a31f-41bf-a35f-3f73a22bb307"
CHARACTERISTIC_UUID = "3b531d4d-ed58-4677-b2fa-1c72a86082cf"
MTU_SIZE = 200

# Device type of the CHOICE.All (heating, boiler and compressor data)
DEVICE_TYPE_CHOICE_ALL = 2

# Service Names
HA_SERVICE_DISPENSE_WATER = "dispense_water"
HA_SERVICE_CHANGE_PIN = "change_pin"
HA_SERVICE_SCAN_PROTOCOL = "scan_protocol_parameters"
HA_SERVICE_SCAN_WIFI = "scan_wifi_networks"
HA_SERVICE_CONNECT_WIFI = "connect_wifi"
HA_SERVICE_DISCONNECT_WIFI = "disconnect_wifi"
HA_SERVICE_ALLOW_CLOUD = "allow_cloud_services"
HA_SERVICE_FACTORY_RESET = "factory_reset"

# Service Attributes
HA_SERVICE_ATTR_DEVICE_ID = "device_id"
HA_SERVICE_ATTR_AMOUNT_ML = "amount_ml"
HA_SERVICE_ATTR_CO2_INTENSITY = "co2_intensity"
HA_SERVICE_ATTR_NEW_PIN = "new_pin"
HA_SERVICE_ATTR_UPDATE_CONFIG = "update_config"
HA_SERVICE_ATTR_DATA = "data"
HA_SERVICE_ATTR_SSID = "ssid"
HA_SERVICE_ATTR_PASSWORD = "password"
HA_SERVICE_ATTR_RCA_ID = "rca_id"
