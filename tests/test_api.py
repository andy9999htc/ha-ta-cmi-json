"""Unit tests for TA CMI API client."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
import requests

from custom_components.ta_cmi_uvr.api import (
    TaCmiAuthError,
    TaCmiClient,
    TaCmiConnectionError,
    TaCmiDataError,
)


def _mock_json_response(payload: dict, status_code: int = 200) -> MagicMock:
    response = MagicMock()
    response.status_code = status_code
    response.json.return_value = payload
    response.raise_for_status.return_value = None
    response.text = ""
    return response


def _client() -> TaCmiClient:
    return TaCmiClient(
        host="192.168.1.2",
        node_id=1,
        username="admin",
        password="admin",
        query_params="I,O,D",
        mapping_by_category={
            "inputs": {1: "t_kollektor"},
            "outputs": {1: "pump_output"},
            "dl_bus": {},
            "logging_analog": {},
            "logging_digital": {},
        },
    )


@patch("custom_components.ta_cmi_uvr.api.requests.Session")
def test_fetch_snapshot_maps_values(mock_session_class: MagicMock) -> None:
    mock_session = MagicMock()
    mock_session_class.return_value = mock_session

    payload = {
        "Status": "OK",
        "Header": {"Device": "87", "Version": 6},
        "Data": {
            "Inputs": {"1": {"Value": {"Value": 42.5, "Unit": 1}}},
            "Outputs": {"1": {"Value": {"Value": 1, "Unit": 44}}},
        },
    }
    mock_session.get.return_value = _mock_json_response(payload)

    client = _client()
    snapshot = client.fetch_snapshot()

    assert snapshot.data.status == "OK"
    assert snapshot.data.model == "UVR16x2"
    assert snapshot.data.api_version == "1.38.1 2021-02-04"
    assert snapshot.data.readings["t_kollektor"].value == 42.5
    assert snapshot.data.readings["t_kollektor"].unit == "°C"
    assert snapshot.data.readings["pump_output"].value == 1


@patch("custom_components.ta_cmi_uvr.api.requests.Session")
def test_fetch_snapshot_maps_numbered_input_list(mock_session_class: MagicMock) -> None:
    """Support real CMI payload shape where Inputs is a list with Number fields."""
    mock_session = MagicMock()
    mock_session_class.return_value = mock_session

    payload = {
        "Header": {"Version": 5, "Device": "87", "Timestamp": 1784153897},
        "Data": {
            "Inputs": [
                {"Number": 5, "AD": "A", "Value": {"Value": 24.8, "Unit": "1"}},
                {"Number": 6, "AD": "A", "Value": {"Value": 18.8, "Unit": "1"}},
            ]
        },
        "Status": "OK",
        "Status code": 0,
    }
    mock_session.get.return_value = _mock_json_response(payload)

    client = TaCmiClient(
        host="192.168.1.2",
        node_id=1,
        username="admin",
        password="admin",
        query_params="I",
        mapping_by_category={
            "inputs": {5: "ta_input_5", 6: "ta_input_6"},
            "outputs": {},
            "dl_bus": {},
            "logging_analog": {},
            "logging_digital": {},
        },
    )

    snapshot = client.fetch_snapshot()

    assert snapshot.data.status == "OK"
    assert snapshot.data.model == "UVR16x2"
    assert snapshot.data.api_version == "1.35.1 2019-07-02"
    assert snapshot.data.readings["ta_input_5"].value == 24.8
    assert snapshot.data.readings["ta_input_5"].unit == "°C"
    assert snapshot.data.readings["ta_input_6"].value == 18.8


@patch("custom_components.ta_cmi_uvr.api.requests.Session")
def test_fetch_snapshot_maps_positional_input_list_fhem_style(mock_session_class: MagicMock) -> None:
    """Support FHEM-style mapping where indices refer to list position (1..n)."""
    mock_session = MagicMock()
    mock_session_class.return_value = mock_session

    payload = {
        "Header": {"Version": 5, "Device": "87", "Timestamp": 1784153897},
        "Data": {
            "Inputs": [
                {"Number": 5, "AD": "A", "Value": {"Value": 28.9, "Unit": "1"}},
                {"Number": 6, "AD": "A", "Value": {"Value": 19.3, "Unit": "1"}},
                {"Number": 7, "AD": "A", "Value": {"Value": 0.00, "Unit": "10"}},
                {"Number": 8, "AD": "A", "Value": {"Value": 9999.9, "Unit": "1"}},
                {"Number": 9, "AD": "D", "Value": {"Value": 0, "Unit": "43"}},
                {"Number": 10, "AD": "D", "Value": {"Value": 0, "Unit": "43"}},
                {"Number": 15, "AD": "A", "Value": {"Value": 0.00, "Unit": "10"}},
                {"Number": 16, "AD": "A", "Value": {"Value": 0.01, "Unit": "10"}},
            ]
        },
        "Status": "OK",
        "Status code": 0,
    }
    mock_session.get.return_value = _mock_json_response(payload)

    client = TaCmiClient(
        host="192.168.1.2",
        node_id=1,
        username="admin",
        password="admin",
        query_params="I",
        mapping_by_category={
            "inputs": {
                1: "t_heizkreis_vl",
                2: "t_aussen",
                3: "stromzaehler_wp0",
                4: "t_warmwasser",
                5: "stoerung_pelletskessel",
                6: "stoerung_wp",
                7: "pv_ueberschuss",
                8: "stromzaehler_wp",
            },
            "outputs": {},
            "dl_bus": {},
            "logging_analog": {},
            "logging_digital": {},
        },
    )

    snapshot = client.fetch_snapshot()

    assert snapshot.data.readings["t_heizkreis_vl"].value == 28.9
    assert snapshot.data.readings["t_aussen"].value == 19.3
    assert snapshot.data.readings["stromzaehler_wp0"].value == 0.00
    assert snapshot.data.readings["stromzaehler_wp"].value == 0.01
    assert snapshot.data.readings["t_warmwasser"].value == 9999.9
    assert snapshot.data.readings["t_heizkreis_vl"].unit == "°C"


@patch("custom_components.ta_cmi_uvr.api.requests.Session")
def test_fetch_output_states(mock_session_class: MagicMock) -> None:
    mock_session = MagicMock()
    mock_session_class.return_value = mock_session

    response = MagicMock()
    response.status_code = 200
    response.text = "header;3;1;tail"
    response.raise_for_status.return_value = None

    mock_session.get.return_value = response

    client = _client()
    states, raw = client.fetch_output_states({1: "pump_output"})

    assert states["pump_output"] == 1
    assert raw[1] == "3"


@patch("custom_components.ta_cmi_uvr.api.requests.Session")
def test_set_fixwert_request(mock_session_class: MagicMock) -> None:
    mock_session = MagicMock()
    mock_session_class.return_value = mock_session

    response = MagicMock()
    response.status_code = 200
    response.text = "ok"
    response.raise_for_status.return_value = None
    mock_session.get.return_value = response

    client = _client()
    client.set_fixwert("fixwertAnalog", 3, 64.0)

    args, _kwargs = mock_session.get.call_args
    url = args[0]
    assert "changeadrx2=0100024414D101" in url
    assert "changetox2=64.0" in url


@patch("custom_components.ta_cmi_uvr.api.requests.Session")
def test_fetch_snapshot_auth_error(mock_session_class: MagicMock) -> None:
    mock_session = MagicMock()
    mock_session_class.return_value = mock_session

    response = MagicMock()
    response.status_code = 401
    response.raise_for_status.return_value = None
    mock_session.get.return_value = response

    client = _client()
    with pytest.raises(TaCmiAuthError):
        client.fetch_snapshot()


@patch("custom_components.ta_cmi_uvr.api.requests.Session")
def test_fetch_snapshot_json_error(mock_session_class: MagicMock) -> None:
    mock_session = MagicMock()
    mock_session_class.return_value = mock_session

    response = MagicMock()
    response.status_code = 200
    response.raise_for_status.return_value = None
    response.json.side_effect = ValueError("bad json")
    mock_session.get.return_value = response

    client = _client()
    with pytest.raises(TaCmiDataError):
        client.fetch_snapshot()


@patch("custom_components.ta_cmi_uvr.api.requests.Session")
def test_fetch_snapshot_connection_error(mock_session_class: MagicMock) -> None:
    mock_session = MagicMock()
    mock_session_class.return_value = mock_session
    mock_session.get.side_effect = requests.RequestException("connection failed")

    client = _client()
    with pytest.raises(TaCmiConnectionError):
        client.fetch_snapshot()
