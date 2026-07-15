"""Unit tests for helper functions."""

from __future__ import annotations

from custom_components.ta_cmi_uvr.helpers import (
    parse_mapping_text,
    parse_query_params,
    parse_set_commands,
    sanitize_reading_name,
)


def test_parse_mapping_text_basic() -> None:
    mapping = parse_mapping_text("1:T.Kollektor 5:T.Vorlauf")
    assert mapping == {1: "t_kollektor", 5: "t_vorlauf"}


def test_parse_mapping_text_ignores_invalid_tokens() -> None:
    mapping = parse_mapping_text("foo 2:Flow abc:xyz 3:")
    assert mapping == {2: "flow"}


def test_sanitize_reading_name() -> None:
    assert sanitize_reading_name(" Temp Solar RL ") == "temp_solar_rl"


def test_parse_set_commands() -> None:
    commands = parse_set_commands(
        """
        Light_on:noArg fixwertImpuls 3 1
        Water_Temperature fixwertAnalog 7
        """
    )
    assert commands["light_on"] == ("fixwertImpuls", 3, "1")
    assert commands["water_temperature"] == ("fixwertAnalog", 7, None)


def test_parse_query_params_list_and_brackets() -> None:
    assert parse_query_params("<I,O,D,La,Ld>") == {"I", "O", "D", "La", "Ld"}


def test_parse_query_params_compact() -> None:
    assert parse_query_params("IODLaLd") == {"I", "O", "D", "La", "Ld"}
