"""Config flow for TA CMI UVR integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResult

from .api import TaCmiAuthError, TaCmiClient, TaCmiConnectionError, TaCmiDataError
from .const import (
    CONF_HOST,
    CONF_INCLUDE_PRETTY_SENSORS,
    CONF_INCLUDE_UNIT_SENSORS,
    CONF_NODE_ID,
    CONF_OUTPUT_STATES_INTERVAL,
    CONF_PASSWORD,
    CONF_PRETTY_OUTPUT_STATES,
    CONF_QUERY_PARAMS,
    CONF_READING_NAMES_DL_BUS,
    CONF_READING_NAMES_INPUTS,
    CONF_READING_NAMES_LOGGING_ANALOG,
    CONF_READING_NAMES_LOGGING_DIGITAL,
    CONF_READING_NAMES_OUTPUTS,
    CONF_SCAN_INTERVAL,
    CONF_SET_COMMANDS,
    CONF_USERNAME,
    DEFAULT_INCLUDE_PRETTY_SENSORS,
    DEFAULT_INCLUDE_UNIT_SENSORS,
    DEFAULT_PRETTY_OUTPUT_STATES,
    DEFAULT_QUERY_PARAMS,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MIN_OUTPUT_STATES_INTERVAL,
    MIN_SCAN_INTERVAL,
)


class TaCmiUvrConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for TA CMI UVR."""

    VERSION = 1

    @staticmethod
    def async_get_options_flow(config_entry: config_entries.ConfigEntry) -> config_entries.OptionsFlow:
        """Get options flow."""
        return TaCmiUvrOptionsFlow(config_entry)

    def _build_schema(self, defaults: dict[str, Any]) -> vol.Schema:
        output_states_interval_default = defaults.get(CONF_OUTPUT_STATES_INTERVAL)
        if output_states_interval_default in (None, ""):
            output_states_interval_default = ""
        else:
            output_states_interval_default = str(output_states_interval_default)

        return vol.Schema(
            {
                vol.Required(CONF_HOST, default=defaults.get(CONF_HOST, "")): str,
                vol.Required(CONF_NODE_ID, default=defaults.get(CONF_NODE_ID, 1)): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=255)
                ),
                vol.Optional(CONF_QUERY_PARAMS, default=defaults.get(CONF_QUERY_PARAMS, DEFAULT_QUERY_PARAMS)): str,
                vol.Required(CONF_USERNAME, default=defaults.get(CONF_USERNAME, "admin")): str,
                vol.Required(CONF_PASSWORD, default=defaults.get(CONF_PASSWORD, "admin")): str,
                vol.Optional(CONF_SCAN_INTERVAL, default=defaults.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)): vol.All(
                    vol.Coerce(int), vol.Range(min=MIN_SCAN_INTERVAL)
                ),
                vol.Optional(
                    CONF_OUTPUT_STATES_INTERVAL,
                    default=output_states_interval_default,
                ): str,
                vol.Optional(
                    CONF_READING_NAMES_INPUTS,
                    default=defaults.get(CONF_READING_NAMES_INPUTS, ""),
                ): str,
                vol.Optional(
                    CONF_READING_NAMES_OUTPUTS,
                    default=defaults.get(CONF_READING_NAMES_OUTPUTS, ""),
                ): str,
                vol.Optional(
                    CONF_READING_NAMES_DL_BUS,
                    default=defaults.get(CONF_READING_NAMES_DL_BUS, ""),
                ): str,
                vol.Optional(
                    CONF_READING_NAMES_LOGGING_ANALOG,
                    default=defaults.get(CONF_READING_NAMES_LOGGING_ANALOG, ""),
                ): str,
                vol.Optional(
                    CONF_READING_NAMES_LOGGING_DIGITAL,
                    default=defaults.get(CONF_READING_NAMES_LOGGING_DIGITAL, ""),
                ): str,
                vol.Optional(
                    CONF_INCLUDE_UNIT_SENSORS,
                    default=defaults.get(CONF_INCLUDE_UNIT_SENSORS, DEFAULT_INCLUDE_UNIT_SENSORS),
                ): bool,
                vol.Optional(
                    CONF_INCLUDE_PRETTY_SENSORS,
                    default=defaults.get(CONF_INCLUDE_PRETTY_SENSORS, DEFAULT_INCLUDE_PRETTY_SENSORS),
                ): bool,
                vol.Optional(
                    CONF_PRETTY_OUTPUT_STATES,
                    default=defaults.get(CONF_PRETTY_OUTPUT_STATES, DEFAULT_PRETTY_OUTPUT_STATES),
                ): bool,
                vol.Optional(CONF_SET_COMMANDS, default=defaults.get(CONF_SET_COMMANDS, "")): str,
            }
        )

    @staticmethod
    def _parse_output_states_interval(value: Any) -> int | None:
        """Parse optional output states interval from config flow input."""
        if value in (None, ""):
            return None

        parsed = int(value)
        if parsed < MIN_OUTPUT_STATES_INTERVAL:
            raise ValueError
        return parsed

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Handle initial setup."""
        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                user_input[CONF_OUTPUT_STATES_INTERVAL] = self._parse_output_states_interval(
                    user_input.get(CONF_OUTPUT_STATES_INTERVAL)
                )
            except (TypeError, ValueError):
                errors[CONF_OUTPUT_STATES_INTERVAL] = "invalid_output_states_interval"

        if user_input is not None and not errors:
            try:
                client = TaCmiClient(
                    host=user_input[CONF_HOST],
                    node_id=int(user_input[CONF_NODE_ID]),
                    username=user_input[CONF_USERNAME],
                    password=user_input[CONF_PASSWORD],
                    query_params=user_input.get(CONF_QUERY_PARAMS, DEFAULT_QUERY_PARAMS),
                    mapping_by_category={},
                )
                await self.hass.async_add_executor_job(client.fetch_snapshot)
            except TaCmiAuthError:
                errors["base"] = "auth"
            except TaCmiConnectionError:
                errors["base"] = "cannot_connect"
            except TaCmiDataError:
                errors["base"] = "invalid_response"
            except Exception:
                errors["base"] = "unknown"
            else:
                unique = f"{user_input[CONF_HOST]}_{int(user_input[CONF_NODE_ID])}"
                await self.async_set_unique_id(unique)
                self._abort_if_unique_id_configured()

                return self.async_create_entry(
                    title=f"TA CMI {user_input[CONF_HOST]}:{user_input[CONF_NODE_ID]}",
                    data=user_input,
                )

        return self.async_show_form(step_id="user", data_schema=self._build_schema({}), errors=errors)


class TaCmiUvrOptionsFlow(config_entries.OptionsFlow):
    """Options flow for TA CMI UVR integration."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self.config_entry = config_entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Manage options."""
        if user_input is not None:
            try:
                user_input[CONF_OUTPUT_STATES_INTERVAL] = TaCmiUvrConfigFlow._parse_output_states_interval(
                    user_input.get(CONF_OUTPUT_STATES_INTERVAL)
                )
            except (TypeError, ValueError):
                schema = TaCmiUvrConfigFlow()._build_schema(user_input)
                return self.async_show_form(
                    step_id="init",
                    data_schema=schema,
                    errors={CONF_OUTPUT_STATES_INTERVAL: "invalid_output_states_interval"},
                )

            return self.async_create_entry(title="", data=user_input)

        current = dict(self.config_entry.data)
        current.update(self.config_entry.options)

        schema = TaCmiUvrConfigFlow()._build_schema(current)
        return self.async_show_form(step_id="init", data_schema=schema)
