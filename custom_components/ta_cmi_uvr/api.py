"""HTTP API client for TA CMI JSON endpoints."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any

import requests

from .const import (
    CATEGORY_KEY_TO_DATA_KEY,
    DEVICE_NAMES,
    FIXWERT_TYPES,
    OUTPUT_STATES,
    QUERY_PARAM_TO_CATEGORY,
    RAST_STATES,
    UNITS,
    VERSIONS,
)
from .helpers import coerce_int, flatten_json, first_existing_key, parse_query_params
from .models import IntegrationData, MappedReading

_LOGGER = logging.getLogger(__name__)


class TaCmiApiError(Exception):
    """Base API exception."""


class TaCmiAuthError(TaCmiApiError):
    """Authentication failure."""


class TaCmiConnectionError(TaCmiApiError):
    """Connection failure."""


class TaCmiDataError(TaCmiApiError):
    """Response/data error."""


@dataclass(slots=True)
class TaCmiSnapshot:
    """Parsed snapshot from a single JSON API poll."""

    data: IntegrationData
    flattened: dict[str, Any]


class TaCmiClient:
    """Synchronous client for CMI endpoints used by Home Assistant coordinator."""

    def __init__(
        self,
        host: str,
        node_id: int,
        username: str,
        password: str,
        query_params: str,
        mapping_by_category: dict[str, dict[int, str]],
        timeout: int = 10,
    ) -> None:
        self._host = host
        self._node_id = node_id
        self._username = username
        self._password = password
        self._query_params = query_params
        self._mapping_by_category = mapping_by_category
        self._timeout = timeout
        self._session = requests.Session()

    @property
    def node_id_hex(self) -> str:
        """Node id as 2-char hex string."""
        return f"{self._node_id:02x}"

    def _request_json(self, path_and_query: str, headers: dict[str, str] | None = None) -> dict[str, Any]:
        url = f"http://{self._host}{path_and_query}"
        try:
            response = self._session.get(
                url,
                headers=headers,
                auth=(self._username, self._password),
                timeout=self._timeout,
            )
        except requests.RequestException as err:
            raise TaCmiConnectionError(str(err)) from err

        if response.status_code in (401, 403):
            raise TaCmiAuthError("Authentication failed")

        try:
            response.raise_for_status()
        except requests.RequestException as err:
            raise TaCmiConnectionError(str(err)) from err

        try:
            data = response.json()
        except ValueError as err:
            raise TaCmiDataError("Could not decode JSON response") from err

        if not isinstance(data, dict):
            raise TaCmiDataError(f"Unexpected JSON root type: {type(data)}")

        return data

    def _request_text(self, path_and_query: str, headers: dict[str, str] | None = None) -> str:
        url = f"http://{self._host}{path_and_query}"
        try:
            response = self._session.get(
                url,
                headers=headers,
                auth=(self._username, self._password),
                timeout=self._timeout,
            )
        except requests.RequestException as err:
            raise TaCmiConnectionError(str(err)) from err

        if response.status_code in (401, 403):
            raise TaCmiAuthError("Authentication failed")

        try:
            response.raise_for_status()
        except requests.RequestException as err:
            raise TaCmiConnectionError(str(err)) from err

        return response.text

    def _extract_metadata(self, flattened: dict[str, Any], state: IntegrationData) -> None:
        status = first_existing_key(flattened, ("Status", "status"))
        if status is not None:
            state.status = str(status)

        header_device = first_existing_key(flattened, ("Header_Device", "header_device"))
        if header_device is not None:
            code = str(header_device).upper()
            state.model = DEVICE_NAMES.get(code, f"unknown: {code}")

        header_version = first_existing_key(flattened, ("Header_Version", "header_version"))
        version_int = coerce_int(header_version)
        if version_int is not None:
            state.api_version = VERSIONS.get(version_int, f"unknown: {version_int}")

    @staticmethod
    def _get_data_category_container(raw_json: dict[str, Any], data_key: str) -> Any:
        """Return category container from Data for known naming variants."""
        data = raw_json.get("Data")
        if not isinstance(data, dict):
            return None

        candidates = [
            data_key,
            data_key.replace("_", ""),
            data_key.replace("_", "-"),
        ]

        for key in candidates:
            if key in data:
                return data[key]
        return None

    @staticmethod
    def _extract_from_numbered_list(
        container: Any,
        index: int,
        *,
        prefer_positional: bool = False,
    ) -> tuple[Any, int | None, int | None] | None:
        """Extract value/unit/ras from list payload entries.

        Supports both:
        - Number-based addressing (entry["Number"] == index)
        - FHEM-compatible positional addressing (1-based list position)
        """
        if not isinstance(container, list):
            return None

        def _from_number() -> tuple[Any, int | None, int | None] | None:
            for entry in container:
                if not isinstance(entry, dict):
                    continue
                number = coerce_int(entry.get("Number"))
                if number != index:
                    continue

                value_block = entry.get("Value")
                if not isinstance(value_block, dict):
                    return None

                value = value_block.get("Value")
                unit_value = coerce_int(value_block.get("Unit"))
                ras_value = coerce_int(value_block.get("RAS"))
                return value, unit_value, ras_value
            return None

        def _from_position() -> tuple[Any, int | None, int | None] | None:
            pos = index - 1
            if pos < 0 or pos >= len(container):
                return None

            entry = container[pos]
            if not isinstance(entry, dict):
                return None

            value_block = entry.get("Value")
            if not isinstance(value_block, dict):
                return None

            value = value_block.get("Value")
            unit_value = coerce_int(value_block.get("Unit"))
            ras_value = coerce_int(value_block.get("RAS"))
            return value, unit_value, ras_value

        if prefer_positional:
            return _from_position() or _from_number()

        return _from_number() or _from_position()

    @staticmethod
    def _is_fhem_positional_mapping(indices: list[int]) -> bool:
        """Detect FHEM-style positional mapping keys (1..n, contiguous)."""
        if not indices:
            return False
        sorted_indices = sorted(indices)
        if sorted_indices[0] != 1:
            return False
        return sorted_indices == list(range(1, len(sorted_indices) + 1))

    def _extract_mapped_readings(self, flattened: dict[str, Any], raw_json: dict[str, Any], state: IntegrationData) -> None:
        active_query_params = parse_query_params(self._query_params)

        for query_param, category in QUERY_PARAM_TO_CATEGORY.items():
            if query_param not in active_query_params:
                continue

            mappings = self._mapping_by_category.get(category, {})
            if not mappings:
                continue

            data_key = CATEGORY_KEY_TO_DATA_KEY[category]
            container = self._get_data_category_container(raw_json, data_key)
            is_list_container = isinstance(container, list)
            prefer_positional = False
            if is_list_container:
                prefer_positional = self._is_fhem_positional_mapping(list(mappings.keys()))
            for index, reading_name in mappings.items():
                base = f"Data_{data_key}_{index}_Value"
                value_key = f"{base}_Value"
                ras_key = f"{base}_RAS"
                unit_key = f"{base}_Unit"

                if is_list_container:
                    extracted = self._extract_from_numbered_list(
                        container,
                        index,
                        prefer_positional=prefer_positional,
                    )
                    if extracted is None:
                        continue
                    value, unit_value, ras_value = extracted
                else:
                    if value_key not in flattened:
                        continue
                    value = flattened.get(value_key)
                    unit_value = coerce_int(flattened.get(unit_key))
                    ras_value = coerce_int(flattened.get(ras_key))

                unit = UNITS.get(unit_value, f"unknown: {unit_value}") if unit_value is not None else None
                ras_pretty = RAST_STATES.get(ras_value) if ras_value is not None else None

                state.readings[reading_name] = MappedReading(
                    category=category,
                    index=index,
                    name=reading_name,
                    value=value,
                    unit=unit,
                    ras=ras_value,
                    ras_pretty=ras_pretty,
                )

    def fetch_snapshot(self) -> TaCmiSnapshot:
        """Fetch mapped values from /INCLUDE/api.cgi."""
        ts = time.time()
        path = f"/INCLUDE/api.cgi?jsonnode={self._node_id}&jsonparam={self._query_params}&_={ts}"
        raw_json = self._request_json(path, headers={"User-Agent": "Home Assistant", "Accept": "application/json"})
        flattened = flatten_json(raw_json)

        data = IntegrationData()
        self._extract_metadata(flattened, data)
        self._extract_mapped_readings(flattened, raw_json, data)

        if data.status.upper() != "OK":
            data.error = f"CMI returned status {data.status}"
            _LOGGER.debug("CMI returned non-OK status: %s", data.status)

        return TaCmiSnapshot(data=data, flattened=flattened)

    def fetch_output_states(self, output_mappings: dict[int, str]) -> tuple[dict[str, int], list[str]]:
        """Fetch raw output state list from /INCLUDE/agx2.cgi and map to reading names."""
        ts = time.time()
        path = f"/INCLUDE/agx2.cgi?nodex2={self.node_id_hex}&_={ts}"
        text = self._request_text(path, headers={"User-Agent": "Home Assistant", "Accept": "text/plain"})

        values = [part.strip() for part in text.split(";")]
        mapped: dict[str, int] = {}

        for index, reading_name in output_mappings.items():
            value_idx = index + 1
            if value_idx >= len(values):
                continue
            state_num = coerce_int(values[value_idx])
            if state_num is None:
                continue
            mapped[reading_name] = state_num

        return mapped, values

    def set_fixwert(self, kind: str, index: int, value: str | int | float) -> None:
        """Write a fix value via /INCLUDE/change.cgi."""
        if kind not in FIXWERT_TYPES:
            raise TaCmiDataError(f"Unsupported fixwert kind: {kind}")
        if index < 1:
            raise TaCmiDataError("Index must be >= 1")

        hex_index = f"{(index - 1):02x}"
        node_hex = self.node_id_hex
        fixwert_type = FIXWERT_TYPES[kind]

        ts = time.time()
        path = (
            f"/INCLUDE/change.cgi?changeadrx2={node_hex}00{hex_index}4414{fixwert_type}01"
            f"&changetox2={value}&_={ts}"
        )
        headers = {"Referer": f"http://{self._host}/menupagex.cgi?nodex2={node_hex}005800"}

        _ = self._request_text(path, headers=headers)

    @staticmethod
    def output_state_pretty(state: int | None) -> str | None:
        """Convert output state code to human readable text."""
        if state is None:
            return None
        return OUTPUT_STATES.get(state, f"?:{state}")
