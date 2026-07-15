"""Binary sensors for TA CMI UVR."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import TaCmiDataCoordinator, TaCmiOutputCoordinator

_ACTIVE_OUTPUT_STATES = {3, 7}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up TA CMI binary sensors."""
    container = hass.data[DOMAIN][entry.entry_id]
    coordinator: TaCmiDataCoordinator = container["coordinator"]
    output_coordinator: TaCmiOutputCoordinator = container["output_coordinator"]

    entities: list[BinarySensorEntity] = [TaCmiConnectionBinarySensor(coordinator, entry)]

    for reading_name in sorted(coordinator.mapping_by_category.get("outputs", {}).values()):
        entities.append(TaCmiOutputActiveBinarySensor(output_coordinator, coordinator, entry, reading_name))

    async_add_entities(entities)


def _device_info(entry: ConfigEntry) -> dict:
    key = f"{entry.data['host']}_{entry.data['node_id']}"
    return {
        "identifiers": {(DOMAIN, key)},
        "name": f"TA CMI {entry.data['host']}",
        "manufacturer": "Technische Alternative",
        "model": "CMI",
    }


class TaCmiConnectionBinarySensor(CoordinatorEntity[TaCmiDataCoordinator], BinarySensorEntity):
    """Binary sensor indicating successful CMI status."""

    _attr_has_entity_name = True
    _attr_translation_key = "connection_ok"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, coordinator: TaCmiDataCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        node_key = f"{entry.data['host']}_{entry.data['node_id']}"
        self._attr_unique_id = f"{node_key}_connection_ok"
        self._attr_device_info = _device_info(entry)

    @property
    def is_on(self) -> bool:
        return str(self.coordinator.data.status).upper() == "OK"


class TaCmiOutputActiveBinarySensor(CoordinatorEntity[TaCmiOutputCoordinator], BinarySensorEntity):
    """Binary sensor for output active/inactive state."""

    _attr_has_entity_name = True
    _attr_translation_key = "output_active"
    _attr_device_class = BinarySensorDeviceClass.POWER

    def __init__(
        self,
        output_coordinator: TaCmiOutputCoordinator,
        data_coordinator: TaCmiDataCoordinator,
        entry: ConfigEntry,
        reading_name: str,
    ) -> None:
        super().__init__(output_coordinator)
        self._data_coordinator = data_coordinator
        self._reading_name = reading_name
        node_key = f"{entry.data['host']}_{entry.data['node_id']}"
        self._attr_unique_id = f"{node_key}_{reading_name}_active"
        self._attr_name = f"{reading_name} active"
        self._attr_device_info = _device_info(entry)

    @property
    def is_on(self) -> bool | None:
        state = self._data_coordinator.data.output_states.get(self._reading_name)
        if state is None:
            return None
        return state in _ACTIVE_OUTPUT_STATES
