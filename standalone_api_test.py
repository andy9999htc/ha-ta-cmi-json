"""Standalone smoke tests for the TA CMI API client.

Run with:
    python standalone_api_test.py
"""

from __future__ import annotations

import importlib.util
import pathlib
import sys
import types
import unittest
from unittest.mock import MagicMock, patch


def _load_client_class() -> type:
    """Load TaCmiClient directly from source files without HA imports."""
    repo_root = pathlib.Path(__file__).resolve().parent
    package_root = repo_root / "custom_components" / "ta_cmi_uvr"

    if "custom_components" not in sys.modules:
        custom_components_pkg = types.ModuleType("custom_components")
        custom_components_pkg.__path__ = [str(repo_root / "custom_components")]
        sys.modules["custom_components"] = custom_components_pkg

    if "custom_components.ta_cmi_uvr" not in sys.modules:
        integration_pkg = types.ModuleType("custom_components.ta_cmi_uvr")
        integration_pkg.__path__ = [str(package_root)]
        sys.modules["custom_components.ta_cmi_uvr"] = integration_pkg

    for module_name in ("const", "helpers", "models"):
        qualified = f"custom_components.ta_cmi_uvr.{module_name}"
        if qualified in sys.modules:
            continue
        spec = importlib.util.spec_from_file_location(qualified, package_root / f"{module_name}.py")
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        sys.modules[qualified] = module
        spec.loader.exec_module(module)

    api_name = "custom_components.ta_cmi_uvr.api"
    api_spec = importlib.util.spec_from_file_location(api_name, package_root / "api.py")
    assert api_spec and api_spec.loader
    api_module = importlib.util.module_from_spec(api_spec)
    sys.modules[api_name] = api_module
    api_spec.loader.exec_module(api_module)

    return api_module.TaCmiClient


TaCmiClient = _load_client_class()


def _mock_json_response(payload: dict) -> MagicMock:
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = payload
    response.raise_for_status.return_value = None
    return response


class TestTaCmiStandalone(unittest.TestCase):
    """Small standalone smoke tests."""

    def _client(self) -> object:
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
    def test_fetch_snapshot(self, mock_session_class: MagicMock) -> None:
        mock_session = MagicMock()
        mock_session_class.return_value = mock_session

        payload = {
            "Status": "OK",
            "Header": {"Device": "87", "Version": 6},
            "Data": {
                "Inputs": {"1": {"Value": {"Value": 50.1, "Unit": 1}}},
                "Outputs": {"1": {"Value": {"Value": 1, "Unit": 44}}},
            },
        }
        mock_session.get.return_value = _mock_json_response(payload)

        snapshot = self._client().fetch_snapshot()

        self.assertEqual(snapshot.data.status, "OK")
        self.assertEqual(snapshot.data.model, "UVR16x2")
        self.assertEqual(snapshot.data.readings["t_kollektor"].value, 50.1)

    @patch("custom_components.ta_cmi_uvr.api.requests.Session")
    def test_fixwert_request(self, mock_session_class: MagicMock) -> None:
        mock_session = MagicMock()
        mock_session_class.return_value = mock_session

        response = MagicMock()
        response.status_code = 200
        response.text = "ok"
        response.raise_for_status.return_value = None
        mock_session.get.return_value = response

        client = self._client()
        client.set_fixwert("fixwertDigital", 2, 1)

        args, _kwargs = mock_session.get.call_args
        self.assertIn("changeadrx2=01000144141101", args[0])
        self.assertIn("changetox2=1", args[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
