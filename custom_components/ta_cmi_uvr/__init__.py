"""TA CMI UVR Home Assistant integration."""

from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_register_admin_service

from .const import (
    ATTR_COMMAND,
    ATTR_ENTRY_ID,
    ATTR_INDEX,
    ATTR_VALUE,
    DOMAIN,
    SERVICE_EXECUTE_SET_COMMAND,
    SERVICE_FIXWERT_ANALOG,
    SERVICE_FIXWERT_DIGITAL,
    SERVICE_FIXWERT_IMPULSE,
    SERVICE_READ_OUTPUT_STATES,
    SERVICE_UPDATE,
    SET_KIND_ANALOG,
    SET_KIND_DIGITAL,
    SET_KIND_IMPULSE,
)
from .coordinator import TaCmiDataCoordinator, TaCmiOutputCoordinator
from .helpers import parse_set_commands

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BINARY_SENSOR]

SERVICE_UPDATE_SCHEMA = vol.Schema({vol.Optional(ATTR_ENTRY_ID): cv.string})
SERVICE_READ_OUTPUT_STATES_SCHEMA = vol.Schema({vol.Optional(ATTR_ENTRY_ID): cv.string})
SERVICE_FIXWERT_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_ENTRY_ID): cv.string,
        vol.Required(ATTR_INDEX): vol.All(vol.Coerce(int), vol.Range(min=1)),
        vol.Required(ATTR_VALUE): vol.Any(bool, int, float, str),
    }
)
SERVICE_EXECUTE_SET_COMMAND_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_ENTRY_ID): cv.string,
        vol.Required(ATTR_COMMAND): cv.string,
        vol.Optional(ATTR_VALUE): vol.Any(bool, int, float, str),
    }
)


def _get_entry_containers(hass: HomeAssistant) -> dict[str, dict]:
    domain_data = hass.data.get(DOMAIN, {})
    return {
        entry_id: value
        for entry_id, value in domain_data.items()
        if isinstance(value, dict) and "coordinator" in value
    }


def _get_target(hass: HomeAssistant, entry_id: str | None) -> dict:
    entries = _get_entry_containers(hass)
    if not entries:
        raise HomeAssistantError("No TA CMI entries are loaded")

    if entry_id:
        target = entries.get(entry_id)
        if target is None:
            raise HomeAssistantError(f"Entry '{entry_id}' not found")
        return target

    if len(entries) > 1:
        raise HomeAssistantError("Multiple entries found, please provide entry_id")

    return next(iter(entries.values()))


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up TA CMI from config entry."""
    coordinator = TaCmiDataCoordinator(hass, entry)
    output_coordinator = TaCmiOutputCoordinator(hass, entry, coordinator)

    await coordinator.async_config_entry_first_refresh()
    if output_coordinator.update_interval is not None:
        await output_coordinator.async_config_entry_first_refresh()

    command_map = parse_set_commands(entry.options.get("set_commands", entry.data.get("set_commands", "")))

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = {
        "coordinator": coordinator,
        "output_coordinator": output_coordinator,
        "commands": command_map,
    }

    if not hass.data[DOMAIN].get("services_registered", False):

        async def _handle_update(call) -> None:
            target = _get_target(hass, call.data.get(ATTR_ENTRY_ID))
            await target["coordinator"].async_request_refresh()

        async def _handle_read_output_states(call) -> None:
            target = _get_target(hass, call.data.get(ATTR_ENTRY_ID))
            output: TaCmiOutputCoordinator = target["output_coordinator"]
            await output.async_refresh_with_retry()

        async def _handle_fixwert(kind: str, call) -> None:
            target = _get_target(hass, call.data.get(ATTR_ENTRY_ID))
            coordinator: TaCmiDataCoordinator = target["coordinator"]
            await hass.async_add_executor_job(
                coordinator.client.set_fixwert,
                kind,
                call.data[ATTR_INDEX],
                call.data[ATTR_VALUE],
            )
            await coordinator.async_request_refresh()

        async def _handle_fixwert_analog(call) -> None:
            await _handle_fixwert(SET_KIND_ANALOG, call)

        async def _handle_fixwert_digital(call) -> None:
            await _handle_fixwert(SET_KIND_DIGITAL, call)

        async def _handle_fixwert_impulse(call) -> None:
            await _handle_fixwert(SET_KIND_IMPULSE, call)

        async def _handle_execute_set_command(call) -> None:
            target = _get_target(hass, call.data.get(ATTR_ENTRY_ID))
            command = call.data[ATTR_COMMAND].strip().lower()
            command_map: dict[str, tuple[str, int | None, str | None]] = target["commands"]
            parsed = command_map.get(command)
            if parsed is None:
                raise HomeAssistantError(f"Unknown set command '{command}'")

            kind, index, default_value = parsed
            if index is None:
                raise HomeAssistantError(f"Configured command '{command}' has no index")

            value = call.data.get(ATTR_VALUE, default_value)
            if value is None:
                raise HomeAssistantError(
                    f"Configured command '{command}' has no default value; pass value in service call"
                )

            coordinator: TaCmiDataCoordinator = target["coordinator"]
            await hass.async_add_executor_job(
                coordinator.client.set_fixwert,
                kind,
                index,
                value,
            )
            await coordinator.async_request_refresh()

        async_register_admin_service(hass, DOMAIN, SERVICE_UPDATE, _handle_update, schema=SERVICE_UPDATE_SCHEMA)
        async_register_admin_service(
            hass,
            DOMAIN,
            SERVICE_READ_OUTPUT_STATES,
            _handle_read_output_states,
            schema=SERVICE_READ_OUTPUT_STATES_SCHEMA,
        )
        async_register_admin_service(
            hass,
            DOMAIN,
            SERVICE_FIXWERT_ANALOG,
            _handle_fixwert_analog,
            schema=SERVICE_FIXWERT_SCHEMA,
        )
        async_register_admin_service(
            hass,
            DOMAIN,
            SERVICE_FIXWERT_DIGITAL,
            _handle_fixwert_digital,
            schema=SERVICE_FIXWERT_SCHEMA,
        )
        async_register_admin_service(
            hass,
            DOMAIN,
            SERVICE_FIXWERT_IMPULSE,
            _handle_fixwert_impulse,
            schema=SERVICE_FIXWERT_SCHEMA,
        )
        async_register_admin_service(
            hass,
            DOMAIN,
            SERVICE_EXECUTE_SET_COMMAND,
            _handle_execute_set_command,
            schema=SERVICE_EXECUTE_SET_COMMAND_SCHEMA,
        )

        hass.data[DOMAIN]["services_registered"] = True

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a TA CMI config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if not unload_ok:
        return False

    hass.data[DOMAIN].pop(entry.entry_id, None)

    remaining = [value for value in hass.data[DOMAIN].values() if isinstance(value, dict) and "coordinator" in value]
    if not remaining:
        hass.services.async_remove(DOMAIN, SERVICE_UPDATE)
        hass.services.async_remove(DOMAIN, SERVICE_READ_OUTPUT_STATES)
        hass.services.async_remove(DOMAIN, SERVICE_FIXWERT_ANALOG)
        hass.services.async_remove(DOMAIN, SERVICE_FIXWERT_DIGITAL)
        hass.services.async_remove(DOMAIN, SERVICE_FIXWERT_IMPULSE)
        hass.services.async_remove(DOMAIN, SERVICE_EXECUTE_SET_COMMAND)
        hass.data[DOMAIN]["services_registered"] = False

    return True
