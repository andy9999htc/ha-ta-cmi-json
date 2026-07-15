"""Sensor entities for TA CMI UVR."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.typing import StateType
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import TaCmiClient
from .const import (
    CONF_INCLUDE_PRETTY_SENSORS,
    CONF_INCLUDE_UNIT_SENSORS,
    CONF_PRETTY_OUTPUT_STATES,
    DOMAIN,
)
from .coordinator import TaCmiDataCoordinator, TaCmiOutputCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up TA CMI sensors."""
    container = hass.data[DOMAIN][entry.entry_id]
    coordinator: TaCmiDataCoordinator = container["coordinator"]
    output_coordinator: TaCmiOutputCoordinator = container["output_coordinator"]

    include_unit = entry.options.get(CONF_INCLUDE_UNIT_SENSORS, entry.data.get(CONF_INCLUDE_UNIT_SENSORS, False))
    include_pretty = entry.options.get(CONF_INCLUDE_PRETTY_SENSORS, entry.data.get(CONF_INCLUDE_PRETTY_SENSORS, False))
    pretty_output_states = entry.options.get(CONF_PRETTY_OUTPUT_STATES, entry.data.get(CONF_PRETTY_OUTPUT_STATES, True))

    entities: list[SensorEntity] = [
        TaCmiStatusSensor(coordinator, entry),
    ]

    for reading_name in sorted(coordinator.mapping_by_category.get("inputs", {}).values()):
        entities.append(TaCmiMappedValueSensor(coordinator, entry, reading_name))
        if include_unit:
            entities.append(TaCmiMappedUnitSensor(coordinator, entry, reading_name))
        if include_pretty:
            entities.append(TaCmiMappedPrettySensor(coordinator, entry, reading_name))
        entities.append(TaCmiMappedRasSensor(coordinator, entry, reading_name))
        entities.append(TaCmiMappedRasPrettySensor(coordinator, entry, reading_name))

    for category in ("outputs", "dl_bus", "logging_analog", "logging_digital"):
        for reading_name in sorted(coordinator.mapping_by_category.get(category, {}).values()):
            entities.append(TaCmiMappedValueSensor(coordinator, entry, reading_name))
            if include_unit:
                entities.append(TaCmiMappedUnitSensor(coordinator, entry, reading_name))
            if include_pretty:
                entities.append(TaCmiMappedPrettySensor(coordinator, entry, reading_name))
            entities.append(TaCmiMappedRasSensor(coordinator, entry, reading_name))
            entities.append(TaCmiMappedRasPrettySensor(coordinator, entry, reading_name))

            if category == "outputs":
                entities.append(TaCmiOutputStateSensor(output_coordinator, coordinator, entry, reading_name))
                if pretty_output_states:
                    entities.append(TaCmiOutputStatePrettySensor(output_coordinator, coordinator, entry, reading_name))

    async_add_entities(entities)


def _device_info(entry: ConfigEntry) -> dict:
    key = f"{entry.data['host']}_{entry.data['node_id']}"
    return {
        "identifiers": {(DOMAIN, key)},
        "name": f"TA CMI {entry.data['host']}",
        "manufacturer": "Technische Alternative",
        "model": "CMI",
    }


class TaCmiBaseSensor(CoordinatorEntity[TaCmiDataCoordinator], SensorEntity):
    """Base class for data coordinator sensors."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: TaCmiDataCoordinator, entry: ConfigEntry, key: str, translation_key: str) -> None:
        super().__init__(coordinator)
        self._entry = entry
        node_key = f"{entry.data['host']}_{entry.data['node_id']}"
        self._attr_unique_id = f"{node_key}_{key}"
        self._attr_translation_key = translation_key
        self._attr_device_info = _device_info(entry)


class TaCmiStatusSensor(TaCmiBaseSensor):
    """Status sensor."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: TaCmiDataCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "status", "status")

    @property
    def native_value(self) -> StateType:
        return self.coordinator.data.status

    @property
    def extra_state_attributes(self) -> dict[str, StateType]:
        return {
            "model": self.coordinator.data.model,
            "api_version": self.coordinator.data.api_version,
            "error": self.coordinator.data.error,
        }


class TaCmiMappedValueSensor(TaCmiBaseSensor):
    """Mapped value sensor."""

    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: TaCmiDataCoordinator, entry: ConfigEntry, reading_name: str) -> None:
        super().__init__(coordinator, entry, reading_name, "mapped_value")
        self._reading_name = reading_name
        self._attr_name = reading_name

    @property
    def native_unit_of_measurement(self) -> str | None:
        reading = self.coordinator.data.readings.get(self._reading_name)
        return reading.unit if reading else None

    @property
    def native_value(self) -> StateType:
        reading = self.coordinator.data.readings.get(self._reading_name)
        return reading.value if reading else None


