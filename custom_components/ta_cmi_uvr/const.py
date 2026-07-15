"""Constants for the TA CMI UVR integration."""

from __future__ import annotations

DOMAIN = "ta_cmi_uvr"

CONF_HOST = "host"
CONF_NODE_ID = "node_id"
CONF_QUERY_PARAMS = "query_params"
CONF_USERNAME = "username"
CONF_PASSWORD = "password"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_OUTPUT_STATES_INTERVAL = "output_states_interval"

CONF_READING_NAMES_INPUTS = "reading_names_inputs"
CONF_READING_NAMES_OUTPUTS = "reading_names_outputs"
CONF_READING_NAMES_DL_BUS = "reading_names_dl_bus"
CONF_READING_NAMES_LOGGING_ANALOG = "reading_names_logging_analog"
CONF_READING_NAMES_LOGGING_DIGITAL = "reading_names_logging_digital"

CONF_INCLUDE_UNIT_SENSORS = "include_unit_sensors"
CONF_INCLUDE_PRETTY_SENSORS = "include_pretty_sensors"
CONF_PRETTY_OUTPUT_STATES = "pretty_output_states"
CONF_SET_COMMANDS = "set_commands"

DEFAULT_SCAN_INTERVAL = 90
DEFAULT_INCLUDE_UNIT_SENSORS = False
DEFAULT_INCLUDE_PRETTY_SENSORS = False
DEFAULT_PRETTY_OUTPUT_STATES = True
DEFAULT_QUERY_PARAMS = "I,O,D"

MIN_SCAN_INTERVAL = 60
MIN_OUTPUT_STATES_INTERVAL = 5

SERVICE_UPDATE = "update"
SERVICE_READ_OUTPUT_STATES = "read_output_states"
SERVICE_FIXWERT_ANALOG = "fixwert_analog"
SERVICE_FIXWERT_DIGITAL = "fixwert_digital"
SERVICE_FIXWERT_IMPULSE = "fixwert_impulse"
SERVICE_EXECUTE_SET_COMMAND = "execute_set_command"

ATTR_ENTRY_ID = "entry_id"
ATTR_INDEX = "index"
ATTR_VALUE = "value"
ATTR_COMMAND = "command"

SET_KIND_ANALOG = "fixwertAnalog"
SET_KIND_DIGITAL = "fixwertDigital"
SET_KIND_IMPULSE = "fixwertImpuls"

FIXWERT_TYPES: dict[str, str] = {
    SET_KIND_ANALOG: "D1",
    SET_KIND_DIGITAL: "11",
    SET_KIND_IMPULSE: "1f",
}

RAST_STATES: dict[int, str] = {
    0: "Time/auto",
    1: "Standard",
    2: "Setback",
    3: "Standby/frost pr.",
}

OUTPUT_STATES: dict[int, str] = {
    0: "n/a",
    1: "Auto-Off",
    3: "Auto-On",
    5: "Manual-Off",
    7: "Manual-On",
}

UNITS: dict[int, str] = {
    0: "",
    1: "°C",
    2: "W/m²",
    3: "l/h",
    4: "Sek",
    5: "Min",
    6: "l/Imp",
    7: "K",
    8: "%",
    10: "kW",
    11: "kWh",
    12: "MWh",
    13: "V",
    14: "mA",
    15: "Std",
    16: "Tage",
    17: "Imp",
    18: "kΩ",
    19: "l",
    20: "km/h",
    21: "Hz",
    22: "l/min",
    23: "bar",
    24: "",
    25: "km",
    26: "m",
    27: "mm",
    28: "m³",
    35: "l/d",
    36: "m/s",
    37: "m³/min",
    38: "m³/h",
    39: "m³/d",
    40: "mm/min",
    41: "mm/h",
    42: "mm/d",
    43: "Aus/Ein",
    44: "Nein/Ja",
    46: "°C",
    50: "€",
    51: "$",
    52: "g/m³",
    53: "",
    54: "°",
    56: "°",
    57: "Sek",
    58: "",
    59: "%",
    60: "Uhr",
    63: "A",
    65: "mbar",
    66: "Pa",
    67: "ppm",
}

DEVICE_NAMES: dict[str, str] = {
    "80": "UVR1611",
    "87": "UVR16x2",
    "88": "RSM610",
    "89": "CAN-I/O45",
    "8B": "CAN-EZ2",
    "8C": "CAN-MTx2",
    "8D": "CAN-BC2",
    "8E": "UVR65",
    "8F": "CAN-EZ3",
    "91": "UVR610",
    "92": "UVR67",
    "A3": "BL_NET",
}

VERSIONS: dict[int, str] = {
    1: "1.25.2 2016-12-12",
    2: "1.26.1 2017-02-24",
    3: "1.28.0 2017-11-09",
    4: "1.34.2 2019-04-04",
    5: "1.35.1 2019-07-02",
    6: "1.38.1 2021-02-04",
}

CATEGORY_KEY_TO_DATA_KEY: dict[str, str] = {
    "inputs": "Inputs",
    "outputs": "Outputs",
    "dl_bus": "DL-Bus",
    "logging_analog": "Logging_Analog",
    "logging_digital": "Logging_Digital",
}

QUERY_PARAM_TO_CATEGORY: dict[str, str] = {
    "I": "inputs",
    "O": "outputs",
    "D": "dl_bus",
    "La": "logging_analog",
    "Ld": "logging_digital",
}
