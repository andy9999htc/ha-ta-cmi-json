"""Regression tests for config flow schema and interval parsing."""

from __future__ import annotations

import importlib
import sys
from types import ModuleType

import pytest


def _install_homeassistant_stubs() -> None:
    """Install minimal Home Assistant stubs so config_flow imports in unit tests."""
    if "homeassistant" in sys.modules:
        return

    homeassistant = ModuleType("homeassistant")

    config_entries = ModuleType("homeassistant.config_entries")

    class _ConfigEntry:
        data: dict = {}
        options: dict = {}

    class _ConfigFlow:
        def __init_subclass__(cls, **_kwargs):  # type: ignore[no-untyped-def]
            return None

    class _OptionsFlow:
        pass

    config_entries.ConfigEntry = _ConfigEntry
    config_entries.ConfigFlow = _ConfigFlow
    config_entries.OptionsFlow = _OptionsFlow

    data_entry_flow = ModuleType("homeassistant.data_entry_flow")
    data_entry_flow.FlowResult = dict

    homeassistant.config_entries = config_entries
    homeassistant.data_entry_flow = data_entry_flow

    sys.modules["homeassistant"] = homeassistant
    sys.modules["homeassistant.config_entries"] = config_entries
    sys.modules["homeassistant.data_entry_flow"] = data_entry_flow


_install_homeassistant_stubs()
config_flow = importlib.import_module("custom_components.ta_cmi_uvr.config_flow")


def test_output_states_interval_parse_blank_to_none() -> None:
    assert config_flow.TaCmiUvrConfigFlow._parse_output_states_interval("") is None
    assert config_flow.TaCmiUvrConfigFlow._parse_output_states_interval(None) is None


def test_output_states_interval_parse_valid_values() -> None:
    assert config_flow.TaCmiUvrConfigFlow._parse_output_states_interval("5") == 5
    assert config_flow.TaCmiUvrConfigFlow._parse_output_states_interval(12) == 12


def test_output_states_interval_parse_invalid_values() -> None:
    with pytest.raises(ValueError):
        config_flow.TaCmiUvrConfigFlow._parse_output_states_interval("4")

    with pytest.raises(ValueError):
        config_flow.TaCmiUvrConfigFlow._parse_output_states_interval("abc")


def test_schema_uses_string_for_optional_output_states_interval() -> None:
    schema = config_flow.TaCmiUvrConfigFlow()._build_schema({})
    output_key = next(
        key
        for key in schema.schema
        if key.schema == config_flow.CONF_OUTPUT_STATES_INTERVAL
    )
    assert schema.schema[output_key] is str