class TaCmiMappedUnitSensor(TaCmiBaseSensor):
    """Unit text sensor."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: TaCmiDataCoordinator, entry: ConfigEntry, reading_name: str) -> None:
        super().__init__(coordinator, entry, f"{reading_name}_unit", "mapped_unit")
        self._reading_name = reading_name
        self._attr_name = f"{reading_name} unit"

    @property
    def native_value(self) -> StateType:
        reading = self.coordinator.data.readings.get(self._reading_name)
        return reading.unit if reading else None


class TaCmiMappedPrettySensor(TaCmiBaseSensor):
    """Pretty value sensor (value + unit)."""

    def __init__(self, coordinator: TaCmiDataCoordinator, entry: ConfigEntry, reading_name: str) -> None:
        super().__init__(coordinator, entry, f"{reading_name}_pretty", "mapped_pretty")
        self._reading_name = reading_name
        self._attr_name = f"{reading_name} pretty"

    @property
    def native_value(self) -> StateType:
        reading = self.coordinator.data.readings.get(self._reading_name)
        if not reading:
            return None
        if reading.unit:
            return f"{reading.value} {reading.unit}".strip()
        return reading.value


class TaCmiMappedRasSensor(TaCmiBaseSensor):
    """RAS raw value sensor."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: TaCmiDataCoordinator, entry: ConfigEntry, reading_name: str) -> None:
        super().__init__(coordinator, entry, f"{reading_name}_ras", "mapped_ras")
        self._reading_name = reading_name
        self._attr_name = f"{reading_name} ras"

    @property
    def native_value(self) -> StateType:
        reading = self.coordinator.data.readings.get(self._reading_name)
        return reading.ras if reading else None


class TaCmiMappedRasPrettySensor(TaCmiBaseSensor):
    """RAS pretty value sensor."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: TaCmiDataCoordinator, entry: ConfigEntry, reading_name: str) -> None:
        super().__init__(coordinator, entry, f"{reading_name}_ras_pretty", "mapped_ras_pretty")
        self._reading_name = reading_name
        self._attr_name = f"{reading_name} ras pretty"

    @property
    def native_value(self) -> StateType:
        reading = self.coordinator.data.readings.get(self._reading_name)
        return reading.ras_pretty if reading else None


class TaCmiOutputBaseSensor(CoordinatorEntity[TaCmiOutputCoordinator], SensorEntity):
    """Base class for output-state coordinator sensors."""

    _attr_has_entity_name = True

    def __init__(self, output_coordinator: TaCmiOutputCoordinator, entry: ConfigEntry, key: str, translation_key: str) -> None:
        super().__init__(output_coordinator)
        node_key = f"{entry.data['host']}_{entry.data['node_id']}"
        self._attr_unique_id = f"{node_key}_{key}"
        self._attr_translation_key = translation_key
        self._attr_device_info = _device_info(entry)


class TaCmiOutputStateSensor(TaCmiOutputBaseSensor):
    """Raw output state sensor."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        output_coordinator: TaCmiOutputCoordinator,
        data_coordinator: TaCmiDataCoordinator,
        entry: ConfigEntry,
        reading_name: str,
    ) -> None:
        super().__init__(output_coordinator, entry, f"{reading_name}_state", "output_state")
        self._reading_name = reading_name
        self._data_coordinator = data_coordinator
        self._attr_name = f"{reading_name} state"

    @property
    def native_value(self) -> StateType:
        return self._data_coordinator.data.output_states.get(self._reading_name)


class TaCmiOutputStatePrettySensor(TaCmiOutputBaseSensor):
    """Pretty output state text sensor."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        output_coordinator: TaCmiOutputCoordinator,
        data_coordinator: TaCmiDataCoordinator,
        entry: ConfigEntry,
        reading_name: str,
    ) -> None:
        super().__init__(output_coordinator, entry, f"{reading_name}_state_pretty", "output_state_pretty")
        self._reading_name = reading_name
        self._data_coordinator = data_coordinator
        self._attr_name = f"{reading_name} state pretty"

    @property
    def native_value(self) -> StateType:
        state = self._data_coordinator.data.output_states.get(self._reading_name)
        return TaCmiClient.output_state_pretty(state)
