"""Data coordinators for TA CMI UVR."""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import TaCmiAuthError, TaCmiClient, TaCmiConnectionError, TaCmiDataError
from .const import (
    CONF_HOST,
    CONF_NODE_ID,
    CONF_OUTPUT_STATES_INTERVAL,
    CONF_PASSWORD,
    CONF_QUERY_PARAMS,
    CONF_READING_NAMES_DL_BUS,
    CONF_READING_NAMES_INPUTS,
    CONF_READING_NAMES_LOGGING_ANALOG,
    CONF_READING_NAMES_LOGGING_DIGITAL,
    CONF_READING_NAMES_OUTPUTS,
    CONF_SCAN_INTERVAL,
    CONF_USERNAME,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)
from .helpers import parse_mapping_text
from .models import IntegrationData

_LOGGER = logging.getLogger(__name__)


class TaCmiDataCoordinator(DataUpdateCoordinator[IntegrationData]):
    """Coordinator for periodic /INCLUDE/api.cgi polling."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.entry = entry
        scan_interval = int(entry.options.get(CONF_SCAN_INTERVAL, entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)))

        self.mapping_by_category: dict[str, dict[int, str]] = {
            "inputs": parse_mapping_text(entry.options.get(CONF_READING_NAMES_INPUTS, entry.data.get(CONF_READING_NAMES_INPUTS, ""))),
            "outputs": parse_mapping_text(entry.options.get(CONF_READING_NAMES_OUTPUTS, entry.data.get(CONF_READING_NAMES_OUTPUTS, ""))),
            "dl_bus": parse_mapping_text(entry.options.get(CONF_READING_NAMES_DL_BUS, entry.data.get(CONF_READING_NAMES_DL_BUS, ""))),
            "logging_analog": parse_mapping_text(entry.options.get(CONF_READING_NAMES_LOGGING_ANALOG, entry.data.get(CONF_READING_NAMES_LOGGING_ANALOG, ""))),
            "logging_digital": parse_mapping_text(entry.options.get(CONF_READING_NAMES_LOGGING_DIGITAL, entry.data.get(CONF_READING_NAMES_LOGGING_DIGITAL, ""))),
        }

        self.client = TaCmiClient(
            host=entry.data[CONF_HOST],
            node_id=int(entry.data[CONF_NODE_ID]),
            username=entry.data[CONF_USERNAME],
            password=entry.data[CONF_PASSWORD],
            query_params=entry.options.get(CONF_QUERY_PARAMS, entry.data.get(CONF_QUERY_PARAMS, "")),
            mapping_by_category=self.mapping_by_category,
        )

        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            config_entry=entry,
            update_interval=timedelta(seconds=scan_interval),
            always_update=True,
        )

    async def _async_update_data(self) -> IntegrationData:
        try:
            snapshot = await self.hass.async_add_executor_job(self.client.fetch_snapshot)
        except TaCmiAuthError as err:
            raise ConfigEntryAuthFailed("Authentication failed") from err
        except TaCmiConnectionError as err:
            raise UpdateFailed(f"Connection error: {err}") from err
        except TaCmiDataError as err:
            raise UpdateFailed(f"Data error: {err}") from err
        except Exception as err:
            raise UpdateFailed(f"Unexpected update error: {err}") from err

        return snapshot.data


class TaCmiOutputCoordinator(DataUpdateCoordinator[dict[str, int]]):
    """Coordinator for periodic /INCLUDE/agx2.cgi output state polling."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, data_coordinator: TaCmiDataCoordinator) -> None:
        self.entry = entry
        self.data_coordinator = data_coordinator
        output_interval = entry.options.get(CONF_OUTPUT_STATES_INTERVAL, entry.data.get(CONF_OUTPUT_STATES_INTERVAL))

        interval = None
        if output_interval:
            interval = timedelta(seconds=int(output_interval))

        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_outputs",
            config_entry=entry,
            update_interval=interval,
            always_update=True,
        )

    async def _async_update_data(self) -> dict[str, int]:
        mapping = self.data_coordinator.mapping_by_category.get("outputs", {})
        if not mapping:
            return {}

        try:
            states, raw = await self.hass.async_add_executor_job(
                self.data_coordinator.client.fetch_output_states,
                mapping,
            )
        except TaCmiAuthError as err:
            raise ConfigEntryAuthFailed("Authentication failed") from err
        except TaCmiConnectionError as err:
            raise UpdateFailed(f"Connection error: {err}") from err
        except TaCmiDataError as err:
            raise UpdateFailed(f"Data error: {err}") from err
        except Exception as err:
            raise UpdateFailed(f"Unexpected output update error: {err}") from err

        if self.data_coordinator.data is not None:
            self.data_coordinator.data.output_states = states
            self.data_coordinator.data.raw_output_states = raw

        return states

    async def async_refresh_with_retry(self, attempts: int = 2, delay_seconds: float = 0.5) -> None:
        """Refresh output states with a small retry helper."""
        last_err: Exception | None = None
        for attempt in range(attempts):
            try:
                await self.async_request_refresh()
                return
            except Exception as err:  # noqa: BLE001
                last_err = err
                if attempt + 1 < attempts:
                    await asyncio.sleep(delay_seconds)
        if last_err is not None:
            raise last_err
